from datetime import datetime, timedelta, timezone
import os
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.rate_limit import client_ip, rate_limiter
from app.core.security import (
    create_access_token,
    generate_csrf_token,
    generate_reset_token,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    hash_token,
    verify_password,
    verify_totp_code,
)
from app.models.auth import (
    LoginActivity,
    PasswordResetToken,
    Role,
    RolePermission,
    User,
    UserSession,
)
from app.models.library_campus import NotificationPreference
from app.schemas import (
    Enable2FARequest,
    ForgotPasswordRequest,
    InitialSetupRequest,
    LoginRequest,
    ResetPasswordRequest,
)
from app.services.audit_service import record_audit_log
from app.services.email_service import send_email_message
from app.services.provisioning import provision_admin, seed_demo_data

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.get("/bootstrap-status")
async def bootstrap_status(db: AsyncSession = Depends(get_db)):
    user_count = (await db.execute(select(func.count(User.id)))).scalar() or 0
    return {"initialized": user_count > 0, "user_count": user_count}


@router.get("/demo-accounts")
async def get_demo_accounts(db: AsyncSession = Depends(get_db)):
    if os.getenv("SCIP_AUTO_SEED_DEMO", "").lower() != "true":
        return {"enabled": False, "accounts": []}

    accounts = []
    candidates = [
        ("admin", "Admin Command Portal", os.getenv("SCIP_INITIAL_ADMIN_EMAIL", ""), os.getenv("SCIP_INITIAL_ADMIN_PASSWORD", "")),
        ("faculty", "Faculty Teaching Portal", os.getenv("SCIP_DEMO_FACULTY_EMAIL", ""), os.getenv("SCIP_DEMO_FACULTY_PASSWORD", "")),
        ("student", "Student Intelligence Portal", os.getenv("SCIP_DEMO_STUDENT_EMAIL", ""), os.getenv("SCIP_DEMO_STUDENT_PASSWORD", "")),
    ]
    for role_name, label, email, pw in candidates:
        if not email or not pw:
            continue
        user_exists = (await db.execute(select(User.id).where(User.email == email.lower().strip(), User.is_active.is_(True)))).scalar_one_or_none()
        if user_exists:
            accounts.append({
                "role": role_name,
                "label": label,
                "email": email.lower().strip(),
                "password": pw,
            })
    return {"enabled": len(accounts) > 0, "accounts": accounts}


@router.post("/setup-initial")
async def setup_initial_campus(
    payload: InitialSetupRequest,
    db: AsyncSession = Depends(get_db),
):
    user_count = (await db.execute(select(func.count(User.id)))).scalar() or 0
    if user_count > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform is already initialized.",
        )

    admin_user = await provision_admin(
        db,
        email=payload.admin_email,
        password=payload.admin_password,
        full_name=payload.admin_name,
    )
    seeded = None
    if payload.seed_campus_blocks:
        seeded = await seed_demo_data(
            db,
            faculty_email=payload.faculty_email or "faculty@gmail.com",
            faculty_password=payload.faculty_password,
            student_email=payload.student_email or "student@gmail.com",
            student_password=payload.student_password,
        )
    return {
        "status": "initialized",
        "admin_email": admin_user.email,
        "seeded": seeded,
    }


async def _authenticate_and_issue_cookies(
    *,
    portal: str | None,
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession,
):
    if portal is not None and portal not in ("admin", "faculty", "student"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown login portal.")

    settings = get_settings()
    ip = client_ip(request)
    rate_limiter.check(f"login:{ip}:{portal or 'unified'}", settings.RATE_LIMIT_LOGIN_PER_MINUTE, 60)

    email = payload.email.lower().strip()
    ua = request.headers.get("User-Agent", "")[:250]

    res = await db.execute(
        select(User)
        .options(
            selectinload(User.role).selectinload(Role.role_permissions).selectinload(RolePermission.permission),
            selectinload(User.student_profile),
            selectinload(User.faculty_profile),
        )
        .where(User.email == email)
    )
    user = res.scalar_one_or_none()
    effective_portal = portal or (user.role.name if user else "unified")

    if not user or not verify_password(payload.password, user.password_hash):
        db.add(
            LoginActivity(
                user_id=user.id if user else None,
                email=email,
                portal_type=effective_portal,
                success=False,
                failure_reason="Invalid credentials",
                ip_address=ip,
                user_agent=ua,
            )
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if not user.is_active:
        db.add(
            LoginActivity(
                user_id=user.id,
                email=email,
                portal_type=effective_portal,
                success=False,
                failure_reason="Account deactivated",
                ip_address=ip,
                user_agent=ua,
            )
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated. Contact administrator.")

    if portal is not None and user.role.name != portal:
        db.add(
            LoginActivity(
                user_id=user.id,
                email=email,
                portal_type=portal,
                success=False,
                failure_reason=f"Role mismatch ({user.role.name} attempted {portal} login)",
                ip_address=ip,
                user_agent=ua,
            )
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This account belongs to the {user.role.name} portal, not the {portal} portal.",
        )

    if user.totp_enabled:
        if not payload.totp_code:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="2FA_REQUIRED",
            )
        if not verify_totp_code(user.totp_secret or "", payload.totp_code):
            db.add(
                LoginActivity(
                    user_id=user.id,
                    email=email,
                    portal_type=user.role.name,
                    success=False,
                    failure_reason="Invalid 2FA code",
                    ip_address=ip,
                    user_agent=ua,
                )
            )
            await db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid two-factor authentication code.")

    session_id = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    db.add(
        UserSession(
            session_id=session_id,
            user_id=user.id,
            ip_address=ip,
            user_agent=ua,
            expires_at=expires_at,
        )
    )
    user.last_login_at = now
    db.add(
        LoginActivity(
            user_id=user.id,
            email=email,
            portal_type=user.role.name,
            success=True,
            ip_address=ip,
            user_agent=ua,
        )
    )
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.login",
        entity_type="user",
        entity_id=str(user.id),
        details=f"Logged into {user.role.name} portal",
        ip_address=ip,
    )
    await db.commit()

    access_token = create_access_token(user.id, user.role.name, session_id)
    csrf_token = generate_csrf_token()

    response.set_cookie(
        key="scip_access_token",
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="scip_csrf",
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )

    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.name,
            "totp_enabled": user.totp_enabled,
            "is_demo_data": user.is_demo_data,
        },
        "csrf_token": csrf_token,
    }


@router.post("/login")
async def unified_login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    return await _authenticate_and_issue_cookies(
        portal=None,
        payload=payload,
        request=request,
        response=response,
        db=db,
    )


@router.post("/login/{portal}")
async def portal_login(
    portal: str,
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    return await _authenticate_and_issue_cookies(
        portal=portal,
        payload=payload,
        request=request,
        response=response,
        db=db,
    )


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    token = request.cookies.get("scip_access_token")
    if token:
        from app.core.security import decode_access_token

        payload = decode_access_token(token)
        if payload and payload.get("sid"):
            res = await db.execute(
                select(UserSession).where(UserSession.session_id == payload["sid"])
            )
            sess = res.scalar_one_or_none()
            if sess:
                sess.revoked = True
                await db.commit()
    response.delete_cookie("scip_access_token", path="/")
    response.delete_cookie("scip_csrf", path="/")
    return {"status": "logged_out"}


@router.get("/me")
async def get_me(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pref_res = await db.execute(
        select(NotificationPreference).where(NotificationPreference.user_id == user.id)
    )
    pref = pref_res.scalar_one_or_none()
    perms = [rp.permission.code for rp in user.role.role_permissions]
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.name,
        "permissions": perms,
        "totp_enabled": user.totp_enabled,
        "is_demo_data": user.is_demo_data,
        "student_id": user.student_profile.id if user.student_profile else None,
        "student_code": user.student_profile.student_code if user.student_profile else None,
        "faculty_id": user.faculty_profile.id if user.faculty_profile else None,
        "employee_code": user.faculty_profile.employee_code if user.faculty_profile else None,
        "csrf_token": request.cookies.get("scip_csrf"),
        "notification_preferences": {
            "email_enabled": pref.email_enabled if pref else True,
            "attendance_alerts": pref.attendance_alerts if pref else True,
            "timetable_changes": pref.timetable_changes if pref else True,
            "assignment_reminders": pref.assignment_reminders if pref else True,
            "library_due_alerts": pref.library_due_alerts if pref else True,
        },
    }


@router.post("/2fa/setup")
async def setup_2fa(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    secret = generate_totp_secret()
    user.totp_secret = secret
    await db.commit()
    return {
        "secret": secret,
        "otpauth_uri": get_totp_uri(secret, user.email),
    }


@router.post("/2fa/enable")
async def enable_2fa(
    payload: Enable2FARequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not user.totp_secret or not verify_totp_code(user.totp_secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid 2FA verification code.")
    user.totp_enabled = True
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.2fa_enabled",
        entity_type="user",
        entity_id=str(user.id),
        details="Enabled TOTP two-factor authentication",
    )
    await db.commit()
    return {"totp_enabled": True}


@router.post("/2fa/disable")
async def disable_2fa(
    payload: Enable2FARequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if user.totp_enabled and not verify_totp_code(user.totp_secret or "", payload.code):
        raise HTTPException(status_code=400, detail="Invalid 2FA code.")
    user.totp_enabled = False
    user.totp_secret = None
    await db.commit()
    return {"totp_enabled": False}


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    rate_limiter.check(f"forgot:{client_ip(request)}", 5, 60)
    email = payload.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user and user.is_active:
        raw_token = generate_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            )
        )
        await db.commit()
        send_email_message(
            user.email,
            "SCIP Password Reset Request",
            f"Use this reset token within 30 minutes to reset your SCIP password:\n\nToken: {raw_token}\n\nIf you did not request this, ignore this message.",
        )
    # Always return generic message to avoid email enumeration
    return {"message": "If an active account matches that email, password reset instructions have been sent."}


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    t_hash = hash_token(payload.token)
    res = await db.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == t_hash,
            PasswordResetToken.used.is_(False),
        )
    )
    record = res.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=400, detail="Invalid or already used reset token.")
    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Reset token has expired.")

    user = (await db.execute(select(User).where(User.id == record.user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    record.used = True
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.password_reset",
        entity_type="user",
        entity_id=str(user.id),
        details="Password reset completed via verified token",
    )
    await db.commit()
    return {"message": "Password updated successfully. You may now sign in."}


@router.get("/login-activity")
async def get_login_activity(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(LoginActivity).order_by(desc(LoginActivity.created_at)).limit(50)
    if user.role.name != "admin":
        q = q.where(LoginActivity.user_id == user.id)
    rows = (await db.execute(q)).scalars().all()
    return [
        {
            "id": r.id,
            "email": r.email,
            "portal_type": r.portal_type,
            "success": r.success,
            "failure_reason": r.failure_reason,
            "ip_address": r.ip_address,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
