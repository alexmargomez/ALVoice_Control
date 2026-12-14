import time
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from app.bridge.client import BridgeUnavailableError, bridge_client
from app.models import User
from app.security.dependencies import get_current_user

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


class CreateConversationInput(BaseModel):
    prompt: str = Field(min_length=1, max_length=16000)
    title: str = ""
    project_folder: str = ""
    project_id: str = ""


@router.get("/status")
async def workstation_status(_: User = Depends(get_current_user)):
    t0 = time.perf_counter()
    try:
        info = await bridge_client.health()
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return {"online": True, "latency_ms": latency_ms, **info}
    except BridgeUnavailableError as exc:
        return {"online": False, "latency_ms": None, "detail": str(exc)}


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
        return await bridge_client.get_conversation(conversation_id)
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
        )
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/conversations/{conversation_id}/cancel")
async def cancel_conversation(conversation_id: str, _: User = Depends(get_current_user)):
    try:
        return await bridge_client.cancel_conversation(conversation_id)
    except BridgeUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
