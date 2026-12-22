import csv
from datetime import datetime, timezone
import io
import json
import os
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import require_roles
from app.core.rate_limit import client_ip
from app.core.security import generate_device_api_key, hash_api_key, hash_password
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Classroom,
    Course,
    Department,
    Device,
    DeviceEvent,
    Faculty,
    FacultySubjectAssignment,
    LibraryBook,
    LibraryTransaction,
    Notification,
    NotificationPreference,
    Permission,
    Role,
    Semester,
    Student,
    StudentRfidCard,
    Subject,
    SystemSetting,
    Timetable,
    User,
)
from app.schemas import (
    AttendanceCorrectionRequest,
    ClassroomCreate,
    CourseCreate,
    DepartmentCreate,
    DeviceRegisterRequest,
    FacultyAssignSubject,
    FacultyCreate,
    LibraryBookCreate,
    RfidBlockRequest,
    RfidRegisterRequest,
    RfidReplaceRequest,
    StudentCreate,
    StudentUpdate,
    SubjectCreate,
    TimetableCreate,
)
from app.services.attendance_service import correct_attendance_record
from app.services.audit_service import record_audit_log, verify_audit_chain
from app.services.library_service import get_library_analytics
from app.services.pdf_service import generate_attendance_report_pdf
from app.services.timetable_service import (
    check_timetable_conflicts,
    generate_conflict_free_timetable,
    suggest_alternative_slots,
)

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin Portal"],
    dependencies=[Depends(require_roles("admin"))],
)


@router.get("/overview")
async def admin_overview(db: AsyncSession = Depends(get_db)):
    total_students = (await db.execute(select(func.count(Student.id)))).scalar() or 0
    total_faculty = (await db.execute(select(func.count(Faculty.id)))).scalar() or 0
    total_att = (await db.execute(select(func.count(AttendanceRecord.id)))).scalar() or 0
    present_att = (
        await db.execute(
            select(func.count(AttendanceRecord.id)).where(
                AttendanceRecord.status.in_(["present", "late", "excused"])
            )
        )
    ).scalar() or 0
    absent_att = max(0, total_att - present_att)
    attendance_pct = round((present_att / total_att) * 100.0, 1) if total_att else 0.0

    active_classrooms = (
        await db.execute(
            select(func.count(Classroom.id)).where(
                Classroom.current_activity_status == "activity_detected"
            )
        )
    ).scalar() or 0
    online_devices = (
        await db.execute(select(func.count(Device.id)).where(Device.status == "online"))
    ).scalar() or 0
    total_devices = (await db.execute(select(func.count(Device.id)))).scalar() or 0
    library_books = (await db.execute(select(func.count(LibraryBook.id)))).scalar() or 0
    pending_notifications = (
        await db.execute(select(func.count(Notification.id)).where(Notification.is_read.is_(False)))
    ).scalar() or 0

    demo_count = (await db.execute(select(func.count(Student.id)).where(Student.is_demo_data.is_(True)))).scalar() or 0

    # Department-wise attendance breakdown
    depts = (await db.execute(select(Department))).scalars().all()
    dept_stats = []
    for d in depts:
        d_stu_ids = (
            await db.execute(select(Student.id).where(Student.department_id == d.id))
        ).scalars().all()
        if not d_stu_ids:
            dept_stats.append({"department": d.code, "attendance_pct": 0.0, "students": 0})
            continue
        d_recs = (
            await db.execute(
                select(AttendanceRecord).where(AttendanceRecord.student_id.in_(d_stu_ids))
            )
        ).scalars().all()
        d_pres = sum(1 for r in d_recs if r.status in ("present", "late", "excused"))
        pct = round((d_pres / len(d_recs)) * 100.0, 1) if d_recs else 0.0
        dept_stats.append({"department": d.code, "attendance_pct": pct, "students": len(d_stu_ids)})

    recent_att_rows = (
        await db.execute(select(AttendanceRecord).order_by(desc(AttendanceRecord.marked_at)).limit(8))
    ).scalars().all()
    sessions = {s.id: s for s in (await db.execute(select(AttendanceSession))).scalars().all()}
    subjects = {s.id: s for s in (await db.execute(select(Subject))).scalars().all()}
    students_map = {
        s.id: (s, u)
        for s, u in (await db.execute(select(Student, User).join(User, Student.user_id == User.id))).all()
    }
    recent_notifs = (
        await db.execute(select(Notification).order_by(desc(Notification.created_at)).limit(8))
    ).scalars().all()

    return {
        "kpis": {
            "total_students": total_students,
            "total_faculty": total_faculty,
            "present_records": present_att,
            "absent_records": absent_att,
            "attendance_percentage": attendance_pct,
            "active_classrooms": active_classrooms,
            "online_esp32_devices": online_devices,
            "total_esp32_devices": total_devices,
            "library_resources": library_books,
            "pending_notifications": pending_notifications,
        },
        "department_analytics": dept_stats,
        "recent_attendance": [
            {
                "id": r.id,
                "student_code": students_map[r.student_id][0].student_code if r.student_id in students_map else "",
                "student_name": students_map[r.student_id][1].full_name if r.student_id in students_map else "",
                "subject_code": subjects[sessions[r.session_id].subject_id].code if r.session_id in sessions and sessions[r.session_id].subject_id in subjects else "",
                "status": r.status,
                "source": r.source,
                "marked_at": r.marked_at.isoformat(),
            }
            for r in recent_att_rows
        ],
        "recent_notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in recent_notifs
        ],
        "contains_demo_data": demo_count > 0,
    }


@router.get("/students")
async def list_students(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(Student, User).join(User, Student.user_id == User.id).order_by(Student.id.desc()))
    ).all()
    cards = {
        c.student_id: c
        for c in (await db.execute(select(StudentRfidCard).where(StudentRfidCard.status == "active"))).scalars().all()
    }
    depts = {d.id: d for d in (await db.execute(select(Department))).scalars().all()}
    courses = {c.id: c for c in (await db.execute(select(Course))).scalars().all()}
    sems = {s.id: s for s in (await db.execute(select(Semester))).scalars().all()}
    return [
        {
            "id": s.id,
            "user_id": u.id,
            "student_code": s.student_code,
            "full_name": u.full_name,
            "email": u.email,
            "is_active": u.is_active,
            "department_id": s.department_id,
            "department_code": depts[s.department_id].code if s.department_id in depts else "",
            "course_id": s.course_id,
            "course_code": courses[s.course_id].code if s.course_id in courses else "",
            "semester_id": s.semester_id,
            "semester_name": sems[s.semester_id].name if s.semester_id in sems else "",
            "batch_year": s.batch_year,
            "phone": s.phone,
            "cgpa": s.cgpa,
            "reward_points": s.reward_points,
            "rfid_card_uid": cards[s.id].card_uid if s.id in cards else None,
            "is_demo_data": s.is_demo_data,
        }
        for s, u in rows
    ]


@router.post("/students")
async def create_student(
    payload: StudentCreate,
    request: Request,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    email = payload.email.lower().strip()
    if (await db.execute(select(User).where(User.email == email))).scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered.")

    stu_role = (await db.execute(select(Role).where(Role.name == "student"))).scalar_one()
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=stu_role.id,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    db.add(NotificationPreference(user_id=user.id))

    count = (await db.execute(select(func.count(Student.id)))).scalar() or 0
    student_code = payload.student_code or f"SCIP{payload.batch_year}-{count + 1:03d}"
    student = Student(
        user_id=user.id,
        student_code=student_code,
        department_id=payload.department_id,
        course_id=payload.course_id,
        semester_id=payload.semester_id,
        batch_year=payload.batch_year,
        phone=payload.phone,
        guardian_email=payload.guardian_email,
        parent_notifications_consent=payload.parent_notifications_consent,
    )
    db.add(student)
    await db.flush()

    if payload.rfid_card_uid:
        uid = payload.rfid_card_uid.strip().upper()
        if (await db.execute(select(StudentRfidCard).where(StudentRfidCard.card_uid == uid))).scalar_one_or_none():
            raise HTTPException(status_code=400, detail="RFID card UID already assigned.")
        db.add(StudentRfidCard(card_uid=uid, student_id=student.id, status="active"))

    await record_audit_log(
        db,
        actor_user_id=admin.id,
        action="student.created",
        entity_type="student",
        entity_id=str(student.id),
        details=f"Created student {student_code} ({email})",
        ip_address=client_ip(request),
    )
    await db.commit()
    return {"id": student.id, "student_code": student_code, "email": email}


@router.patch("/students/{student_id}")
async def update_student(
    student_id: int,
    payload: StudentUpdate,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    student = (await db.execute(select(Student).where(Student.id == student_id))).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    user = (await db.execute(select(User).where(User.id == student.user_id))).scalar_one()

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.department_id is not None:
        student.department_id = payload.department_id
    if payload.course_id is not None:
        student.course_id = payload.course_id
    if payload.semester_id is not None:
        student.semester_id = payload.semester_id
    if payload.phone is not None:
        student.phone = payload.phone
    if payload.guardian_email is not None:
        student.guardian_email = payload.guardian_email
    if payload.parent_notifications_consent is not None:
        student.parent_notifications_consent = payload.parent_notifications_consent
    if payload.cgpa is not None:
        student.cgpa = payload.cgpa

    await record_audit_log(
        db,
        actor_user_id=admin.id,
        action="student.updated",
        entity_type="student",
        entity_id=str(student.id),
        details=f"Updated student {student.student_code}",
    )
    await db.commit()
    return {"status": "updated", "student_id": student.id}


@router.post("/students/import-csv")
async def import_students_csv(
    file: UploadFile = File(...),
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    raw = (await file.read()).decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))
    stu_role = (await db.execute(select(Role).where(Role.name == "student"))).scalar_one()
    dept_default = (await db.execute(select(Department).limit(1))).scalar_one_or_none()
    course_default = (await db.execute(select(Course).limit(1))).scalar_one_or_none()
    sem_default = (await db.execute(select(Semester).limit(1))).scalar_one_or_none()
    if not dept_default or not course_default or not sem_default:
        raise HTTPException(status_code=400, detail="Create at least one department, course, and semester before CSV import.")

    created = 0
    skipped = 0
    for row in reader:
        email = (row.get("email") or "").lower().strip()
        full_name = (row.get("full_name") or "").strip()
        password = (row.get("password") or "").strip()
        if not email or not full_name or len(password) < 8:
            skipped += 1
            continue
        if (await db.execute(select(User).where(User.email == email))).scalar_one_or_none():
            skipped += 1
            continue
        u = User(email=email, full_name=full_name, password_hash=hash_password(password), role_id=stu_role.id)
        db.add(u)
        await db.flush()
        db.add(NotificationPreference(user_id=u.id))
        code = (row.get("student_code") or "").strip() or f"SCIP-IMP-{u.id:04d}"
        s = Student(
            user_id=u.id,
            student_code=code,
            department_id=int(row.get("department_id") or dept_default.id),
            course_id=int(row.get("course_id") or course_default.id),
            semester_id=int(row.get("semester_id") or sem_default.id),
            phone=(row.get("phone") or "").strip(),
        )
        db.add(s)
        await db.flush()
        if row.get("rfid_card_uid"):
            db.add(StudentRfidCard(card_uid=row["rfid_card_uid"].strip().upper(), student_id=s.id))
        created += 1

    await record_audit_log(
        db,
        actor_user_id=admin.id,
        action="student.csv_import",
        entity_type="student",
        details=f"Imported {created} students, skipped {skipped}",
    )
    await db.commit()
    return {"created": created, "skipped": skipped}


@router.get("/faculty")
async def list_faculty(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(Faculty, User).join(User, Faculty.user_id == User.id))
    ).all()
    depts = {d.id: d for d in (await db.execute(select(Department))).scalars().all()}
    assigns = (await db.execute(select(FacultySubjectAssignment))).scalars().all()
    subjects = {s.id: s for s in (await db.execute(select(Subject))).scalars().all()}
    return [
        {
            "id": f.id,
            "user_id": u.id,
            "employee_code": f.employee_code,
            "full_name": u.full_name,
            "email": u.email,
            "is_active": u.is_active,
            "department_id": f.department_id,
            "department_code": depts[f.department_id].code if f.department_id in depts else "",
            "designation": f.designation,
            "office_room": f.office_room,
            "specialization": f.specialization,
            "assigned_subjects": [
                {"subject_id": a.subject_id, "code": subjects[a.subject_id].code, "name": subjects[a.subject_id].name}
                for a in assigns
                if a.faculty_id == f.id and a.subject_id in subjects
            ],
        }
        for f, u in rows
    ]


@router.post("/faculty")
async def create_faculty(
    payload: FacultyCreate,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    email = payload.email.lower().strip()
    if (await db.execute(select(User).where(User.email == email))).scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered.")
    fac_role = (await db.execute(select(Role).where(Role.name == "faculty"))).scalar_one()
    user = User(email=email, full_name=payload.full_name.strip(), password_hash=hash_password(payload.password), role_id=fac_role.id)
    db.add(user)
    await db.flush()
    db.add(NotificationPreference(user_id=user.id))
    count = (await db.execute(select(func.count(Faculty.id)))).scalar() or 0
    emp_code = payload.employee_code or f"FAC-{1000 + count + 1}"
    fac = Faculty(
        user_id=user.id,
        employee_code=emp_code,
        department_id=payload.department_id,
        designation=payload.designation,
        office_room=payload.office_room,
        specialization=payload.specialization,
    )
    db.add(fac)
    await record_audit_log(
        db,
        actor_user_id=admin.id,
        action="faculty.created",
        entity_type="faculty",
        details=f"Created faculty {emp_code} ({email})",
    )
    await db.commit()
    return {"id": fac.id, "employee_code": emp_code}


@router.post("/faculty/assign-subject")
async def assign_subject_to_faculty(
    payload: FacultyAssignSubject,
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(
            select(FacultySubjectAssignment).where(
                FacultySubjectAssignment.faculty_id == payload.faculty_id,
                FacultySubjectAssignment.subject_id == payload.subject_id,
                FacultySubjectAssignment.semester_id == payload.semester_id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return {"status": "already_assigned", "id": existing.id}
    row = FacultySubjectAssignment(**payload.model_dump())
    db.add(row)
    await db.commit()
    return {"status": "assigned", "id": row.id}


@router.get("/rfid/cards")
async def list_rfid_cards(db: AsyncSession = Depends(get_db)):
    cards = (await db.execute(select(StudentRfidCard).order_by(StudentRfidCard.id.desc()))).scalars().all()
    students = {
        s.id: (s, u)
        for s, u in (await db.execute(select(Student, User).join(User, Student.user_id == User.id))).all()
    }
    return [
        {
            "id": c.id,
            "card_uid": c.card_uid,
            "student_id": c.student_id,
            "student_code": students[c.student_id][0].student_code if c.student_id in students else "",
            "student_name": students[c.student_id][1].full_name if c.student_id in students else "",
            "status": c.status,
            "blocked_reason": c.blocked_reason,
            "issued_at": c.issued_at.isoformat(),
        }
        for c in cards
    ]


@router.post("/rfid/cards")
async def register_rfid_card(
    payload: RfidRegisterRequest,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    uid = payload.card_uid.strip().upper()
    if (await db.execute(select(StudentRfidCard).where(StudentRfidCard.card_uid == uid))).scalar_one_or_none():
        raise HTTPException(status_code=400, detail="RFID card UID already registered.")
    card = StudentRfidCard(card_uid=uid, student_id=payload.student_id, status="active")
    db.add(card)
    await record_audit_log(db, actor_user_id=admin.id, action="rfid.registered", entity_type="rfid_card", details=f"Linked {uid} to student #{payload.student_id}")
    await db.commit()
    return {"id": card.id, "card_uid": uid, "status": "active"}


@router.post("/rfid/cards/{card_id}/block")
async def block_rfid_card(
    card_id: int,
    payload: RfidBlockRequest,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    card = (await db.execute(select(StudentRfidCard).where(StudentRfidCard.id == card_id))).scalar_one_or_none()
    if not card:
        raise HTTPException(status_code=404, detail="RFID card not found.")
    card.status = "blocked_lost"
    card.blocked_reason = payload.reason
    await record_audit_log(db, actor_user_id=admin.id, action="rfid.blocked", entity_type="rfid_card", entity_id=str(card.id), details=f"Blocked {card.card_uid}: {payload.reason}")
    await db.commit()
    return {"status": "blocked_lost", "card_uid": card.card_uid}


@router.post("/rfid/cards/{card_id}/replace")
async def replace_rfid_card(
    card_id: int,
    payload: RfidReplaceRequest,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    old_card = (await db.execute(select(StudentRfidCard).where(StudentRfidCard.id == card_id))).scalar_one_or_none()
    if not old_card:
        raise HTTPException(status_code=404, detail="Original RFID card not found.")
    new_uid = payload.new_card_uid.strip().upper()
    if (await db.execute(select(StudentRfidCard).where(StudentRfidCard.card_uid == new_uid))).scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Replacement card UID already registered.")

    new_card = StudentRfidCard(card_uid=new_uid, student_id=old_card.student_id, status="active")
    db.add(new_card)
    await db.flush()
    old_card.status = "replaced"
    old_card.blocked_reason = payload.reason
    old_card.replaced_by_card_id = new_card.id
    await record_audit_log(db, actor_user_id=admin.id, action="rfid.replaced", entity_type="rfid_card", entity_id=str(old_card.id), details=f"Replaced {old_card.card_uid} -> {new_uid}")
    await db.commit()
    return {"old_card_uid": old_card.card_uid, "new_card_uid": new_uid, "new_card_id": new_card.id}


@router.get("/rfid/history")
async def rfid_scan_history(db: AsyncSession = Depends(get_db)):
    events = (await db.execute(select(DeviceEvent).order_by(desc(DeviceEvent.created_at)).limit(100))).scalars().all()
    devices = {d.id: d for d in (await db.execute(select(Device))).scalars().all()}
    return [
        {
            "id": e.id,
            "device_uid": devices[e.device_id].device_uid if e.device_id in devices else "unknown",
            "card_uid": e.card_uid,
            "event_type": e.event_type,
            "severity": e.severity,
            "outcome": e.outcome,
            "message": e.message,
            "offline_buffered": e.offline_buffered,
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]


@router.get("/devices")
async def list_devices(db: AsyncSession = Depends(get_db)):
    devices = (await db.execute(select(Device).order_by(Device.id.asc()))).scalars().all()
    rooms = {r.id: r for r in (await db.execute(select(Classroom))).scalars().all()}
    return [
        {
            "id": d.id,
            "device_uid": d.device_uid,
            "name": d.name,
            "device_type": d.device_type,
            "classroom_id": d.classroom_id,
            "classroom_code": rooms[d.classroom_id].room_code if d.classroom_id in rooms else None,
            "status": d.status,
            "rfid_reader_status": d.rfid_reader_status,
            "pir_sensor_status": d.pir_sensor_status,
            "firmware_version": d.firmware_version,
            "last_heartbeat_at": d.last_heartbeat_at.isoformat() if d.last_heartbeat_at else None,
            "is_demo_data": d.is_demo_data,
        }
        for d in devices
    ]


@router.post("/devices")
async def register_device(
    payload: DeviceRegisterRequest,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    uid = payload.device_uid.strip().upper()
    if (await db.execute(select(Device).where(Device.device_uid == uid))).scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Device UID already exists.")
    raw_key = generate_device_api_key()
    dev = Device(
        device_uid=uid,
        name=payload.name.strip(),
        device_type=payload.device_type,
        classroom_id=payload.classroom_id,
        api_key_hash=hash_api_key(raw_key),
        status="offline",
    )
    db.add(dev)
    await record_audit_log(db, actor_user_id=admin.id, action="device.registered", entity_type="device", details=f"Registered ESP32 {uid}")
    await db.commit()
    return {
        "id": dev.id,
        "device_uid": uid,
        "device_api_key": raw_key,
        "note": "Store this X-Device-Key securely in hardware/esp32/config.h; it will not be shown again.",
    }


@router.get("/attendance")
async def list_all_attendance(db: AsyncSession = Depends(get_db)):
    recs = (await db.execute(select(AttendanceRecord).order_by(desc(AttendanceRecord.marked_at)).limit(200))).scalars().all()
    sessions = {s.id: s for s in (await db.execute(select(AttendanceSession))).scalars().all()}
    subjects = {s.id: s for s in (await db.execute(select(Subject))).scalars().all()}
    students = {
        s.id: (s, u)
        for s, u in (await db.execute(select(Student, User).join(User, Student.user_id == User.id))).all()
    }
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "student_id": r.student_id,
            "student_code": students[r.student_id][0].student_code if r.student_id in students else "",
            "student_name": students[r.student_id][1].full_name if r.student_id in students else "",
            "subject_code": subjects[sessions[r.session_id].subject_id].code if r.session_id in sessions and sessions[r.session_id].subject_id in subjects else "",
            "status": r.status,
            "verification_status": r.verification_status,
            "source": r.source,
            "correction_reason": r.correction_reason,
            "marked_at": r.marked_at.isoformat(),
            "record_hash": r.record_hash[:16],
        }
        for r in recs
    ]


@router.patch("/attendance/{record_id}/correct")
async def admin_correct_attendance(
    record_id: int,
    payload: AttendanceCorrectionRequest,
    request: Request,
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    rec = (await db.execute(select(AttendanceRecord).where(AttendanceRecord.id == record_id))).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="Attendance record not found.")
    updated = await correct_attendance_record(
        db,
        record=rec,
        new_status=payload.status,
        reason=payload.reason,
        actor_user_id=admin.id,
        ip_address=client_ip(request),
    )
    return {"id": updated.id, "status": updated.status, "verification_status": updated.verification_status}


@router.get("/reports/attendance.pdf")
async def export_attendance_pdf(
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    rows_data = await list_all_attendance(db)
    total = len(rows_data)
    present = sum(1 for r in rows_data if r["status"] in ("present", "late", "excused"))
    pct = round((present / total) * 100.0, 1) if total else 0.0
    pdf_bytes = generate_attendance_report_pdf(
        title="Campus Attendance & Verification Audit Report",
        generated_by=admin.full_name,
        summary_lines=[
            f"Total Records Included: {total}",
            f"Present / Verified: {present} ({pct}%)",
        ],
        rows=rows_data,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="scip-attendance-report.pdf"'},
    )


@router.get("/academics/catalog")
async def get_academic_catalog(db: AsyncSession = Depends(get_db)):
    depts = (await db.execute(select(Department))).scalars().all()
    courses = (await db.execute(select(Course))).scalars().all()
    sems = (await db.execute(select(Semester))).scalars().all()
    subjects = (await db.execute(select(Subject))).scalars().all()
    rooms = (await db.execute(select(Classroom))).scalars().all()
    return {
        "departments": [{"id": d.id, "code": d.code, "name": d.name, "building": d.building} for d in depts],
        "courses": [{"id": c.id, "code": c.code, "name": c.name, "department_id": c.department_id} for c in courses],
        "semesters": [{"id": s.id, "name": s.name, "number": s.number, "academic_year": s.academic_year, "is_current": s.is_current} for s in sems],
        "subjects": [{"id": s.id, "code": s.code, "name": s.name, "department_id": s.department_id, "course_id": s.course_id, "semester_id": s.semester_id, "credits": s.credits, "is_lab": s.is_lab} for s in subjects],
        "classrooms": [
            {
                "id": r.id,
                "room_code": r.room_code,
                "name": r.name,
                "building": r.building,
                "floor": r.floor,
                "room_type": r.room_type,
                "capacity": r.capacity,
                "is_available": r.is_available,
                "current_activity_status": r.current_activity_status,
            }
            for r in rooms
        ],
    }


@router.post("/academics/departments")
async def create_department(payload: DepartmentCreate, db: AsyncSession = Depends(get_db)):
    d = Department(code=payload.code.upper().strip(), name=payload.name.strip(), building=payload.building.strip())
    db.add(d)
    await db.commit()
    return {"id": d.id, "code": d.code}


@router.post("/academics/courses")
async def create_course(payload: CourseCreate, db: AsyncSession = Depends(get_db)):
    c = Course(**payload.model_dump())
    db.add(c)
    await db.commit()
    return {"id": c.id, "code": c.code}


@router.post("/academics/subjects")
async def create_subject(payload: SubjectCreate, db: AsyncSession = Depends(get_db)):
    s = Subject(**payload.model_dump())
    db.add(s)
    await db.commit()
    return {"id": s.id, "code": s.code}


@router.post("/classrooms")
async def create_classroom(payload: ClassroomCreate, db: AsyncSession = Depends(get_db)):
    r = Classroom(**payload.model_dump())
    db.add(r)
    await db.commit()
    return {"id": r.id, "room_code": r.room_code}


@router.post("/timetables")
async def create_timetable_slot(payload: TimetableCreate, db: AsyncSession = Depends(get_db)):
    conflicts = await check_timetable_conflicts(
        db,
        semester_id=payload.semester_id,
        classroom_id=payload.classroom_id,
        faculty_id=payload.faculty_id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
    )
    if conflicts:
        alternatives = await suggest_alternative_slots(
            db,
            semester_id=payload.semester_id,
            classroom_id=payload.classroom_id,
            faculty_id=payload.faculty_id,
        )
        raise HTTPException(
            status_code=409,
            detail={"conflicts": conflicts, "alternative_suggestions": alternatives},
        )
    slot = Timetable(**payload.model_dump())
    db.add(slot)
    await db.commit()
    return {"id": slot.id, "status": "scheduled"}


@router.get("/timetables")
async def list_all_timetables(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(Timetable, Subject, Classroom, Faculty, User)
            .join(Subject, Timetable.subject_id == Subject.id)
            .join(Classroom, Timetable.classroom_id == Classroom.id)
            .join(Faculty, Timetable.faculty_id == Faculty.id)
            .join(User, Faculty.user_id == User.id)
        )
    ).all()
    return [
        {
            "id": t.id,
            "day_of_week": t.day_of_week,
            "start_time": t.start_time,
            "end_time": t.end_time,
            "session_type": t.session_type,
            "subject_id": s.id,
            "subject_code": s.code,
            "subject_name": s.name,
            "classroom_id": c.id,
            "classroom_code": c.room_code,
            "building": c.building,
            "faculty_id": f.id,
            "faculty_name": u.full_name,
        }
        for t, s, c, f, u in rows
    ]


@router.delete("/timetables/{slot_id}")
async def delete_timetable_slot(slot_id: int, db: AsyncSession = Depends(get_db)):
    slot = (await db.execute(select(Timetable).where(Timetable.id == slot_id))).scalar_one_or_none()
    if not slot:
        raise HTTPException(status_code=404, detail="Timetable slot not found.")
    await db.delete(slot)
    await db.commit()
    return {"status": "deleted"}


@router.post("/timetables/auto-generate/{semester_id}")
async def auto_generate_timetable(semester_id: int, db: AsyncSession = Depends(get_db)):
    return await generate_conflict_free_timetable(db, semester_id=semester_id)


@router.get("/library")
async def admin_library_overview(db: AsyncSession = Depends(get_db)):
    books = (await db.execute(select(LibraryBook).order_by(LibraryBook.id.asc()))).scalars().all()
    txs = (await db.execute(select(LibraryTransaction).order_by(desc(LibraryTransaction.borrowed_at)).limit(50))).scalars().all()
    analytics = await get_library_analytics(db)
    book_map = {b.id: b for b in books}
    students = {
        s.id: (s, u)
        for s, u in (await db.execute(select(Student, User).join(User, Student.user_id == User.id))).all()
    }
    return {
        "analytics": analytics,
        "books": [
            {
                "id": b.id,
                "isbn": b.isbn,
                "rfid_tag_uid": b.rfid_tag_uid,
                "title": b.title,
                "author": b.author,
                "category": b.category,
                "shelf_location": b.shelf_location,
                "total_copies": b.total_copies,
                "available_copies": b.available_copies,
            }
            for b in books
        ],
        "transactions": [
            {
                "id": tx.id,
                "book_title": book_map[tx.book_id].title if tx.book_id in book_map else "",
                "student_code": students[tx.student_id][0].student_code if tx.student_id in students else "",
                "student_name": students[tx.student_id][1].full_name if tx.student_id in students else "",
                "status": tx.status,
                "borrowed_at": tx.borrowed_at.isoformat(),
                "due_at": tx.due_at.isoformat(),
            }
            for tx in txs
        ],
    }


@router.post("/library/books")
async def add_library_book(payload: LibraryBookCreate, db: AsyncSession = Depends(get_db)):
    tag = payload.rfid_tag_uid.strip().upper() if payload.rfid_tag_uid else None
    if tag:
        existing_tag = (await db.execute(select(LibraryBook).where(LibraryBook.rfid_tag_uid == tag))).scalar_one_or_none()
        if existing_tag:
            raise HTTPException(status_code=400, detail="RFID book tag UID already registered.")
    book = LibraryBook(
        isbn=payload.isbn,
        rfid_tag_uid=tag,
        title=payload.title,
        author=payload.author,
        category=payload.category,
        shelf_location=payload.shelf_location,
        total_copies=payload.total_copies,
        available_copies=payload.total_copies,
        description=payload.description,
    )
    db.add(book)
    await db.commit()
    return {"id": book.id, "title": book.title, "rfid_tag_uid": book.rfid_tag_uid}


@router.get("/system/audit-logs")
async def get_audit_logs(db: AsyncSession = Depends(get_db)):
    valid, count, broken_id = await verify_audit_chain(db)
    logs = (await db.execute(select(AuditLog).order_by(desc(AuditLog.id)).limit(100))).scalars().all()
    return {
        "chain_integrity": {"valid": valid, "checked_entries": count, "broken_entry_id": broken_id},
        "logs": [
            {
                "id": l.id,
                "actor_user_id": l.actor_user_id,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "details": l.details,
                "entry_hash": l.entry_hash[:16],
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    }


@router.get("/system/roles")
async def get_roles_and_settings(db: AsyncSession = Depends(get_db)):
    roles = (await db.execute(select(Role))).scalars().all()
    perms = (await db.execute(select(Permission))).scalars().all()
    settings_rows = (await db.execute(select(SystemSetting))).scalars().all()
    return {
        "roles": [{"id": r.id, "name": r.name, "description": r.description} for r in roles],
        "permissions": [{"id": p.id, "code": p.code, "description": p.description} for p in perms],
        "settings": {s.key: s.value for s in settings_rows},
    }


@router.post("/system/backup")
async def create_backup(
    admin: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    os.makedirs(settings.BACKUP_DIR, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = os.path.join(settings.BACKUP_DIR, f"scip_backup_{ts}.json")
    snapshot = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "counts": {
            "students": (await db.execute(select(func.count(Student.id)))).scalar() or 0,
            "faculty": (await db.execute(select(func.count(Faculty.id)))).scalar() or 0,
            "attendance_records": (await db.execute(select(func.count(AttendanceRecord.id)))).scalar() or 0,
            "devices": (await db.execute(select(func.count(Device.id)))).scalar() or 0,
        },
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2)
    await record_audit_log(db, actor_user_id=admin.id, action="system.backup", entity_type="backup", details=f"Created backup {path}")
    await db.commit()
    return {"status": "backup_created", "file": path, "snapshot": snapshot}
