from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.api.audit_routes import router as audit_router
from app.api.auth_routes import router as auth_router
from app.api.workspace_routes import router as workspace_router
from app.api.ws_routes import router as ws_router
from app.config import get_settings
from app.database import get_db, init_db
from app.security.dependencies import SecurityHeadersMiddleware, _resolve_active_session

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="ALVoice Control", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.add_middleware(SecurityHeadersMiddleware)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.include_router(auth_router)
app.include_router(workspace_router)
app.include_router(audit_router)
app.include_router(ws_router)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if _resolve_active_session(db, raw_token):
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse(request, "login.html", {"app_name": settings.app_name})


@app.get("/", response_class=HTMLResponse)
def console_page(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    session = _resolve_active_session(db, raw_token)
    if not session:
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse(
        request,
        "console.html",
        {
            "app_name": settings.app_name,
            "username": session.user.username,
            "csrf_token": session.csrf_token,
            "cloud_voice_enabled": bool(settings.voice_provider_api_key.strip()),
        },
    )
