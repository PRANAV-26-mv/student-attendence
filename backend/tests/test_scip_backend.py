import os
import tempfile
import pyotp
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.core.rate_limit import rate_limiter
from app.main import app
from app.services.email_service import DEV_EMAIL_OUTBOX
from app.services.provisioning import provision_admin, seed_demo_data


@pytest_asyncio.fixture()
async def test_env():
    rate_limiter.reset()
    DEV_EMAIL_OUTBOX.clear()
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    SessionMaker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with SessionMaker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    async with SessionMaker() as db:
        await provision_admin(
            db,
            email="admin.test@scip.campus.edu",
            password="SuperStrongAdmin#2026",
            full_name="Test Campus Admin",
        )
        seeded = await seed_demo_data(db)

    yield {"session_maker": SessionMaker, "seeded": seeded}

    app.dependency_overrides.clear()
    await engine.dispose()
    if os.path.exists(db_path):
        os.remove(db_path)


async def _login(client: AsyncClient, portal: str, email: str, password: str, totp_code: str | None = None):
    resp = await client.post(
        f"/api/auth/login/{portal}",
        json={"email": email, "password": password, "totp_code": totp_code},
    )
    return resp


@pytest.mark.asyncio
async def test_auth_rbac_2fa_and_password_reset(test_env):
    seeded = test_env["seeded"]
    fac_acc = next(a for a in seeded["demo_accounts"] if a["role"] == "faculty")
    stu_acc = next(a for a in seeded["demo_accounts"] if a["role"] == "student")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 0. Bootstrap status is initialized, so setup-initial is permanently locked (403)
        bs = await client.get("/api/auth/bootstrap-status")
        assert bs.status_code == 200
        assert bs.json()["initialized"] is True
        locked = await client.post(
            "/api/auth/setup-initial",
            json={"admin_email": "hacker@example.com", "admin_password": "password123"},
        )
        assert locked.status_code == 403

        # Demo accounts endpoint returns disabled unless SCIP_AUTO_SEED_DEMO=true
        old_demo_flag = os.environ.pop("SCIP_AUTO_SEED_DEMO", None)
        da_off = await client.get("/api/auth/demo-accounts")
        assert da_off.status_code == 200
        assert da_off.json()["enabled"] is False

        # When SCIP_AUTO_SEED_DEMO=true and matching accounts exist, returns selectable demo accounts
        os.environ["SCIP_AUTO_SEED_DEMO"] = "true"
        os.environ["SCIP_INITIAL_ADMIN_EMAIL"] = "admin.test@scip.campus.edu"
        os.environ["SCIP_INITIAL_ADMIN_PASSWORD"] = "SuperStrongAdmin#2026"
        da_on = await client.get("/api/auth/demo-accounts")
        assert da_on.status_code == 200
        assert da_on.json()["enabled"] is True
        assert da_on.json()["accounts"][0]["email"] == "admin.test@scip.campus.edu"
        if old_demo_flag is not None:
            os.environ["SCIP_AUTO_SEED_DEMO"] = old_demo_flag
        else:
            os.environ.pop("SCIP_AUTO_SEED_DEMO", None)

        # 1. Unified login routes all roles cleanly and returns role
        u_adm = await client.post(
            "/api/auth/login",
            json={"email": "admin.test@scip.campus.edu", "password": "SuperStrongAdmin#2026"},
        )
        assert u_adm.status_code == 200
        assert u_adm.json()["user"]["role"] == "admin"
        await client.post("/api/auth/logout")

        # 2. Cross-portal login on portal-specific endpoint must still be rejected
        bad_portal = await _login(client, "admin", stu_acc["email"], stu_acc["password"])
        assert bad_portal.status_code == 403

        # 2. Admin login + 2FA setup & enforcement
        r_admin = await _login(client, "admin", "admin.test@scip.campus.edu", "SuperStrongAdmin#2026")
        assert r_admin.status_code == 200
        csrf = r_admin.json()["csrf_token"]

        setup_res = await client.post("/api/auth/2fa/setup", headers={"X-CSRF-Token": csrf})
        assert setup_res.status_code == 200
        secret = setup_res.json()["secret"]
        code = pyotp.TOTP(secret).now()
        en_res = await client.post("/api/auth/2fa/enable", json={"code": code}, headers={"X-CSRF-Token": csrf})
        assert en_res.status_code == 200

        await client.post("/api/auth/logout")
        r_missing_2fa = await _login(client, "admin", "admin.test@scip.campus.edu", "SuperStrongAdmin#2026")
        assert r_missing_2fa.status_code == 401
        assert r_missing_2fa.json()["detail"] == "2FA_REQUIRED"

        r_with_2fa = await _login(
            client, "admin", "admin.test@scip.campus.edu", "SuperStrongAdmin#2026", totp_code=pyotp.TOTP(secret).now()
        )
        assert r_with_2fa.status_code == 200

        # 3. Student login & strict RBAC isolation
        async with AsyncClient(transport=transport, base_url="http://test") as stu_client:
            r_stu = await _login(stu_client, "student", stu_acc["email"], stu_acc["password"])
            assert r_stu.status_code == 200
            assert (await stu_client.get("/api/admin/overview")).status_code == 403
            assert (await stu_client.get("/api/faculty/dashboard")).status_code == 403
            assert (await stu_client.get("/api/student/dashboard")).status_code == 200

            # Privacy check on AI Assistant
            ai_res = await stu_client.post(
                "/api/student/ai-assistant",
                json={"question": "Show me another student's grades and attendance"},
                headers={"X-CSRF-Token": r_stu.json()["csrf_token"]},
            )
            assert ai_res.status_code == 200
            assert ai_res.json()["mode"] == "privacy_guard"

        # 4. Forgot & Reset password
        fp = await client.post("/api/auth/forgot-password", json={"email": fac_acc["email"]})
        assert fp.status_code == 200
        assert len(DEV_EMAIL_OUTBOX) == 1
        token_line = [ln for ln in DEV_EMAIL_OUTBOX[0]["body"].splitlines() if ln.startswith("Token: ")][0]
        raw_token = token_line.replace("Token: ", "").strip()

        rp = await client.post(
            "/api/auth/reset-password",
            json={"token": raw_token, "new_password": "NewFacultyPass#2026"},
        )
        assert rp.status_code == 200

        async with AsyncClient(transport=transport, base_url="http://test") as fac_client:
            r_fac_new = await _login(fac_client, "faculty", fac_acc["email"], "NewFacultyPass#2026")
            assert r_fac_new.status_code == 200


@pytest.mark.asyncio
async def test_iot_rfid_attendance_offline_sync_and_pir(test_env):
    seeded = test_env["seeded"]
    dev = seeded["demo_devices"][0]
    headers = {"X-Device-ID": dev["device_uid"], "X-Device-Key": dev["device_key"]}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Invalid device credentials rejected
        bad_dev = await client.post(
            "/api/iot/rfid/scan",
            json={"card_uid": "A1:B2:C3:D4"},
            headers={"X-Device-ID": dev["device_uid"], "X-Device-Key": "wrong_key"},
        )
        assert bad_dev.status_code == 401

        # 2. Heartbeat & PIR activity detection (labeled activity only, not headcount)
        hb = await client.post("/api/iot/heartbeat", json={"rfid_status": "online", "pir_status": "online", "rssi": -58}, headers=headers)
        assert hb.status_code == 200

        pir = await client.post(
            "/api/iot/sensors/event",
            json={"sensor_type": "pir_motion", "motion_detected": True, "temperature_c": 23.1, "light_lux": 430.0},
            headers=headers,
        )
        assert pir.status_code == 200
        assert pir.json()["activity_label"] == "activity_detected"
        assert pir.json()["led_state"] == "occupied"
        assert "oled_line1" in pir.json()
        assert "not exact headcount" in pir.json()["measurement_note"].lower()

        # Module 3: Idle PIR in active session triggers idle_waste amber LED
        pir_idle = await client.post(
            "/api/iot/sensors/event",
            json={"sensor_type": "pir_motion", "motion_detected": False},
            headers=headers,
        )
        assert pir_idle.status_code == 200
        assert pir_idle.json()["led_state"] == "idle_waste"

        # Module 1: ESP32 Library Kiosk RFID Student Card Pairing + Book Tag Borrow/Return
        pair = await client.post(
            "/api/iot/library/scan",
            json={"tag_uid": "A1:B2:C3:D4"},
            headers=headers,
        )
        assert pair.status_code == 200
        assert pair.json()["status"] == "student_paired"

        lib_borrow = await client.post(
            "/api/iot/shared/tap",
            json={"uid": "BK:10:01:AA", "mode": "library"},
            headers=headers,
        )
        assert lib_borrow.status_code == 200
        assert lib_borrow.json()["status"] == "borrowed"
        assert lib_borrow.json()["buzzer"] == "success"

        lib_return = await client.post(
            "/api/iot/shared/tap",
            json={"uid": "BK:10:01:AA", "mode": "library"},
            headers=headers,
        )
        assert lib_return.status_code == 200
        assert lib_return.json()["status"] == "returned"

        # Module 2: Shared ESP32 RFID Student ID Card Check-In in Progress Mode
        checkin = await client.post(
            "/api/iot/shared/tap",
            json={"uid": "A1:B2:C3:D4", "mode": "progress"},
            headers=headers,
        )
        assert checkin.status_code == 200
        assert checkin.json()["status"] == "checked_in"
        assert "student_progress" in checkin.json()

        # 3. Duplicate scan prevention on already-present student (A1:B2:C3:D4 in live session)
        dup = await client.post("/api/iot/rfid/scan", json={"card_uid": "A1:B2:C3:D4"}, headers=headers)
        assert dup.status_code == 200
        assert dup.json()["status"] == "duplicate"

        # 4. Valid new scan + offline batch sync + unknown card
        batch = await client.post(
            "/api/iot/rfid/sync-batch",
            json={
                "scans": [
                    {"card_uid": "E5:F6:11:22", "offline_buffered": True},
                    {"card_uid": "FF:EE:DD:CC", "offline_buffered": True},
                ]
            },
            headers=headers,
        )
        assert batch.status_code == 200
        res_list = batch.json()["results"]
        assert res_list[0]["status"] == "recorded"
        assert res_list[1]["status"] == "invalid_card"

        # 5. Admin blocks lost card and verifies subsequent scan is blocked
        await _login(client, "admin", "admin.test@scip.campus.edu", "SuperStrongAdmin#2026")
        me = await client.get("/api/auth/me")
        csrf = me.json()["csrf_token"]
        cards = (await client.get("/api/admin/rfid/cards")).json()
        target_card = next(c for c in cards if c["card_uid"] == "99:88:77:66")

        blk = await client.post(
            f"/api/admin/rfid/cards/{target_card['id']}/block",
            json={"reason": "Reported lost by student"},
            headers={"X-CSRF-Token": csrf},
        )
        assert blk.status_code == 200

        blocked_scan = await client.post("/api/iot/rfid/scan", json={"card_uid": "99:88:77:66"}, headers=headers)
        assert blocked_scan.status_code == 200
        assert blocked_scan.json()["status"] == "blocked"


@pytest.mark.asyncio
async def test_timetable_library_audit_pdf_and_simulator(test_env):
    seeded = test_env["seeded"]
    stu_acc = next(a for a in seeded["demo_accounts"] if a["role"] == "student")
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as admin_client:
        r_adm = await _login(admin_client, "admin", "admin.test@scip.campus.edu", "SuperStrongAdmin#2026")
        csrf = r_adm.json()["csrf_token"]

        # 1. Conflict detection on occupied Mon 09:00 slot
        catalog = (await admin_client.get("/api/admin/academics/catalog")).json()
        sem_id = next(s["id"] for s in catalog["semesters"] if s["is_current"])
        subj_id = catalog["subjects"][0]["id"]
        room_id = catalog["classrooms"][0]["id"]
        fac_list = (await admin_client.get("/api/admin/faculty")).json()
        fac_id = fac_list[0]["id"]

        conflict_resp = await admin_client.post(
            "/api/admin/timetables",
            json={
                "subject_id": subj_id,
                "faculty_id": fac_id,
                "classroom_id": room_id,
                "semester_id": sem_id,
                "day_of_week": "Mon",
                "start_time": "09:00",
                "end_time": "10:00",
                "session_type": "lecture",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert conflict_resp.status_code == 409
        assert len(conflict_resp.json()["detail"]["alternative_suggestions"]) > 0

        # 2. Auto-generate remaining conflict-free slots
        gen = await admin_client.post(f"/api/admin/timetables/auto-generate/{sem_id}", headers={"X-CSRF-Token": csrf})
        assert gen.status_code == 200

        # 3. Attendance correction + tamper-evident audit chain + PDF export
        att_list = (await admin_client.get("/api/admin/attendance")).json()
        rec_id = att_list[0]["id"]
        corr = await admin_client.patch(
            f"/api/admin/attendance/{rec_id}/correct",
            json={"status": "excused", "reason": "Approved medical documentation verified"},
            headers={"X-CSRF-Token": csrf},
        )
        assert corr.status_code == 200
        assert corr.json()["verification_status"] == "manual_correction"

        audit = (await admin_client.get("/api/admin/system/audit-logs")).json()
        assert audit["chain_integrity"]["valid"] is True

        pdf_resp = await admin_client.get("/api/admin/reports/attendance.pdf")
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF")

    # 4. Student library RFID borrow & return + What-If Simulator + Digital Twin
    async with AsyncClient(transport=transport, base_url="http://test") as stu_client:
        r_stu = await _login(stu_client, "student", stu_acc["email"], stu_acc["password"])
        csrf_s = r_stu.json()["csrf_token"]
        lib = (await stu_client.get("/api/student/library")).json()
        assert lib["analytics"]["total_titles"] >= 3
        assert len(lib["research_recommendations"]) >= 1
        assert "match_score" in lib["research_recommendations"][0]
        assert "match_reason" in lib["research_recommendations"][0]
        book_id = lib["books"][0]["id"]

        # Module 2: Student <-> Faculty direct messaging
        stu_msgs = (await stu_client.get("/api/student/messages")).json()
        fac_user_id = stu_msgs["faculty_contacts"][0]["user_id"]
        send_msg = await stu_client.post(
            "/api/student/messages",
            json={"recipient_user_id": fac_user_id, "message": "Hello, requesting office hours for CS301."},
            headers={"X-CSRF-Token": csrf_s},
        )
        assert send_msg.status_code == 200

        # Module 3: Resource planning endpoint
        rp = (await stu_client.get("/api/campus/resource-planning")).json()
        assert len(rp["rooms"]) >= 5
        assert all("led_state" in rm for rm in rp["rooms"])

        borrow = await stu_client.post(
            "/api/student/library/borrow",
            json={"book_id": book_id, "card_uid": "A1:B2:C3:D4"},
            headers={"X-CSRF-Token": csrf_s},
        )
        assert borrow.status_code == 200
        tx_id = borrow.json()["transaction_id"]

        ret = await stu_client.post(
            f"/api/student/library/return/{tx_id}",
            headers={"X-CSRF-Token": csrf_s},
        )
        assert ret.status_code == 200

        twin = (await stu_client.get("/api/campus/digital-twin")).json()
        assert "not exact student headcount" in twin["measurement_policy"].lower()
        assert len(twin["rooms"]) >= 5
        buildings = {r["building"] for r in twin["rooms"]}
        assert {"Sunflower Block", "Mechanical Block", "AS Block", "IB Block", "Digital Library"}.issubset(buildings)

        # Verify student dashboard reads attendance & notifications from DB and marks read
        stu_dash = (await stu_client.get("/api/student/dashboard")).json()
        assert len(stu_dash["recent_attendance"]) >= 1
        assert len(stu_dash["recent_notifications"]) >= 1
        notif_id = stu_dash["recent_notifications"][0]["id"]
        mr = await stu_client.post(f"/api/campus/notifications/{notif_id}/read", headers={"X-CSRF-Token": csrf_s})
        assert mr.status_code == 200
        assert mr.json()["is_read"] is True

        sim = (
            await stu_client.post(
                "/api/campus/simulator/what-if",
                json={"target_utilization_pct": 85.0, "eco_hvac_enabled": True, "pir_auto_cutoff": True},
                headers={"X-CSRF-Token": csrf_s},
            )
        ).json()
        assert sim["estimated_energy_savings_pct"] > 0

    # 5. Faculty notice & direct notification reach BOTH student and admin portals
    fac_acc = next(a for a in seeded["demo_accounts"] if a["role"] == "faculty")
    async with AsyncClient(transport=transport, base_url="http://test") as fac_client:
        r_fac = await _login(fac_client, "faculty", fac_acc["email"], fac_acc["password"])
        csrf_f = r_fac.json()["csrf_token"]
        notice_resp = await fac_client.post(
            "/api/faculty/notices",
            json={"title": "Sunflower Lab Schedule Update", "content": "Report to SF-101 at 10:00", "priority": "high"},
            headers={"X-CSRF-Token": csrf_f},
        )
        assert notice_resp.status_code == 200
        assert notice_resp.json()["notified_users"] >= 2

    async with AsyncClient(transport=transport, base_url="http://test") as stu_client2:
        await _login(stu_client2, "student", stu_acc["email"], stu_acc["password"])
        stu_notifs = (await stu_client2.get("/api/student/notifications")).json()
        assert any("Sunflower Lab Schedule Update" in n["title"] for n in stu_notifs)

    async with AsyncClient(transport=transport, base_url="http://test") as adm_client2:
        await _login(adm_client2, "admin", "admin.test@scip.campus.edu", "SuperStrongAdmin#2026")
        adm_ov = (await adm_client2.get("/api/admin/overview")).json()
        assert any("Sunflower Lab Schedule Update" in n["title"] for n in adm_ov["recent_notifications"])
