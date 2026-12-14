from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from app.audit.service import record_security_event
from app.config import get_settings
from app.database import get_db
from app.models import User, UserSession
from app.security.crypto import (
    create_signed_challenge,
    decrypt_secret,
    encrypt_secret,
    generate_opaque_token,
    hash_password,
    needs_rehash,
    sha256_hex,
    verify_password,
    verify_signed_challenge,
)
from app.security.dependencies import extract_client_ip, get_current_session
from app.security.rate_limit import login_rate_limiter
from app.security.totp import build_provisioning_uri, generate_totp_secret, render_qr_data_url, verify_totp_code

router = APIRouter(prefix="/api/auth", tags=["auth"])


class BootstrapAdminPayload(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=12, max_length=256)


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class VerifyMfaPayload(BaseModel):
    challenge_token: str = Field(min_length=16)
    totp_code: str = Field(min_length=6, max_length=8)


@router.post("/bootstrap")
def bootstrap_first_admin(payload: BootstrapAdminPayload, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    ip = extract_client_ip(request)
    existing_count = db.execute(select(func.count(User.id))).scalar_one()
    if existing_count > 0:
        record_security_event(db, "BOOTSTRAP_REJECTED", payload.username.strip(), ip, "Users already initialized")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Initial setup is already completed.")

    uname = payload.username.strip()
    user = User(username=uname, password_hash=hash_password(payload.password), mfa_enabled=False, is_active=True)
    db.add(user)
    db.commit()
    db.refresh(user)
    record_security_event(db, "ADMIN_BOOTSTRAPPED", uname, ip, "Initial administrator created via web setup")

    fresh_secret = generate_totp_secret()
    challenge = create_signed_challenge(
        {"uid": user.id, "mode": "enroll", "secret_enc": encrypt_secret(fresh_secret)},
        ttl_seconds=settings.mfa_challenge_ttl_seconds,
    )
    uri = build_provisioning_uri(fresh_secret, user.username, settings.app_name)
    return {
        "step": "enroll_mfa",
        "challenge_token": challenge,
        "qr_data_url": render_qr_data_url(uri),
        "manual_secret": fresh_secret,
    }


@router.post("/login")
def login_step_one(payload: LoginPayload, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    ip = extract_client_ip(request)
    uname = payload.username.strip()

    allowed_ip, retry_ip = login_rate_limiter.is_allowed(
        f"ip:{ip}", settings.max_login_attempts * 2, settings.login_window_seconds
    )
    allowed_user, retry_user = login_rate_limiter.is_allowed(
        f"user:{uname.lower()}", settings.max_login_attempts, settings.login_window_seconds
    )
    if not allowed_ip or not allowed_user:
        record_security_event(db, "RATE_LIMIT_BLOCKED", uname, ip, "Too many authentication attempts")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many attempts. Retry in {max(retry_ip, retry_user)} seconds.",
        )

    user = db.execute(select(User).where(User.username == uname).limit(1)).scalars().first()
    now = datetime.now(timezone.utc)

    if user and user.locked_until:
        lock_ts = user.locked_until if user.locked_until.tzinfo else user.locked_until.replace(tzinfo=timezone.utc)
        if lock_ts > now:
            remaining = int((lock_ts - now).total_seconds())
            record_security_event(db, "LOCKED_ACCOUNT_ATTEMPT", uname, ip, f"Remaining lock {remaining}s")
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Account temporarily locked. Try again in {remaining} seconds.",
            )

    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        if user:
            user.failed_attempts += 1
            if user.failed_attempts >= settings.max_login_attempts:
                user.locked_until = now + timedelta(minutes=settings.account_lockout_minutes)
                user.failed_attempts = 0
                record_security_event(db, "ACCOUNT_LOCKED", uname, ip, "Max failed password attempts reached")
            db.commit()
        record_security_event(db, "LOGIN_PASSWORD_FAILED", uname, ip, "Invalid credentials")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    user.failed_attempts = 0
    user.locked_until = None
    db.commit()

    if not user.mfa_enabled or not user.totp_secret_encrypted:
        fresh_secret = generate_totp_secret()
        challenge = create_signed_challenge(
            {"uid": user.id, "mode": "enroll", "secret_enc": encrypt_secret(fresh_secret)},
            ttl_seconds=settings.mfa_challenge_ttl_seconds,
        )
        uri = build_provisioning_uri(fresh_secret, user.username, settings.app_name)
        return {
            "step": "enroll_mfa",
            "challenge_token": challenge,
            "qr_data_url": render_qr_data_url(uri),
            "manual_secret": fresh_secret,
        }

    challenge = create_signed_challenge(
        {"uid": user.id, "mode": "verify"},
        ttl_seconds=settings.mfa_challenge_ttl_seconds,
    )
    return {"step": "verify_mfa", "challenge_token": challenge}


@router.post("/verify-mfa")
def login_step_two(payload: VerifyMfaPayload, request: Request, response: Response, db: Session = Depends(get_db)):
    settings = get_settings()
    ip = extract_client_ip(request)
    allowed, retry = login_rate_limiter.is_allowed(f"mfa:{ip}", settings.max_login_attempts * 2, settings.login_window_seconds)
    if not allowed:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=f"Too many MFA attempts. Retry in {retry}s.")

    challenge_data = verify_signed_challenge(payload.challenge_token)
    if not challenge_data:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Expired or invalid MFA challenge")

    user = db.execute(select(User).where(User.id == challenge_data.get("uid", "")).limit(1)).scalars().first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account unavailable")

    mode = challenge_data.get("mode")
    if mode == "enroll":
        secret_enc = challenge_data.get("secret_enc", "")
        plain_secret = decrypt_secret(secret_enc)
    else:
        if not user.totp_secret_encrypted:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="MFA not configured")
        plain_secret = decrypt_secret(user.totp_secret_encrypted)
        secret_enc = user.totp_secret_encrypted

    if not verify_totp_code(plain_secret, payload.totp_code):
        record_security_event(db, "MFA_VERIFICATION_FAILED", user.username, ip, "Invalid TOTP code")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authenticator code")

    if mode == "enroll":
        user.totp_secret_encrypted = secret_enc
        user.mfa_enabled = True

    raw_session_token = generate_opaque_token(32)
    csrf_token = generate_opaque_token(24)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=settings.session_ttl_hours)

    new_session = UserSession(
        user_id=user.id,
        token_hash=sha256_hex(raw_session_token),
        csrf_token=csrf_token,
        ip_address=ip,
        user_agent=(request.headers.get("user-agent") or "")[:255],
        expires_at=expires_at,
    )
    db.add(new_session)
    db.commit()

    login_rate_limiter.reset(f"ip:{ip}")
    login_rate_limiter.reset(f"user:{user.username.lower()}")
    login_rate_limiter.reset(f"mfa:{ip}")
    record_security_event(db, "LOGIN_SUCCESS", user.username, ip, f"MFA mode={mode}")

    max_age = settings.session_ttl_hours * 3600
    forwarded_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    is_https = forwarded_proto == "https" or request.url.scheme == "https"
    effective_secure = settings.cookie_secure and is_https

    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_token,
        max_age=max_age,
        httponly=True,
        secure=effective_secure,
        samesite="strict",
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=effective_secure,
        samesite="strict",
        path="/",
    )
    return {"authenticated": True, "username": user.username, "csrf_token": csrf_token}


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    current_session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    current_session.revoked_at = datetime.now(timezone.utc)
    db.commit()
    record_security_event(db, "LOGOUT", current_session.user.username, extract_client_ip(request), "Session closed")
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    return {"logged_out": True}


@router.post("/revoke-all-sessions")
def revoke_all_sessions(
    request: Request,
    response: Response,
    current_session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    now = datetime.now(timezone.utc)
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == current_session.user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    record_security_event(db, "REVOKE_ALL_SESSIONS", current_session.user.username, extract_client_ip(request), "All sessions revoked")
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    return {"revoked_all": True}
