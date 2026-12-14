import asyncio
import re
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from app.audit.service import record_execution_log, serialize_execution_log
from app.bridge.client import BridgeUnavailableError, WorkstationBridgeClient, bridge_client
from app.database import SessionLocal


def build_spoken_summary(markdown_text: str, max_chars: int = 460) -> str:
    if not markdown_text:
        return "Ejecución completada sin texto adicional."
    cleaned = re.sub(r"```[\s\S]*?```", " Se incluye un bloque de código en pantalla. ", markdown_text)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"[#*`_>~|]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) <= max_chars:
        return cleaned
    truncated = cleaned[:max_chars].rsplit(" ", 1)[0]
    return f"{truncated}. El detalle completo quedó registrado en pantalla y en los logs."


class VoiceExecutionOrchestrator:
    def __init__(self, client: WorkstationBridgeClient | None = None, poll_interval: float = 1.2) -> None:
        self.client = client or bridge_client
        self.poll_interval = poll_interval

    async def execute_turn(
        self,
        *,
        prompt: str,
        username: str,
        conversation_id: str = "",
        project_folder: str = "",
        emit: Callable[[dict[str, Any]], Awaitable[None]],
        cancel_event: asyncio.Event | None = None,
    ) -> dict[str, Any]:
        started_at = datetime.now(timezone.utc)
        baseline_steps = 0
        baseline_result = ""
        resolved_conv_id = conversation_id.strip()
        resolved_project = project_folder.strip()
        conv_title = ""

        try:
            if resolved_conv_id:
                snapshot = await self.client.get_conversation(resolved_conv_id)
                baseline_steps = int(snapshot.get("step_count", 0))
                baseline_result = snapshot.get("final_result", "")
                conv_title = snapshot.get("title", "")
                resolved_project = resolved_project or snapshot.get("project_name", "")
                await self.client.send_message(resolved_conv_id, prompt)
            else:
                created = await self.client.create_conversation(prompt=prompt, project_folder=resolved_project)
                resolved_conv_id = created["conversation_id"]
                resolved_project = created.get("project_folder") or resolved_project

            await emit(
                {
                    "type": "execution_started",
                    "conversation_id": resolved_conv_id,
                    "project_folder": resolved_project,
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

                    final_text = current_result or "Acción completada en la estación de trabajo."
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
                            "spoken_summary": build_spoken_summary(final_text),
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
            await emit({"type": "execution_error", "error": err_msg, "log": payload})
            return payload


voice_orchestrator = VoiceExecutionOrchestrator()
