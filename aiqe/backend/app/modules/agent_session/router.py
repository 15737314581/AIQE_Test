"""智能体会话接口：/api/v1/agent-sessions。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.agent_session import service
from app.modules.agent_session.schemas import SessionCreate, SessionStop
from app.modules.chat import service as chat_service
from app.modules.user.models import User

router = APIRouter(prefix="/agent-sessions", tags=["智能体会话"])


@router.post("", summary="创建会话")
def create_session(
    payload: SessionCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.create_session(db, payload), "会话已创建")


@router.get("", summary="查询会话列表")
def list_sessions(
    project_id: int | None = Query(None, gt=0, description="项目 ID"),
    agent_id: int | None = Query(None, gt=0, description="智能体 ID"),
    limit: int = Query(100, ge=1, le=500, description="最多返回条数"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_sessions(db, project_id, agent_id, limit)
    return ok({"total": len(items), "items": items})


@router.get("/{session_id}", summary="会话详情")
def get_session(
    session_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.session_detail(db, session_id))


@router.get("/{session_id}/messages", summary="会话历史消息")
def get_session_messages(
    session_id: int,
    limit: int = Query(200, ge=1, le=500, description="最多返回条数"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    record = service.get_session(db, session_id)
    items = chat_service.session_history(record.acp_session_id, limit)
    return ok({"total": len(items), "items": items})


@router.post("/{session_id}/stop", summary="停止会话")
def stop_session(
    session_id: int,
    payload: SessionStop | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    reason = payload.reason if payload else ""
    return ok(service.stop_session(db, session_id, reason), "会话已停止")
