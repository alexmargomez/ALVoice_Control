import asyncio
from typing import Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.database import SessionLocal
from app.security.dependencies import authenticate_websocket
from app.voice.orchestrator import voice_orchestrator

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket):
    with SessionLocal() as db:
        session = authenticate_websocket(websocket, db)
        username = session.user.username if session and session.user else ""

    if not session:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    active_task: asyncio.Task | None = None
    cancel_event = asyncio.Event()

    async def safe_send(message: dict[str, Any]) -> None:
        try:
            await websocket.send_json(message)
        except Exception:
            pass

    await safe_send({"type": "session_ready", "username": username})

    try:
        while True:
            msg = await websocket.receive_json()
            action = (msg.get("action") or "").strip()

            if action == "ping":
                await safe_send({"type": "pong"})
                continue

            if action == "cancel":
                if active_task and not active_task.done():
                    cancel_event.set()
                else:
                    await safe_send({"type": "idle"})
                continue

            if action == "utterance":
                prompt = (msg.get("prompt") or "").strip()
                if not prompt:
                    continue
                if active_task and not active_task.done():
                    cancel_event.set()
                    try:
                        await asyncio.wait_for(active_task, timeout=4.0)
                    except asyncio.TimeoutError:
                        active_task.cancel()

                cancel_event = asyncio.Event()
                conv_id = (msg.get("conversation_id") or "").strip()
                proj_folder = (msg.get("project_folder") or "").strip()
                selected_model = (msg.get("model") or "").strip()
                voice_reply = bool(msg.get("voice_reply"))

                active_task = asyncio.create_task(
                    voice_orchestrator.execute_turn(
                        prompt=prompt,
                        username=username,
                        conversation_id=conv_id,
                        project_folder=proj_folder,
                        model=selected_model,
                        voice_reply=voice_reply,
                        emit=safe_send,
                        cancel_event=cancel_event,
                    )
                )
    except WebSocketDisconnect:
        if active_task and not active_task.done():
            active_task.cancel()
