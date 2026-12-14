from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.audit.service import query_execution_logs, query_security_events
from app.database import get_db
from app.models import User
from app.security.dependencies import get_current_user

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("/logs")
def list_execution_logs(
    project_folder: str = "",
    conversation_id: str = "",
    status: str = "",
    search: str = "",
    limit: int = 50,
    offset: int = 0,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return query_execution_logs(
        db,
        project_folder=project_folder,
        conversation_id=conversation_id,
        status=status,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/security-events")
def list_security_events(
    limit: int = 40,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"items": query_security_events(db, limit=limit)}
