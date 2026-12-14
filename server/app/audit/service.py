from datetime import datetime, timezone
from typing import Any
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session
from app.models import ExecutionLog, SecurityEvent


def record_security_event(
    db: Session,
    event_type: str,
    username_attempted: str = "",
    ip_address: str = "",
    detail: str = "",
) -> None:
    ev = SecurityEvent(
        event_type=event_type[:64],
        username_attempted=username_attempted[:64],
        ip_address=ip_address[:64],
        detail=detail[:512],
    )
    db.add(ev)
    db.commit()


def record_execution_log(
    db: Session,
    *,
    conversation_id: str,
    conversation_title: str,
    project_folder: str,
    prompt_text: str,
    final_result: str,
    files_affected: list[str] | None,
    status: str,
    initiated_by: str,
    started_at: datetime,
    finished_at: datetime | None = None,
) -> ExecutionLog:
    end_ts = finished_at or datetime.now(timezone.utc)
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)
    if end_ts.tzinfo is None:
        end_ts = end_ts.replace(tzinfo=timezone.utc)
    duration_ms = max(0, int((end_ts - started_at).total_seconds() * 1000))

    entry = ExecutionLog(
        conversation_id=conversation_id[:64],
        conversation_title=(conversation_title or "Conversation")[:255],
        project_folder=(project_folder or "")[:255],
        prompt_text=prompt_text,
        final_result=final_result,
        files_affected=list(files_affected or []),
        status=status[:32],
        initiated_by=(initiated_by or "")[:64],
        started_at=started_at,
        finished_at=end_ts,
        duration_ms=duration_ms,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def serialize_execution_log(row: ExecutionLog) -> dict[str, Any]:
    return {
        "id": row.id,
        "conversation_id": row.conversation_id,
        "conversation_title": row.conversation_title,
        "project_folder": row.project_folder,
        "prompt_text": row.prompt_text,
        "final_result": row.final_result,
        "files_affected": row.files_affected or [],
        "status": row.status,
        "initiated_by": row.initiated_by,
        "started_at": row.started_at.isoformat() if row.started_at else "",
        "finished_at": row.finished_at.isoformat() if row.finished_at else "",
        "duration_ms": row.duration_ms,
    }


def query_execution_logs(
    db: Session,
    *,
    project_folder: str = "",
    conversation_id: str = "",
    status: str = "",
    search: str = "",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    filters = []
    if project_folder.strip():
        filters.append(ExecutionLog.project_folder == project_folder.strip())
    if conversation_id.strip():
        filters.append(ExecutionLog.conversation_id == conversation_id.strip())
    if status.strip():
        filters.append(ExecutionLog.status == status.strip().upper())
    if search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                ExecutionLog.prompt_text.ilike(pattern),
                ExecutionLog.final_result.ilike(pattern),
                ExecutionLog.conversation_title.ilike(pattern),
                ExecutionLog.project_folder.ilike(pattern),
            )
        )

    count_stmt = select(func.count(ExecutionLog.id))
    items_stmt = select(ExecutionLog).order_by(desc(ExecutionLog.finished_at))
    if filters:
        count_stmt = count_stmt.where(*filters)
        items_stmt = items_stmt.where(*filters)

    safe_limit = max(1, min(limit, 200))
    safe_offset = max(0, offset)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(items_stmt.limit(safe_limit).offset(safe_offset)).scalars().all()
    projects = [
        p
        for p in db.execute(
            select(ExecutionLog.project_folder)
            .where(ExecutionLog.project_folder != "")
            .distinct()
            .order_by(ExecutionLog.project_folder)
        )
        .scalars()
        .all()
        if p
    ]
    return {
        "total": total,
        "limit": safe_limit,
        "offset": safe_offset,
        "projects": projects,
        "items": [serialize_execution_log(r) for r in rows],
    }


def query_security_events(db: Session, limit: int = 40) -> list[dict[str, Any]]:
    safe_limit = max(1, min(limit, 150))
    rows = db.execute(select(SecurityEvent).order_by(desc(SecurityEvent.created_at)).limit(safe_limit)).scalars().all()
    return [
        {
            "id": r.id,
            "event_type": r.event_type,
            "username_attempted": r.username_attempted,
            "ip_address": r.ip_address,
            "detail": r.detail,
            "created_at": r.created_at.isoformat() if r.created_at else "",
        }
        for r in rows
    ]
