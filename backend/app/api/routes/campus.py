from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models import (
    AcademicNotice,
    AttendanceSession,
    Classroom,
    Device,
    EmergencyAlert,
    EnergyRecord,
    Faculty,
    LaboratoryAsset,
    LaboratoryBooking,
    LostFoundItem,
    Notification,
    QueueRecord,
    Role,
    SensorEvent,
    Subject,
    Timetable,
    User,
)
from app.schemas import (
    EmergencyAlertCreate,
    LabBookingCreate,
    LostFoundCreate,
    NotificationSendRequest,
    QueueJoinRequest,
    WhatIfSimRequest,
)
from app.services.ai_service import run_what_if_simulation
from app.services.realtime import realtime_hub

router = APIRouter(prefix="/api/campus", tags=["Smart Campus Services"])


@router.get("/digital-twin")
async def digital_twin_snapshot(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rooms = (await db.execute(select(Classroom))).scalars().all()
    devices = (await db.execute(select(Device))).scalars().all()
    sensor_events = (
        await db.execute(select(SensorEvent).order_by(desc(SensorEvent.recorded_at)).limit(40))
    ).scalars().all()
    energy = (await db.execute(select(EnergyRecord))).scalars().all()
    alerts = (
        await db.execute(select(EmergencyAlert).where(EmergencyAlert.is_active.is_(True)))
    ).scalars().all()

    dev_by_room: dict[int, list[dict]] = {}
    for d in devices:
        if d.classroom_id:
            dev_by_room.setdefault(d.classroom_id, []).append(
                {
                    "device_uid": d.device_uid,
                    "status": d.status,
                    "rfid_reader_status": d.rfid_reader_status,
                    "pir_sensor_status": d.pir_sensor_status,
                }
            )

    energy_by_room = {e.classroom_id: e for e in energy}

    return {
        "measurement_policy": "PIR sensors detect motion and activity only, not exact student headcount.",
        "rooms": [
            {
                "id": r.id,
                "room_code": r.room_code,
                "name": r.name,
                "building": r.building,
                "floor": r.floor,
                "room_type": r.room_type,
                "capacity": r.capacity,
                "is_available": r.is_available,
                "map_x": r.map_x,
                "map_y": r.map_y,
                "activity_status": r.current_activity_status,
                "last_activity_at": r.last_activity_at.isoformat() if r.last_activity_at else None,
                "devices": dev_by_room.get(r.id, []),
                "energy": {
                    "kwh_consumed": energy_by_room[r.id].kwh_consumed,
                    "idle_waste_kwh": energy_by_room[r.id].idle_waste_kwh,
                    "hvac_state": energy_by_room[r.id].hvac_state,
                }
                if r.id in energy_by_room
                else None,
            }
            for r in rooms
        ],
        "recent_sensor_events": [
            {
                "id": se.id,
                "classroom_id": se.classroom_id,
                "sensor_type": se.sensor_type,
                "activity_label": se.activity_label,
                "temperature_c": se.temperature_c,
                "light_lux": se.light_lux,
                "recorded_at": se.recorded_at.isoformat(),
            }
            for se in sensor_events
        ],
        "active_emergency_alerts": [
            {
                "id": a.id,
                "title": a.title,
                "severity": a.severity,
                "location": a.location,
                "instructions": a.instructions,
                "created_at": a.created_at.isoformat(),
            }
            for a in alerts
        ],
    }


@router.get("/navigation")
async def indoor_navigation(
    from_room: str,
    to_room: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rooms = {r.room_code.upper(): r for r in (await db.execute(select(Classroom))).scalars().all()}
    src = rooms.get(from_room.upper())
    dst = rooms.get(to_room.upper())
    if not src or not dst:
        raise HTTPException(status_code=404, detail="Source or destination room code not found.")

    steps = [f"Start at {src.room_code} ({src.building}, Floor {src.floor})."]
    if src.building != dst.building:
        steps.append(f"Exit {src.building} via Main Atrium Skywalk toward {dst.building}.")
    if src.floor != dst.floor:
        direction = "Take elevator/stairs up" if dst.floor > src.floor else "Take elevator/stairs down"
        steps.append(f"{direction} from Floor {src.floor} to Floor {dst.floor}.")
    steps.append(f"Proceed along corridor ({int(abs(dst.map_x - src.map_x) + 15)}m) to {dst.room_code} - {dst.name}.")

    return {
        "from": src.room_code,
        "to": dst.room_code,
        "estimated_walk_minutes": 2 if src.building == dst.building else 5,
        "steps": steps,
    }


@router.get("/labs")
async def list_labs_and_bookings(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    assets = (await db.execute(select(LaboratoryAsset))).scalars().all()
    rooms = {r.id: r for r in (await db.execute(select(Classroom))).scalars().all()}
    bookings = (
        await db.execute(select(LaboratoryBooking).order_by(desc(LaboratoryBooking.created_at)).limit(40))
    ).scalars().all()
    return {
        "assets": [
            {
                "id": a.id,
                "asset_code": a.asset_code,
                "name": a.name,
                "category": a.category,
                "status": a.status,
                "classroom_code": rooms[a.classroom_id].room_code if a.classroom_id in rooms else "",
            }
            for a in assets
        ],
        "bookings": [
            {
                "id": b.id,
                "asset_id": b.asset_id,
                "user_id": b.user_id,
                "start_time": b.start_time.isoformat(),
                "end_time": b.end_time.isoformat(),
                "purpose": b.purpose,
                "status": b.status,
            }
            for b in bookings
            if user.role.name in ("admin", "faculty") or b.user_id == user.id
        ],
    }


@router.post("/labs/bookings")
async def create_lab_booking(
    payload: LabBookingCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="End time must be after start time.")
    asset = (await db.execute(select(LaboratoryAsset).where(LaboratoryAsset.id == payload.asset_id))).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Laboratory asset not found.")

    booking = LaboratoryBooking(
        asset_id=payload.asset_id,
        user_id=user.id,
        start_time=payload.start_time,
        end_time=payload.end_time,
        purpose=payload.purpose,
        status="confirmed",
    )
    db.add(booking)
    await db.commit()
    return {"id": booking.id, "status": "confirmed"}


@router.get("/queues")
async def list_queues(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(QueueRecord).order_by(QueueRecord.created_at.asc()).limit(50))
    ).scalars().all()
    return [
        {
            "id": q.id,
            "service_point": q.service_point,
            "token_number": q.token_number,
            "status": q.status,
            "estimated_wait_minutes": q.estimated_wait_minutes,
            "is_mine": q.user_id == user.id,
            "created_at": q.created_at.isoformat(),
        }
        for q in rows
    ]


@router.post("/queues/join")
async def join_queue(
    payload: QueueJoinRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    waiting = (
        await db.execute(
            select(QueueRecord).where(
                QueueRecord.service_point == payload.service_point,
                QueueRecord.status == "waiting",
            )
        )
    ).scalars().all()
    prefix = payload.service_point[:3].upper()
    token = f"{prefix}-{100 + len(waiting) + 1}"
    rec = QueueRecord(
        service_point=payload.service_point,
        token_number=token,
        user_id=user.id,
        status="waiting",
        estimated_wait_minutes=(len(waiting) + 1) * 4,
    )
    db.add(rec)
    await db.commit()
    return {"id": rec.id, "token_number": token, "estimated_wait_minutes": rec.estimated_wait_minutes}


@router.get("/lost-found")
async def list_lost_found(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items = (await db.execute(select(LostFoundItem).order_by(desc(LostFoundItem.created_at)))).scalars().all()
    out = []
    for item in items:
        item_tags = {t.strip().lower() for t in (item.tags or "").split(",") if t.strip()}
        matches = []
        for other in items:
            if other.id == item.id or other.item_type == item.item_type:
                continue
            other_tags = {t.strip().lower() for t in (other.tags or "").split(",") if t.strip()}
            overlap = item_tags & other_tags
            sig_match = bool(item.image_signature and item.image_signature == other.image_signature)
            if overlap or sig_match:
                matches.append({"id": other.id, "title": other.title, "score": len(overlap) + (3 if sig_match else 0)})
        out.append(
            {
                "id": item.id,
                "item_type": item.item_type,
                "title": item.title,
                "description": item.description,
                "location": item.location,
                "tags": item.tags,
                "status": item.status,
                "potential_matches": matches,
                "created_at": item.created_at.isoformat(),
            }
        )
    return out


@router.post("/lost-found")
async def report_lost_found(
    payload: LostFoundCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = LostFoundItem(reporter_user_id=user.id, **payload.model_dump())
    db.add(item)
    await db.commit()
    return {"id": item.id, "status": "open"}


@router.get("/notices")
async def list_notices(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(AcademicNotice).order_by(desc(AcademicNotice.created_at)).limit(30))).scalars().all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "content": n.content,
            "priority": n.priority,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.get("/notifications")
async def list_my_notifications(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(Notification).order_by(desc(Notification.created_at)).limit(50)
    if user.role.name != "admin":
        q = q.where(Notification.user_id == user.id)
    rows = (await db.execute(q)).scalars().all()
    return [
        {
            "id": n.id,
            "user_id": n.user_id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "is_essential": n.is_essential,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/notifications/{notif_id}/read")
async def mark_my_notification_read(
    notif_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(Notification).where(Notification.id == notif_id)
    if user.role.name != "admin":
        q = q.where(Notification.user_id == user.id)
    n = (await db.execute(q)).scalar_one_or_none()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    await db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/notifications/send")
async def send_campus_notification(
    payload: NotificationSendRequest,
    user: User = Depends(require_roles("admin", "faculty")),
    db: AsyncSession = Depends(get_db),
):
    audience_roles = {
        "all": ["student", "faculty", "admin"],
        "students": ["student"],
        "faculty": ["faculty"],
        "admins": ["admin"],
        "students_and_admins": ["student", "admin"],
    }[payload.audience]

    role_rows = (await db.execute(select(Role).where(Role.name.in_(audience_roles)))).scalars().all()
    role_ids = [r.id for r in role_rows]
    target_users = (
        await db.execute(select(User).where(User.role_id.in_(role_ids), User.is_active.is_(True)))
    ).scalars().all()

    count = 0
    for target in target_users:
        db.add(
            Notification(
                user_id=target.id,
                title=payload.title,
                message=f"{payload.message} (From: {user.full_name})",
                category=payload.category,
                is_essential=payload.is_essential,
            )
        )
        count += 1

    await db.commit()
    await realtime_hub.broadcast(
        "notification.created",
        {"title": payload.title, "audience": payload.audience, "recipients": count},
    )
    return {"status": "sent", "recipients": count}


@router.post("/emergency-alerts")
async def create_emergency_alert(
    payload: EmergencyAlertCreate,
    user: User = Depends(require_roles("admin", "faculty")),
    db: AsyncSession = Depends(get_db),
):
    alert = EmergencyAlert(
        title=payload.title,
        severity=payload.severity,
        location=payload.location,
        instructions=payload.instructions,
        created_by_user_id=user.id,
        is_active=True,
    )
    db.add(alert)
    await db.commit()
    await realtime_hub.broadcast(
        "emergency.alert",
        {"id": alert.id, "title": alert.title, "severity": alert.severity, "location": alert.location},
    )
    return {"id": alert.id, "status": "active"}


@router.post("/emergency-alerts/{alert_id}/resolve")
async def resolve_emergency_alert(
    alert_id: int,
    user: User = Depends(require_roles("admin", "faculty")),
    db: AsyncSession = Depends(get_db),
):
    alert = (await db.execute(select(EmergencyAlert).where(EmergencyAlert.id == alert_id))).scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.is_active = False
    alert.resolved_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": alert.id, "status": "resolved"}


@router.post("/simulator/what-if")
async def what_if_simulator(
    payload: WhatIfSimRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rooms = (await db.execute(select(Classroom))).scalars().all()
    from app.models import Student
    from sqlalchemy import func

    stu_count = (await db.execute(select(func.count(Student.id)))).scalar() or 0
    return run_what_if_simulation(
        current_rooms=max(1, len(rooms)),
        current_students=stu_count,
        target_utilization_pct=payload.target_utilization_pct,
        eco_hvac_enabled=payload.eco_hvac_enabled,
        pir_auto_cutoff=payload.pir_auto_cutoff,
    )


@router.get("/resource-planning")
async def smart_resource_planning(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Module 3: Smart Academic Resource Planning & Timetable with PIR + LED room state."""
    rooms = (await db.execute(select(Classroom))).scalars().all()
    tt_rows = (
        await db.execute(
            select(Timetable, Subject, Classroom, Faculty, User)
            .join(Subject, Timetable.subject_id == Subject.id)
            .join(Classroom, Timetable.classroom_id == Classroom.id)
            .join(Faculty, Timetable.faculty_id == Faculty.id)
            .join(User, Faculty.user_id == User.id)
        )
    ).all()
    active_sessions = (
        await db.execute(select(AttendanceSession).where(AttendanceSession.status == "active"))
    ).scalars().all()
    active_room_ids = {s.classroom_id for s in active_sessions}
    energy_by_room = {e.classroom_id: e for e in (await db.execute(select(EnergyRecord))).scalars().all()}

    room_status = []
    for r in rooms:
        pir_active = r.current_activity_status == "activity_detected"
        has_session = r.id in active_room_ids
        if pir_active:
            led_state = "occupied"
        elif has_session or (r.id in energy_by_room and energy_by_room[r.id].hvac_state == "idle_alert"):
            led_state = "idle_waste"
        else:
            led_state = "available"

        room_status.append(
            {
                "id": r.id,
                "room_code": r.room_code,
                "name": r.name,
                "building": r.building,
                "room_type": r.room_type,
                "capacity": r.capacity,
                "pir_activity": r.current_activity_status,
                "led_state": led_state,
                "scheduled_slots_count": sum(1 for t, _, _, _, _ in tt_rows if t.classroom_id == r.id),
                "idle_waste_kwh": energy_by_room[r.id].idle_waste_kwh if r.id in energy_by_room else 0.0,
            }
        )

    return {
        "measurement_policy": "PIR detects motion/activity only (not exact headcount) and drives Green/Red/Amber room LED indicators.",
        "rooms": room_status,
        "timetable": [
            {
                "id": t.id,
                "day_of_week": t.day_of_week,
                "start_time": t.start_time,
                "end_time": t.end_time,
                "session_type": t.session_type,
                "subject_code": s.code,
                "subject_name": s.name,
                "classroom_code": c.room_code,
                "building": c.building,
                "faculty_name": u.full_name,
            }
            for t, s, c, _, u in tt_rows
        ],
    }
