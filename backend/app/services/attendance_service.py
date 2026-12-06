from datetime import datetime, timezone
import hashlib
import json
from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_password
from app.models.academic import Classroom, Student, Subject
from app.models.auth import User
from app.models.iot_attendance import (
    AttendanceRecord,
    AttendanceSession,
    Device,
    DeviceEvent,
    StudentRfidCard,
)
from app.models.library_campus import Notification
from app.services.audit_service import record_audit_log
from app.services.realtime import realtime_hub


def compute_attendance_hash(
    prev_hash: str,
    session_id: int,
    student_id: int,
    status: str,
    marked_at: datetime,
) -> str:
    payload = f"{prev_hash}|{session_id}|{student_id}|{status}|{marked_at.isoformat()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def process_rfid_scan(
    db: AsyncSession,
    *,
    device: Device,
    card_uid: str,
    scanned_at: datetime | None = None,
    offline_buffered: bool = False,
    verification_pin: str | None = None,
) -> dict:
    """
    Transactionally validates an RFID card scan from an authenticated ESP32 node
    against an active attendance session and records tamper-evident attendance.
    """
    normalized_uid = card_uid.strip().upper()
    now = datetime.now(timezone.utc)
    event_time = scanned_at or now

    # 1. Lookup RFID card
    card_res = await db.execute(
        select(StudentRfidCard).where(StudentRfidCard.card_uid == normalized_uid)
    )
    card = card_res.scalar_one_or_none()
    if not card:
        db.add(
            DeviceEvent(
                device_id=device.id,
                card_uid=normalized_uid,
                event_type="rfid_scan",
                severity="warning",
                outcome="invalid_card",
                message=f"Unregistered RFID UID {normalized_uid}",
                offline_buffered=offline_buffered,
            )
        )
        await db.commit()
        return {
            "status": "invalid_card",
            "message": "Unregistered card",
            "card_uid": normalized_uid,
        }

    # 2. Check card status (block lost/replaced/inactive)
    if card.status != "active":
        db.add(
            DeviceEvent(
                device_id=device.id,
                card_uid=normalized_uid,
                event_type="rfid_scan",
                severity="warning",
                outcome=f"card_{card.status}",
                message=f"Blocked/inactive card scan ({card.status})",
                offline_buffered=offline_buffered,
            )
        )
        await db.commit()
        return {
            "status": "blocked",
            "message": f"Card {card.status}",
            "card_uid": normalized_uid,
        }

    stu_res = await db.execute(select(Student).where(Student.id == card.student_id))
    student = stu_res.scalar_one_or_none()
    if not student:
        return {"status": "error", "message": "Student record missing"}

    user_res = await db.execute(select(User).where(User.id == student.user_id))
    student_user = user_res.scalar_one_or_none()
    if not student_user or not student_user.is_active:
        return {"status": "blocked", "message": "Account inactive"}

    # 3. Verify active attendance session in device classroom
    if not device.classroom_id:
        return {"status": "error", "message": "Device not assigned to classroom"}

    sess_res = await db.execute(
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
    session = sess_res.scalar_one_or_none()
    if not session:
        db.add(
            DeviceEvent(
                device_id=device.id,
                card_uid=normalized_uid,
                event_type="rfid_scan",
                severity="info",
                outcome="no_active_session",
                message="No active attendance session in classroom",
                offline_buffered=offline_buffered,
            )
        )
        await db.commit()
        return {
            "status": "no_session",
            "message": "No active session",
            "student_name": student_user.full_name,
        }

    # 4. Duplicate prevention
    dup_res = await db.execute(
        select(AttendanceRecord).where(
            and_(
                AttendanceRecord.session_id == session.id,
                AttendanceRecord.student_id == student.id,
            )
        )
    )
    existing_rec = dup_res.scalar_one_or_none()
    if existing_rec:
        db.add(
            DeviceEvent(
                device_id=device.id,
                card_uid=normalized_uid,
                event_type="rfid_scan",
                severity="info",
                outcome="duplicate",
                message=f"Duplicate scan prevented for {student.student_code}",
                offline_buffered=offline_buffered,
            )
        )
        await db.commit()
        return {
            "status": "duplicate",
            "message": "Already marked",
            "student_name": student_user.full_name,
            "student_code": student.student_code,
        }

    # 5. Secondary verification policy check
    # Note: RFID card scan alone is NOT proof of physical identity.
    verification_status = "rfid_recorded"
    if session.requires_supervised_verification:
        if verification_pin and student.verification_pin_hash and verify_password(verification_pin, student.verification_pin_hash):
            verification_status = "verified_pin"
        else:
            verification_status = "pending_supervision"

    # 6. Compute tamper-evident hash chain link
    last_rec_res = await db.execute(
        select(AttendanceRecord).order_by(desc(AttendanceRecord.id)).limit(1)
    )
    last_rec = last_rec_res.scalar_one_or_none()
    prev_hash = last_rec.record_hash if last_rec else "GENESIS"
    rec_hash = compute_attendance_hash(prev_hash, session.id, student.id, "present", now)

    record = AttendanceRecord(
        session_id=session.id,
        student_id=student.id,
        device_id=device.id,
        card_uid=normalized_uid,
        status="present",
        verification_status=verification_status,
        source="offline_sync" if offline_buffered else "rfid",
        marked_at=now,
        prev_record_hash=prev_hash,
        record_hash=rec_hash,
        is_demo_data=device.is_demo_data or student.is_demo_data,
    )
    db.add(record)

    subj_res = await db.execute(select(Subject).where(Subject.id == session.subject_id))
    subject = subj_res.scalar_one_or_none()
    room_res = await db.execute(select(Classroom).where(Classroom.id == device.classroom_id))
    classroom = room_res.scalar_one_or_none()

    db.add(
        DeviceEvent(
            device_id=device.id,
            card_uid=normalized_uid,
            event_type="offline_sync" if offline_buffered else "rfid_scan",
            severity="info",
            outcome="recorded",
            message=f"Attendance recorded for {student.student_code} ({verification_status})",
            payload_json=json.dumps({"scanned_at": event_time.isoformat()}),
            offline_buffered=offline_buffered,
        )
    )
    db.add(
        Notification(
            user_id=student_user.id,
            title="Attendance Recorded",
            message=f"Marked present for {subject.code if subject else 'Session'} in {classroom.room_code if classroom else 'Classroom'} ({verification_status}).",
            category="attendance",
            is_essential=False,
        )
    )
    await record_audit_log(
        db,
        actor_user_id=None,
        action="attendance.rfid_recorded",
        entity_type="attendance_record",
        entity_id=f"{session.id}:{student.id}",
        details=f"Device {device.device_uid} scanned {normalized_uid}; verification={verification_status}",
    )
    await db.commit()
    await db.refresh(record)

    await realtime_hub.broadcast(
        "attendance.recorded",
        {
            "record_id": record.id,
            "session_id": session.id,
            "student_id": student.id,
            "student_code": student.student_code,
            "student_name": student_user.full_name,
            "subject_code": subject.code if subject else "",
            "classroom_code": classroom.room_code if classroom else "",
            "verification_status": verification_status,
            "source": record.source,
            "marked_at": record.marked_at.isoformat(),
        },
    )

    return {
        "status": "recorded",
        "message": "Pending faculty check" if verification_status == "pending_supervision" else "Present marked",
        "student_name": student_user.full_name,
        "student_code": student.student_code,
        "verification_status": verification_status,
        "record_id": record.id,
    }


async def correct_attendance_record(
    db: AsyncSession,
    *,
    record: AttendanceRecord,
    new_status: str,
    reason: str,
    actor_user_id: int,
    ip_address: str = "system",
) -> AttendanceRecord:
    if not reason or len(reason.strip()) < 4:
        raise ValueError("A detailed correction reason is required for the audit trail.")
    old_status = record.status
    record.status = new_status
    record.verification_status = "manual_correction"
    record.correction_reason = reason.strip()
    record.corrected_by_user_id = actor_user_id
    record.record_hash = compute_attendance_hash(
        record.prev_record_hash,
        record.session_id,
        record.student_id,
        new_status,
        record.marked_at,
    )
    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="attendance.corrected",
        entity_type="attendance_record",
        entity_id=str(record.id),
        details=f"Status changed {old_status} -> {new_status}; reason: {reason.strip()}",
        ip_address=ip_address,
    )
    await db.commit()
    await db.refresh(record)
    return record
