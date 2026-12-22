from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import authenticate_device
from app.models.academic import Assignment, AssignmentSubmission, Classroom, Student, Subject, Timetable
from app.models.auth import User
from app.models.iot_attendance import AttendanceSession, Device, DeviceEvent, SensorEvent, StudentRfidCard
from app.models.library_campus import LibraryBook
from app.schemas import (
    DeviceHeartbeatPayload,
    LibraryKioskScanPayload,
    RfidBatchSyncPayload,
    RfidScanPayload,
    SensorEventPayload,
    SharedRfidTapPayload,
)
from app.services.ai_service import compute_student_intelligence
from app.services.attendance_service import process_rfid_scan
from app.services.library_service import process_library_kiosk_scan
from app.services.realtime import realtime_hub

router = APIRouter(prefix="/api/iot", tags=["IoT & ESP32 Hardware"])


@router.post("/rfid/scan")
async def rfid_scan(
    payload: RfidScanPayload,
    device: Device = Depends(authenticate_device),
    db: AsyncSession = Depends(get_db),
):
    device.status = "online"
    device.last_heartbeat_at = datetime.now(timezone.utc)
    return await process_rfid_scan(
        db,
        device=device,
        card_uid=payload.card_uid,
        scanned_at=payload.scanned_at,
        offline_buffered=payload.offline_buffered,
        verification_pin=payload.verification_pin,
    )


@router.post("/library/scan")
async def library_rfid_scan(
    payload: LibraryKioskScanPayload,
    device: Device = Depends(authenticate_device),
    db: AsyncSession = Depends(get_db),
):
    """Module 1: Dedicated ESP32 + RC522 RFID Digital Library checkout/return endpoint."""
    device.status = "online"
    device.last_heartbeat_at = datetime.now(timezone.utc)
    return await process_library_kiosk_scan(
        db,
        device=device,
        tag_uid=payload.tag_uid,
        borrower_card_uid=payload.borrower_card_uid,
        action=payload.action,
    )


@router.post("/shared/tap")
async def shared_rfid_tap(
    payload: SharedRfidTapPayload,
    device: Device = Depends(authenticate_device),
    db: AsyncSession = Depends(get_db),
):
    """
    Shared ESP32 + RC522 RFID Reader endpoint (Module 1 & Module 2):
    - Book RFID Tag -> Module 1 Digital Library borrow/return
    - Student RFID Card in library mode -> Module 1 kiosk pairing
    - Student RFID Card with active class session -> Attendance + Student Progress snapshot
    - Student RFID Card otherwise -> Module 2 Faculty Desk / Progress Check-In (broadcasts to Laptop/PC)
    """
    now = datetime.now(timezone.utc)
    device.status = "online"
    device.last_heartbeat_at = now
    uid = payload.uid.strip().upper()

    # 1. Book RFID tag always routes to Module 1 Library workflow
    book_hit = (
        await db.execute(select(LibraryBook).where(LibraryBook.rfid_tag_uid == uid))
    ).scalar_one_or_none()
    if book_hit or payload.mode == "library":
        return await process_library_kiosk_scan(
            db,
            device=device,
            tag_uid=uid,
            borrower_card_uid=payload.borrower_card_uid,
        )

    # 2. If device is configured as a library kiosk in auto mode, route student card to library pairing
    if payload.mode == "auto" and device.device_type == "esp32_library_kiosk":
        return await process_library_kiosk_scan(
            db,
            device=device,
            tag_uid=uid,
            borrower_card_uid=payload.borrower_card_uid,
        )

    # 3. Check if an active attendance session exists in device's classroom
    if device.classroom_id and payload.mode in ("auto", "attendance"):
        active_sess = (
            await db.execute(
                select(AttendanceSession)
                .where(
                    and_(
                        AttendanceSession.classroom_id == device.classroom_id,
                        AttendanceSession.status == "active",
                    )
                )
                .order_by(desc(AttendanceSession.started_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        if active_sess:
            att_res = await process_rfid_scan(
                db,
                device=device,
                card_uid=uid,
                scanned_at=payload.scanned_at,
                offline_buffered=payload.offline_buffered,
            )
            return {
                **att_res,
                "mode": "attendance",
                "oled_line1": att_res.get("student_name", uid)[:18],
                "oled_line2": att_res.get("message", att_res["status"])[:18],
                "buzzer": "success" if att_res["status"] == "recorded" else ("queued" if att_res["status"] == "duplicate" else "error"),
            }

    # 4. Module 2: Student Progress & Faculty Desk Check-in via shared RFID Student ID Card
    card = (
        await db.execute(select(StudentRfidCard).where(StudentRfidCard.card_uid == uid))
    ).scalar_one_or_none()
    if not card:
        db.add(
            DeviceEvent(
                device_id=device.id,
                card_uid=uid,
                event_type="rfid_scan",
                severity="warning",
                outcome="invalid_card",
                message=f"Unregistered RFID UID {uid} on shared reader",
            )
        )
        await db.commit()
        return {
            "status": "invalid_card",
            "mode": "progress",
            "message": "Unregistered card",
            "oled_line1": "INVALID CARD",
            "oled_line2": uid,
            "buzzer": "error",
        }

    if card.status != "active":
        return {
            "status": "blocked",
            "mode": "progress",
            "message": f"Card {card.status}",
            "oled_line1": "CARD BLOCKED",
            "oled_line2": uid,
            "buzzer": "error",
        }

    stu = (await db.execute(select(Student).where(Student.id == card.student_id))).scalar_one_or_none()
    stu_user = (await db.execute(select(User).where(User.id == stu.user_id))).scalar_one_or_none() if stu else None
    if not stu or not stu_user or not stu_user.is_active:
        return {
            "status": "blocked",
            "mode": "progress",
            "message": "Account inactive",
            "oled_line1": "INACTIVE ACCOUNT",
            "oled_line2": uid,
            "buzzer": "error",
        }

    intel = await compute_student_intelligence(db, stu.id)
    subj_ids = (
        await db.execute(select(Subject.id).where(Subject.course_id == stu.course_id))
    ).scalars().all()
    all_assigns = (
        (await db.execute(select(Assignment).where(Assignment.subject_id.in_(subj_ids)))).scalars().all()
        if subj_ids
        else []
    )
    subs = (
        await db.execute(select(AssignmentSubmission.assignment_id).where(AssignmentSubmission.student_id == stu.id))
    ).scalars().all()
    pending_assignments = sum(1 for a in all_assigns if a.id not in set(subs))

    db.add(
        DeviceEvent(
            device_id=device.id,
            card_uid=uid,
            event_type="progress_checkin",
            severity="info",
            outcome="checked_in",
            message=f"Module 2 shared RFID check-in: {stu.student_code} ({intel.get('attendance_percentage')}% att)",
        )
    )
    await db.commit()

    checkin_payload = {
        "device_uid": device.device_uid,
        "student_id": stu.id,
        "student_code": stu.student_code,
        "student_name": stu_user.full_name,
        "email": stu_user.email,
        "attendance_percentage": intel.get("attendance_percentage", 100.0),
        "assessment_average": intel.get("assessment_average", 0.0),
        "cgpa": stu.cgpa,
        "risk_level": intel.get("risk_level", "low"),
        "pending_assignments": pending_assignments,
        "explainable_drivers": intel.get("explainable_drivers", []),
        "checked_in_at": now.isoformat(),
    }
    await realtime_hub.broadcast("student.kiosk_checkin", checkin_payload)

    return {
        "status": "checked_in",
        "mode": "progress",
        "message": f"Att {intel.get('attendance_percentage')}% | CGPA {stu.cgpa}",
        "oled_line1": stu_user.full_name[:18],
        "oled_line2": f"Att:{intel.get('attendance_percentage')}% GPA:{stu.cgpa}",
        "buzzer": "success",
        "student_progress": checkin_payload,
    }


@router.post("/rfid/sync-batch")
async def rfid_sync_batch(
    payload: RfidBatchSyncPayload,
    device: Device = Depends(authenticate_device),
    db: AsyncSession = Depends(get_db),
):
    device.status = "online"
    device.last_heartbeat_at = datetime.now(timezone.utc)
    results = []
    for scan in payload.scans:
        res = await process_rfid_scan(
            db,
            device=device,
            card_uid=scan.card_uid,
            scanned_at=scan.scanned_at,
            offline_buffered=True,
            verification_pin=scan.verification_pin,
        )
        results.append(res)
    return {"synced_count": len(results), "results": results}


@router.post("/heartbeat")
async def device_heartbeat(
    payload: DeviceHeartbeatPayload,
    device: Device = Depends(authenticate_device),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    device.status = "online"
    device.rfid_reader_status = payload.rfid_status
    device.pir_sensor_status = payload.pir_status
    if payload.firmware_version:
        device.firmware_version = payload.firmware_version
    device.last_heartbeat_at = now
    db.add(
        DeviceEvent(
            device_id=device.id,
            event_type="heartbeat",
            severity="info" if payload.rfid_status == "online" else "warning",
            outcome="ok",
            message=f"Heartbeat RSSI={payload.rssi} uptime={payload.uptime_seconds}s",
        )
    )
    await db.commit()

    await realtime_hub.broadcast(
        "device.heartbeat",
        {
            "device_uid": device.device_uid,
            "status": device.status,
            "rfid_reader_status": device.rfid_reader_status,
            "pir_sensor_status": device.pir_sensor_status,
            "last_heartbeat_at": now.isoformat(),
        },
    )
    return {"status": "ok", "device_uid": device.device_uid, "server_time": now.isoformat()}


@router.post("/sensors/event")
async def sensor_event(
    payload: SensorEventPayload,
    device: Device = Depends(authenticate_device),
    db: AsyncSession = Depends(get_db),
):
    """
    Module 3: PIR Motion Sensor telemetry for Smart Academic Resource Planning.
    Computes room availability & LED Indicator state (available / occupied / idle_waste)
    plus OLED display summary lines. PIR detects motion/activity only, never headcount.
    """
    now = datetime.now(timezone.utc)
    device.status = "online"
    device.last_heartbeat_at = now

    if not device.classroom_id:
        return {"status": "ignored", "reason": "Device has no assigned classroom.", "led_state": "available"}

    activity_label = (
        "activity_detected"
        if payload.motion_detected
        else ("idle" if payload.motion_detected is False else payload.activity_label)
    )
    ev = SensorEvent(
        device_id=device.id,
        classroom_id=device.classroom_id,
        sensor_type=payload.sensor_type,
        motion_detected=payload.motion_detected,
        activity_label=activity_label,
        temperature_c=payload.temperature_c,
        light_lux=payload.light_lux,
        recorded_at=now,
        is_demo_data=device.is_demo_data,
    )
    db.add(ev)

    classroom = (
        await db.execute(select(Classroom).where(Classroom.id == device.classroom_id))
    ).scalar_one_or_none()
    if classroom and payload.sensor_type == "pir_motion":
        classroom.current_activity_status = activity_label
        classroom.last_activity_at = now

    # Check if classroom currently has an active session or scheduled timetable slot today
    day_abbr = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][now.weekday()]
    hhmm = now.strftime("%H:%M")
    active_sess = (
        await db.execute(
            select(AttendanceSession).where(
                AttendanceSession.classroom_id == device.classroom_id,
                AttendanceSession.status == "active",
            )
        )
    ).scalar_one_or_none()

    tt_slots = (
        await db.execute(
            select(Timetable, Subject)
            .join(Subject, Timetable.subject_id == Subject.id)
            .where(
                Timetable.classroom_id == device.classroom_id,
                Timetable.day_of_week == day_abbr,
            )
        )
    ).all()
    current_slot = next(
        ((t, s) for t, s in tt_slots if t.start_time <= hhmm <= t.end_time),
        None,
    )
    scheduled_subject = current_slot[1].code if current_slot else None

    # LED Indicator logic:
    # - occupied (Red LED): PIR detects motion/activity in room
    # - idle_waste (Amber LED): No PIR motion while an active session or scheduled class is running
    # - available (Green LED): Room is idle and free
    if activity_label == "activity_detected":
        led_state = "occupied"
    elif active_sess or current_slot:
        led_state = "idle_waste"
    else:
        led_state = "available"

    room_code = classroom.room_code if classroom else "ROOM"
    oled_line1 = f"{room_code}: {led_state.upper()}"[:20]
    oled_line2 = (
        f"Class: {scheduled_subject}"
        if scheduled_subject
        else ("Active Session" if active_sess else "Room Free / Eco")
    )[:20]

    await db.commit()

    await realtime_hub.broadcast(
        "sensor.activity",
        {
            "device_uid": device.device_uid,
            "classroom_id": device.classroom_id,
            "classroom_code": room_code,
            "sensor_type": payload.sensor_type,
            "activity_label": activity_label,
            "led_state": led_state,
            "scheduled_subject": scheduled_subject,
            "measurement_scope": "motion_activity_only_not_headcount",
            "temperature_c": payload.temperature_c,
            "light_lux": payload.light_lux,
            "recorded_at": now.isoformat(),
        },
    )
    return {
        "status": "recorded",
        "activity_label": activity_label,
        "led_state": led_state,
        "scheduled_subject": scheduled_subject,
        "oled_line1": oled_line1,
        "oled_line2": oled_line2,
        "measurement_note": "PIR detects motion/activity, not exact headcount.",
    }
