from datetime import datetime, timezone
import hmac
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import decode_access_token, verify_api_key
from app.models.auth import Permission, Role, RolePermission, User, UserSession
from app.models.iot_attendance import Device


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
    scip_access_token: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
) -> User:
    token = scip_access_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
        )

    user_id = int(payload["sub"])
    session_id = payload.get("sid", "")

    sess_res = await db.execute(
        select(UserSession).where(
            UserSession.session_id == session_id,
            UserSession.user_id == user_id,
            UserSession.revoked.is_(False),
        )
    )
    session = sess_res.scalar_one_or_none()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session revoked or expired.",
        )
    now = datetime.now(timezone.utc)
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )

    # CSRF check for cookie-authenticated mutating requests
    if (
        scip_access_token
        and request.method in ("POST", "PUT", "PATCH", "DELETE")
        and not request.url.path.startswith("/api/auth/login")
        and not request.url.path.startswith("/api/auth/logout")
    ):
        csrf_cookie = request.cookies.get("scip_csrf")
        csrf_header = request.headers.get("X-CSRF-Token")
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed.",
            )

    user_res = await db.execute(
        select(User)
        .options(
            selectinload(User.role).selectinload(Role.role_permissions).selectinload(RolePermission.permission),
            selectinload(User.student_profile),
            selectinload(User.faculty_profile),
        )
        .where(User.id == user_id)
    )
    user = user_res.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated or unavailable.",
        )
    return user


def require_roles(*allowed_roles: str):
    async def _role_checker(user: User = Depends(get_current_user)) -> User:
        if user.role.name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role.name}' is not authorized for this resource.",
            )
        return user

    return _role_checker


def require_permission(perm_code: str):
    async def _perm_checker(user: User = Depends(get_current_user)) -> User:
        perms = {rp.permission.code for rp in user.role.role_permissions}
        if "*" not in perms and perm_code not in perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {perm_code}",
            )
        return user

    return _perm_checker


async def authenticate_device(
    x_device_id: str | None = Header(default=None, alias="X-Device-ID"),
    x_device_key: str | None = Header(default=None, alias="X-Device-Key"),
    db: AsyncSession = Depends(get_db),
) -> Device:
    if not x_device_id or not x_device_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Device authentication headers X-Device-ID and X-Device-Key are required.",
        )
    res = await db.execute(select(Device).where(Device.device_uid == x_device_id))
    device = res.scalar_one_or_none()
    if not device or not verify_api_key(x_device_key, device.api_key_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid ESP32 device credentials.",
        )
    return device
