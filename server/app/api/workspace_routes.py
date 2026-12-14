import time
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session
from app.audit.service import record_security_event
from app.bridge.client import BridgeUnavailableError, bridge_client
from app.config import get_settings
from app.database import get_db
from app.models import AuthorizedSshKey, User
from app.security.dependencies import extract_client_ip, get_current_user
from app.security.ssh_keys import (
    get_or_create_bridge_secret,
    parse_and_validate_openssh_pubkey,
    rotate_bridge_secret,
    sync_authorized_keys_file,
)
from app.voice.orchestrator import resolve_new_conversation_model, sanitize_conversation_payload

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


class CreateConversationInput(BaseModel):
    prompt: str = Field(min_length=1, max_length=16000)
    title: str = ""
    project_folder: str = ""
    project_id: str = ""
    model: str = Field(default="gemini-4-neon-medium", max_length=64)


class UpdateConversationAnnotationsInput(BaseModel):
    starred: bool | None = None
    pinned: bool | None = None


class RegisterSshKeyInput(BaseModel):
    public_key: str = Field(min_length=20, max_length=4096)
    label: str = Field(default="", max_length=100)


def _serialize_ssh_key(row: AuthorizedSshKey) -> dict:
    return {
        "id": row.id,
        "label": row.label,
        "key_type": row.key_type,
        "fingerprint": row.fingerprint,
        "key_preview": f"{row.key_type} {row.key_body[:18]}...{row.key_body[-12:]}",
        "created_by": row.created_by,
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }


@router.get("/ssh-config")
def get_ssh_configuration(
    request: Request,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    rows = db.execute(select(AuthorizedSshKey).order_by(desc(AuthorizedSshKey.created_at))).scalars().all()
    secret = get_or_create_bridge_secret(db)
    host_header = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "server.example.com").split(":")[0]
    return {
        "has_authorized_keys": len(rows) > 0,
        "keys": [_serialize_ssh_key(r) for r in rows],
        "bridge_shared_secret": secret,
        "ssh_host": host_header,
        "ssh_port": settings.tunnel_public_ssh_port,
        "ssh_user": settings.tunnel_ssh_user,
    }


@router.post("/ssh-keys")
def add_authorized_ssh_key(
    payload: RegisterSshKeyInput,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        key_type, key_b64, fingerprint, clean_label = parse_and_validate_openssh_pubkey(payload.public_key, payload.label)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    existing = db.execute(select(AuthorizedSshKey).where(AuthorizedSshKey.fingerprint == fingerprint).limit(1)).scalars().first()
    if existing:
        existing.label = clean_label
        db.commit()
        db.refresh(existing)
        target_file = sync_authorized_keys_file(db)
        return {"key": _serialize_ssh_key(existing), "updated": True, "authorized_keys_path": target_file}

    entry = AuthorizedSshKey(
        label=clean_label,
        key_type=key_type,
        key_body=key_b64,
        fingerprint=fingerprint,
        created_by=current_user.username,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    target_file = sync_authorized_keys_file(db)
    record_security_event(
        db,
        "SSH_KEY_AUTHORIZED",
        current_user.username,
        extract_client_ip(request),
        f"{clean_label} ({fingerprint})",
    )
    return {"key": _serialize_ssh_key(entry), "created": True, "authorized_keys_path": target_file}


@router.delete("/ssh-keys/{key_id}")
def delete_authorized_ssh_key(
    key_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.execute(select(AuthorizedSshKey).where(AuthorizedSshKey.id == key_id).limit(1)).scalars().first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Llave pública no encontrada.")
    fp = row.fingerprint
    lbl = row.label
    db.delete(row)
    db.commit()
    sync_authorized_keys_file(db)
    record_security_event(db, "SSH_KEY_REVOKED", current_user.username, extract_client_ip(request), f"{lbl} ({fp})")
    return {"deleted": True, "id": key_id}


@router.post("/rotate-bridge-secret")
def rotate_shared_bridge_secret(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fresh = rotate_bridge_secret(db)
    record_security_event(db, "BRIDGE_SECRET_ROTATED", current_user.username, extract_client_ip(request), "Rotated HMAC bridge secret")
    return {"bridge_shared_secret": fresh}


@router.get("/status")
async def workstation_status(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    has_keys = db.execute(select(AuthorizedSshKey.id).limit(1)).scalars().first() is not None
    t0 = time.perf_counter()
    try:
        info = await bridge_client.health()
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return {"online": True, "latency_ms": latency_ms, "has_authorized_keys": has_keys, **info}
    except BridgeUnavailableError as exc:
        return {"online": False, "latency_ms": None, "has_authorized_keys": has_keys, "detail": str(exc)}


@router.get("/projects")
async def get_projects(_: User = Depends(get_current_user)):
    try:
        projects = await bridge_client.list_projects()
        return {"projects": projects}
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("/conversations")
async def get_conversations(limit: int = 40, _: User = Depends(get_current_user)):
    try:
        conversations = await bridge_client.list_conversations(limit=limit)
        return {"conversations": conversations}
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, _: User = Depends(get_current_user)):
    try:
        detail = await bridge_client.get_conversation(conversation_id)
        return sanitize_conversation_payload(detail)
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/conversations")
async def create_conversation(payload: CreateConversationInput, _: User = Depends(get_current_user)):
    try:
        return await bridge_client.create_conversation(
            prompt=payload.prompt,
            title=payload.title,
            project_folder=payload.project_folder,
            project_id=payload.project_id,
            model=resolve_new_conversation_model(payload.model),
        )
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/conversations/{conversation_id}/cancel")
async def cancel_conversation(conversation_id: str, _: User = Depends(get_current_user)):
    try:
        return await bridge_client.cancel_conversation(conversation_id)
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/conversations/{conversation_id}/annotations")
async def update_conversation_annotations(
    conversation_id: str,
    payload: UpdateConversationAnnotationsInput,
    _: User = Depends(get_current_user),
):
    if payload.starred is None and payload.pinned is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Indica al menos una anotación.")
    try:
        return await bridge_client.update_conversation_annotations(
            conversation_id=conversation_id,
            starred=payload.starred,
            pinned=payload.pinned,
        )
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("/file-inspect")
async def inspect_workspace_file(
    path: str = Query(min_length=1, max_length=1024),
    start_line: int = Query(default=0, ge=0, le=500000),
    end_line: int = Query(default=0, ge=0, le=500000),
    _: User = Depends(get_current_user),
):
    try:
        return await bridge_client.inspect_file(path=path, start_line=start_line, end_line=end_line)
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
