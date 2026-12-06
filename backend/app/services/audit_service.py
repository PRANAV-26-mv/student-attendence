from datetime import datetime, timezone
import hashlib
import json
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.library_campus import AuditLog


def compute_hash(prev_hash: str, payload: dict) -> str:
    serialized = json.dumps(payload, sort_keys=True, default=str)
    raw = f"{prev_hash}|{serialized}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


async def record_audit_log(
    db: AsyncSession,
    *,
    actor_user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str = "",
    details: str = "",
    ip_address: str = "system",
) -> AuditLog:
    last_res = await db.execute(select(AuditLog).order_by(desc(AuditLog.id)).limit(1))
    last_entry = last_res.scalar_one_or_none()
    prev_hash = last_entry.entry_hash if last_entry else "GENESIS"
    now = datetime.now(timezone.utc)
    entry_hash = compute_hash(
        prev_hash,
        {
            "actor_user_id": actor_user_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "details": details,
            "ip_address": ip_address,
            "created_at": now.isoformat(),
        },
    )
    log = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details,
        ip_address=ip_address,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
        created_at=now,
    )
    db.add(log)
    await db.flush()
    return log


async def verify_audit_chain(db: AsyncSession) -> tuple[bool, int, int | None]:
    res = await db.execute(select(AuditLog).order_by(AuditLog.id.asc()))
    rows = list(res.scalars().all())
    expected_prev = "GENESIS"
    for row in rows:
        if row.prev_hash != expected_prev:
            return False, len(rows), row.id
        ts = row.created_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        recomputed = compute_hash(
            row.prev_hash,
            {
                "actor_user_id": row.actor_user_id,
                "action": row.action,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "details": row.details,
                "ip_address": row.ip_address,
                "created_at": ts.isoformat(),
            },
        )
        if recomputed != row.entry_hash:
            return False, len(rows), row.id
        expected_prev = row.entry_hash
    return True, len(rows), None
