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
    active_entries: list[dict[str, Any]] = []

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
                target_conv = (msg.get("conversation_id") or "").strip()
                matched = [
                    entry
                    for entry in active_entries
                    if not entry["task"].done() and (not target_conv or entry["conversation_id"] == target_conv)
                ]
                if matched:
                    if target_conv:
                        for entry in matched:
                            entry["cancel_event"].set()
                    else:
                        matched[-1]["cancel_event"].set()
                else:
                    await safe_send({"type": "idle"})
                continue

            if action == "utterance":
                prompt = (msg.get("prompt") or "").strip()
                if not prompt:
                    continue

                conv_id = (msg.get("conversation_id") or "").strip()
                proj_folder = (msg.get("project_folder") or "").strip()
                selected_model = (msg.get("model") or "").strip()
                voice_reply = bool(msg.get("voice_reply"))

                # If re-sending in the same conversation, detach only its previous local poll watcher without cancelling the PC task
                if conv_id:
                    for old_entry in list(active_entries):
                        if old_entry["conversation_id"] == conv_id and not old_entry["task"].done():
                            old_entry["task"].cancel()

                cancel_event = asyncio.Event()
                entry: dict[str, Any] = {
                    "conversation_id": conv_id,
                    "cancel_event": cancel_event,
                    "task": None,
                }

                async def tracked_emit(message: dict[str, Any], target_entry: dict[str, Any] = entry) -> None:
                    resolved = (message.get("conversation_id") or "").strip()
                    if resolved:
                        target_entry["conversation_id"] = resolved
                    await safe_send(message)

                task = asyncio.create_task(
                    voice_orchestrator.execute_turn(
                        prompt=prompt,
                        username=username,
                        conversation_id=conv_id,
                        project_folder=proj_folder,
                        model=selected_model,
                        voice_reply=voice_reply,
                        emit=tracked_emit,
                        cancel_event=cancel_event,
                    )
                )
                entry["task"] = task
                active_entries.append(entry)
                task.add_done_callback(lambda t, item=entry: active_entries.remove(item) if item in active_entries else None)
    except WebSocketDisconnect:
        for entry in list(active_entries):
            if entry["task"] and not entry["task"].done():
                entry["task"].cancel()
