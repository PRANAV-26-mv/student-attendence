from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import authenticate_device
from app.models.academic import Classroom
from app.models.iot_attendance import Device, DeviceEvent, SensorEvent
from app.schemas import (
    DeviceHeartbeatPayload,
    RfidBatchSyncPayload,
    RfidScanPayload,
    SensorEventPayload,
)
from app.services.attendance_service import process_rfid_scan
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
    now = datetime.now(timezone.utc)
    device.status = "online"
    device.last_heartbeat_at = now

    if not device.classroom_id:
        return {"status": "ignored", "reason": "Device has no assigned classroom."}

    # PIR detects motion/activity ONLY, never exact student headcount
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

    await db.commit()

    await realtime_hub.broadcast(
        "sensor.activity",
        {
            "device_uid": device.device_uid,
            "classroom_id": device.classroom_id,
            "classroom_code": classroom.room_code if classroom else "",
            "sensor_type": payload.sensor_type,
            "activity_label": activity_label,
            "measurement_scope": "motion_activity_only_not_headcount",
            "temperature_c": payload.temperature_c,
            "light_lux": payload.light_lux,
            "recorded_at": now.isoformat(),
        },
    )
    return {
        "status": "recorded",
        "activity_label": activity_label,
        "measurement_note": "PIR detects motion/activity, not exact headcount.",
    }
