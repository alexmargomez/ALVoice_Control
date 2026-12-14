import hmac
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Request, Response, WebSocket, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from starlette.middleware.base import BaseHTTPMiddleware
from app.config import get_settings
from app.database import get_db
from app.models import User, UserSession
from app.security.crypto import sha256_hex


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "microphone=(self), geolocation=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "media-src 'self' blob: data:; "
            "script-src 'self'; "
            "connect-src 'self' ws: wss:; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        if get_settings().cookie_secure:
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        return response


def extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "0.0.0.0"


def _resolve_active_session(db: Session, raw_token: str | None) -> UserSession | None:
    if not raw_token:
        return None
    token_digest = sha256_hex(raw_token)
    stmt = (
        select(UserSession)
        .options(joinedload(UserSession.user))
        .where(UserSession.token_hash == token_digest, UserSession.revoked_at.is_(None))
        .limit(1)
    )
    user_session = db.execute(stmt).scalars().first()
    if not user_session:
        return None
    now = datetime.now(timezone.utc)
    exp = user_session.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= now or not user_session.user or not user_session.user.is_active:
        return None
    user_session.last_seen_at = now
    db.commit()
    return user_session


def apply_session_cookies(
    response: Response,
    request: Request,
    raw_session_token: str,
    csrf_token: str,
    max_age_seconds: int,
) -> None:
    settings = get_settings()
    forwarded_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    is_https = forwarded_proto == "https" or request.url.scheme == "https"
    effective_secure = settings.cookie_secure and is_https
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=max_age_seconds)

    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_token,
        max_age=max_age_seconds,
        expires=expires_at,
        httponly=True,
        secure=effective_secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age_seconds,
        expires=expires_at,
        httponly=False,
        secure=effective_secure,
        samesite="lax",
        path="/",
    )


def get_current_session(request: Request, db: Session = Depends(get_db)) -> UserSession:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    user_session = _resolve_active_session(db, raw_token)
    if not user_session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        header_csrf = request.headers.get("x-csrf-token", "")
        if not header_csrf or not hmac.compare_digest(header_csrf, user_session.csrf_token):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid CSRF token")
    return user_session


def get_current_user(session: UserSession = Depends(get_current_session)) -> User:
    return session.user


def authenticate_websocket(websocket: WebSocket, db: Session) -> UserSession | None:
    settings = get_settings()
    allowed = settings.parsed_allowed_origins
    origin = (websocket.headers.get("origin") or "").rstrip("/")
    if allowed and origin and origin not in allowed:
        return None
    raw_token = websocket.cookies.get(settings.session_cookie_name)
    return _resolve_active_session(db, raw_token)
