from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.api.audit_routes import router as audit_router
from app.api.auth_routes import router as auth_router
from app.api.voice_routes import router as voice_router
from app.api.workspace_routes import router as workspace_router
from app.api.ws_routes import router as ws_router
from app.config import get_settings
from app.database import SessionLocal, get_db, init_db
from app.models import AuthorizedSshKey, User
from app.security.dependencies import SecurityHeadersMiddleware, _resolve_active_session
from app.security.ssh_keys import get_or_create_bridge_secret, sync_authorized_keys_file

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        get_or_create_bridge_secret(db)
        try:
            sync_authorized_keys_file(db)
        except OSError:
            pass
    yield


app = FastAPI(title="ALVoice Control", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.add_middleware(SecurityHeadersMiddleware)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.include_router(auth_router)
app.include_router(workspace_router)
app.include_router(audit_router)
app.include_router(voice_router)
app.include_router(ws_router)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/sw.js")
def service_worker():
    return FileResponse(
        path=str(BASE_DIR / "static" / "sw.js"),
        media_type="application/javascript",
        headers={
            "Service-Worker-Allowed": "/",
            "Cache-Control": "no-cache",
        },
    )


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if _resolve_active_session(db, raw_token):
        return RedirectResponse(url="/", status_code=302)
    needs_bootstrap = db.execute(select(func.count(User.id))).scalar_one() == 0
    return templates.TemplateResponse(
        request,
        "login.html",
        {"app_name": settings.app_name, "needs_bootstrap": needs_bootstrap},
    )


@app.get("/", response_class=HTMLResponse)
def console_page(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    session = _resolve_active_session(db, raw_token)
    if not session:
        return RedirectResponse(url="/login", status_code=302)
    has_ssh_key = db.execute(select(AuthorizedSshKey.id).limit(1)).scalars().first() is not None
    return templates.TemplateResponse(
        request,
        "console.html",
        {
            "app_name": settings.app_name,
            "username": session.user.username,
            "csrf_token": session.csrf_token,
            "has_ssh_key": has_ssh_key,
            "cloud_voice_enabled": bool(settings.voice_provider_api_key.strip()),
        },
    )
