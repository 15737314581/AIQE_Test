"""智能体会话业务逻辑：会话创建时固定智能体与工作空间目录。

- 会话状态存 ``agent_sessions`` 表，``acp_session_id`` 即对话接口使用的 session_id
- ``cwd``：选了智能体时为该项目工作空间下的 ``.aiqe/agents/agent_时间戳``，
  未选智能体时为项目工作空间根目录；对话产出数据均落在该目录
"""

import logging
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.agent.models import AgentConfig
from app.modules.agent.service import get_agent
from app.modules.agent_session.models import AgentSession
from app.modules.agent_session.schemas import SessionCreate
from app.modules.chat.service import session_first_message
from app.modules.project.models import Project
from app.modules.project.service import get_project

logger = logging.getLogger(__name__)

STATUS_RUNNING = "running"
STATUS_STOPPED = "stopped"


def _format_time(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else ""


def _agent_name(db: Session, agent_id: int | None) -> str:
    if not agent_id:
        return ""
    row = db.scalar(select(AgentConfig).where(AgentConfig.id == agent_id))
    return row.name if row else ""


def to_dict(session: AgentSession, agent_name: str = "") -> dict:
    """出参：历史列表与详情所需字段。"""
    return {
        "id": session.id,
        "agent_id": session.agent_id,
        "agent_name": agent_name,
        "project_id": session.project_id,
        "session_type": session.session_type,
        "title": session.title,
        "acp_session_id": session.acp_session_id,
        "cwd": session.cwd or "",
        "status": session.status,
        "stop_reason": session.stop_reason or "",
        "cancelled_at": _format_time(session.cancelled_at),
        "created_at": _format_time(session.created_at),
        "updated_at": _format_time(session.updated_at),
    }


def _resolve_cwd(db: Session, payload: SessionCreate, agent: AgentConfig | None) -> tuple[int | None, str]:
    """解析会话所属项目与工作空间目录。

    选了智能体时以智能体所属项目为准，cwd 取其工作空间目录（目录缺失则补建）；
    未选智能体时用入参项目的工作空间根目录。
    """
    project_id = agent.project_id if agent else payload.project_id
    if not project_id:
        return None, ""

    project = db.scalar(select(Project).where(Project.id == project_id))
    if not project or not project.workspace_path:
        if agent:
            raise AppError(404, "智能体所属项目工作空间不存在，请先初始化项目目录")
        return project_id, ""

    root = Path(project.workspace_path)
    if not root.is_dir():
        if agent:
            raise AppError(404, "项目工作空间不存在，请先在工作空间页初始化项目目录")
        return project_id, ""

    if not agent:
        return project_id, str(root)
    if not agent.workspace_path:
        raise AppError(404, "智能体工作空间目录未配置")
    target = (root / agent.workspace_path).resolve()
    if (root / ".aiqe" / "agents").resolve() not in target.parents:
        raise AppError(400, "智能体工作空间目录不合法")
    target.mkdir(parents=True, exist_ok=True)
    return project_id, str(target)


def create_session(db: Session, payload: SessionCreate) -> dict:
    """创建会话：确定 agent_id / acp_session_id / cwd 并落库。"""
    agent = get_agent(db, payload.agent_id) if payload.agent_id else None
    project_id, cwd = _resolve_cwd(db, payload, agent)
    if agent and not agent.enabled:
        raise AppError(400, f"智能体「{agent.name}」已停用，无法创建会话")

    session = AgentSession(
        agent_id=agent.id if agent else None,
        project_id=project_id,
        session_type=payload.session_type,
        title=payload.title,
        acp_session_id=uuid.uuid4().hex,
        cwd=cwd,
        status=STATUS_RUNNING,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    logger.info(
        "创建会话：id=%s，acp_session_id=%s，agent=%s，cwd=%s",
        session.id,
        session.acp_session_id,
        agent.name if agent else "默认对话",
        cwd or "未绑定",
    )
    return to_dict(session, agent.name if agent else "")


def list_sessions(
    db: Session,
    project_id: int | None = None,
    agent_id: int | None = None,
    limit: int = 100,
) -> list[dict]:
    """按项目 / 智能体过滤会话，创建时间倒序。"""
    stmt = select(AgentSession)
    if project_id:
        stmt = stmt.where(AgentSession.project_id == project_id)
    if agent_id:
        stmt = stmt.where(AgentSession.agent_id == agent_id)
    stmt = stmt.order_by(AgentSession.created_at.desc(), AgentSession.id.desc()).limit(limit)
    rows = db.scalars(stmt).all()
    items = []
    for row in rows:
        item = to_dict(row, _agent_name(db, row.agent_id))
        # 首条用户提问用于列表预览，空会话为空串
        item["first_message"] = session_first_message(row.acp_session_id)
        items.append(item)
    return items


def get_session(db: Session, session_id: int) -> AgentSession:
    """按主键取会话，不存在时抛 404。"""
    row = db.scalar(select(AgentSession).where(AgentSession.id == session_id))
    if not row:
        raise AppError(404, "会话不存在")
    return row


def get_by_acp_id(db: Session, acp_session_id: str | None) -> AgentSession | None:
    """按 AgentScope 会话标识取会话记录，用于对话时复用 cwd 与智能体。"""
    if not acp_session_id:
        return None
    return db.scalar(
        select(AgentSession).where(AgentSession.acp_session_id == acp_session_id)
    )


def session_detail(db: Session, session_id: int) -> dict:
    row = get_session(db, session_id)
    return to_dict(row, _agent_name(db, row.agent_id))


def stop_session(db: Session, session_id: int, reason: str = "") -> dict:
    """停止会话：状态置 stopped，记录停止原因与取消时间。"""
    row = get_session(db, session_id)
    row.status = STATUS_STOPPED
    row.stop_reason = reason or "用户手动停止"
    row.cancelled_at = datetime.now()
    db.commit()
    db.refresh(row)
    logger.info("停止会话：id=%s，acp_session_id=%s，原因=%s", row.id, row.acp_session_id, row.stop_reason)
    return to_dict(row, _agent_name(db, row.agent_id))
