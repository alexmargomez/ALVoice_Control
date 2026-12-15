import asyncio
import re
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from app.audit.service import record_execution_log, serialize_execution_log
from app.bridge.client import BridgeUnavailableError, WorkstationBridgeClient, bridge_client
from app.database import SessionLocal

VOICE_HINT_SUFFIX = (
    "\n\n[Modo conversación por voz activo: escribe tu respuesta completa normal en pantalla y añade al final "
    "<resumen_voz>resumen hablado natural en 1 frase corta, máximo 20 palabras, sin rutas, código ni tecnicismos</resumen_voz>]"
)
ALLOWED_NEW_CONVERSATION_MODELS = {
    "gemini-4-neon-medium",
    "gemini-4-carbon-medium",
}
DEFAULT_NEW_CONVERSATION_MODEL = "gemini-4-neon-medium"


def resolve_new_conversation_model(raw_model: str) -> str:
    candidate = (raw_model or "").strip()
    return candidate if candidate in ALLOWED_NEW_CONVERSATION_MODELS else DEFAULT_NEW_CONVERSATION_MODEL
_RESUMEN_VOZ_RE = re.compile(r"<resumen_voz>([\s\S]*?)</resumen_voz>", re.IGNORECASE)
_VOICE_HINT_RE = re.compile(r"\s*\[Modo conversación por voz activo:[\s\S]*?\]\s*", re.IGNORECASE)


def _normalize_spoken_phrase(raw: str, max_chars: int = 210) -> str:
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)
    cleaned = re.sub(r"\(?#?L\d+(?:-L?\d+)?\)?", "", cleaned)
    cleaned = re.sub(r"(?:/[\w.\-]+){2,}", "", cleaned)
    cleaned = re.sub(r"[#*`_>~|]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return "Listo, operación completada."
    if len(cleaned) <= max_chars:
        return cleaned
    truncated = cleaned[:max_chars].rsplit(" ", 1)[0].rstrip(".,;:")
    return f"{truncated}."


def strip_voice_metadata(text: str) -> str:
    if not text:
        return ""
    cleaned = _RESUMEN_VOZ_RE.sub("", text)
    cleaned = _VOICE_HINT_RE.sub("", cleaned)
    return cleaned.strip()


def build_spoken_summary(markdown_text: str, max_chars: int = 185) -> str:
    if not markdown_text:
        return "Listo, operación completada."
    tag_match = _RESUMEN_VOZ_RE.search(markdown_text)
    if tag_match and tag_match.group(1).strip():
        return _normalize_spoken_phrase(tag_match.group(1), max_chars=220)

    cleaned = strip_voice_metadata(markdown_text)
    cleaned = re.sub(r"```[\s\S]*?```", " ", cleaned)
    cleaned = re.sub(r"(?m)^#{1,6}\s+.*$", " ", cleaned)
    cleaned = re.sub(r"(?m)^\s*[-*]\s*`?(?:pytest|node --check|git\s+|npm\s+|\.venv/).*$", " ", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"\(?#?L\d+(?:-L?\d+)?\)?", "", cleaned)
    cleaned = re.sub(r"(?:/[\w.\-]+){2,}", "", cleaned)
    cleaned = re.sub(r"[#*`_>~|]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return "Listo, respuesta disponible en pantalla."

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]
    picked: list[str] = []
    total_len = 0
    for sentence in sentences[:2]:
        candidate_len = total_len + (1 if picked else 0) + len(sentence)
        if picked and candidate_len > max_chars:
            break
        picked.append(sentence)
        total_len = candidate_len
        if total_len >= 120:
            break

    concise = " ".join(picked) if picked else cleaned
    return _normalize_spoken_phrase(concise, max_chars=max_chars)


def split_written_and_spoken_response(raw_text: str) -> tuple[str, str]:
    spoken = build_spoken_summary(raw_text)
    written = strip_voice_metadata(raw_text) or "Acción completada en la estación de trabajo."
    return written, spoken


def sanitize_conversation_payload(detail: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(detail, dict):
        return detail
    copy_data = dict(detail)
    raw_final = copy_data.get("final_result")
    if isinstance(raw_final, str):
        copy_data["spoken_summary"] = build_spoken_summary(raw_final) if raw_final.strip() else ""
        copy_data["final_result"] = strip_voice_metadata(raw_final)
    raw_msgs = copy_data.get("messages")
    if isinstance(raw_msgs, list):
        clean_msgs = []
        for msg in raw_msgs:
            if isinstance(msg, dict):
                cleaned_text = strip_voice_metadata(str(msg.get("text") or ""))
                if cleaned_text:
                    clean_msgs.append({**msg, "text": cleaned_text})
        copy_data["messages"] = clean_msgs
    return copy_data


class VoiceExecutionOrchestrator:
    def __init__(self, client: WorkstationBridgeClient | None = None, poll_interval: float = 0.35) -> None:
        self.client = client or bridge_client
        self.poll_interval = poll_interval

    async def execute_turn(
        self,
        *,
        prompt: str,
        username: str,
        conversation_id: str = "",
        project_folder: str = "",
        model: str = "",
        voice_reply: bool = False,
        emit: Callable[[dict[str, Any]], Awaitable[None]],
        cancel_event: asyncio.Event | None = None,
    ) -> dict[str, Any]:
        started_at = datetime.now(timezone.utc)
        baseline_steps = 0
        baseline_result = ""
        resolved_conv_id = conversation_id.strip()
        resolved_project = project_folder.strip()
        resolved_model = resolve_new_conversation_model(model)
        conv_title = ""
        outbound_prompt = f"{prompt}{VOICE_HINT_SUFFIX}" if voice_reply else prompt

        try:
            if resolved_conv_id:
                snapshot = await self.client.get_conversation(resolved_conv_id)
                baseline_steps = int(snapshot.get("step_count", 0))
                baseline_result = snapshot.get("final_result", "")
                conv_title = snapshot.get("title", "")
                resolved_project = resolved_project or snapshot.get("project_name", "")
                await self.client.send_message(resolved_conv_id, outbound_prompt)
            else:
                created = await self.client.create_conversation(
                    prompt=outbound_prompt,
                    project_folder=resolved_project,
                    model=resolved_model,
                )
                resolved_conv_id = created["conversation_id"]
                resolved_project = created.get("project_folder") or resolved_project

            await emit(
                {
                    "type": "execution_started",
                    "conversation_id": resolved_conv_id,
                    "project_folder": resolved_project,
                    "model": resolved_model,
                    "prompt": prompt,
                }
            )

            last_tool_reported = ""
            saw_running = False
            idle_polls_after_submit = 0

            while True:
                if cancel_event and cancel_event.is_set():
                    await self.client.cancel_conversation(resolved_conv_id)
                    with SessionLocal() as db:
                        log_row = record_execution_log(
                            db,
                            conversation_id=resolved_conv_id,
                            conversation_title=conv_title or "Cancelled Task",
                            project_folder=resolved_project,
                            prompt_text=prompt,
                            final_result="Ejecución cancelada por el usuario.",
                            files_affected=[],
                            status="CANCELLED",
                            initiated_by=username,
                            started_at=started_at,
                        )
                        payload = serialize_execution_log(log_row)
                    await emit({"type": "execution_cancelled", "conversation_id": resolved_conv_id, "log": payload})
                    return payload

                await asyncio.sleep(self.poll_interval)
                detail = await self.client.get_conversation(resolved_conv_id)
                run_state = detail.get("run_state", "RUN_STATE_IDLE")
                conv_title = detail.get("title") or conv_title
                resolved_project = detail.get("project_name") or resolved_project
                last_tool = detail.get("last_tool", "")
                step_count = int(detail.get("step_count", 0))
                current_result = detail.get("final_result", "")

                if run_state == "RUN_STATE_RUNNING":
                    saw_running = True
                    if last_tool and last_tool != last_tool_reported:
                        last_tool_reported = last_tool
                        await emit(
                            {
                                "type": "execution_progress",
                                "conversation_id": resolved_conv_id,
                                "run_state": run_state,
                                "last_tool": last_tool,
                                "step_count": step_count,
                            }
                        )
                    continue

                if run_state == "RUN_STATE_IDLE":
                    idle_polls_after_submit += 1
                    progressed = saw_running or step_count > baseline_steps or (current_result and current_result != baseline_result)
                    if not progressed and idle_polls_after_submit < 4:
                        continue

                    raw_final = current_result or "Acción completada en la estación de trabajo."
                    final_text, spoken_text = split_written_and_spoken_response(raw_final)
                    files_affected = detail.get("files_affected", [])
                    with SessionLocal() as db:
                        log_row = record_execution_log(
                            db,
                            conversation_id=resolved_conv_id,
                            conversation_title=conv_title,
                            project_folder=resolved_project,
                            prompt_text=prompt,
                            final_result=final_text,
                            files_affected=files_affected,
                            status="COMPLETED",
                            initiated_by=username,
                            started_at=started_at,
                        )
                        payload = serialize_execution_log(log_row)

                    await emit(
                        {
                            "type": "execution_completed",
                            "conversation_id": resolved_conv_id,
                            "conversation_title": conv_title,
                            "project_folder": resolved_project,
                            "final_result": final_text,
                            "spoken_summary": spoken_text,
                            "files_affected": files_affected,
                            "log": payload,
                        }
                    )
                    return payload

        except BridgeUnavailableError as exc:
            err_msg = str(exc)
            with SessionLocal() as db:
                log_row = record_execution_log(
                    db,
                    conversation_id=resolved_conv_id or "unassigned",
                    conversation_title=conv_title or "Connection Error",
                    project_folder=resolved_project,
                    prompt_text=prompt,
                    final_result=err_msg,
                    files_affected=[],
                    status="ERROR",
                    initiated_by=username,
                    started_at=started_at,
                )
                payload = serialize_execution_log(log_row)
            await emit(
                {
                    "type": "execution_error",
                    "conversation_id": resolved_conv_id,
                    "error": err_msg,
                    "log": payload,
                }
            )
            return payload


voice_orchestrator = VoiceExecutionOrchestrator()
