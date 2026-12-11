"""Agent 对话接口。

路径前缀：``/api/chat``（与 ``/api/v1/chat`` 等价，后者供前端统一前缀调用）

会话状态按 session_id 落盘，project_id 用于挂载项目工作区工具，因此接口需要登录。
传入 agent_id 时，用智能体中心配置的模型、提示词、Skill 与 MCP 组装 Agent。
"""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.exceptions import AppError
from app.core.response import ok
from app.modules.agent import service as agent_service
from app.modules.agent_session import service as session_service
from app.modules.chat import service
from app.modules.chat.schemas import ChatIn
from app.modules.mcp import service as mcp_service
from app.modules.model import service as model_service
from app.modules.project.service import get_project
from app.modules.skill.service import SKILLS_SUBDIR

router = APIRouter(tags=["智能对话"])
logger = logging.getLogger(__name__)


def _session_record(db: Session, session_id: str | None):
    """按 session_id 取对话页创建的会话记录，未匹配时返回 None。"""
    return session_service.get_by_acp_id(db, session_id)


def _ensure_session_active(db: Session, payload: ChatIn) -> None:
    """会话已停止时拒绝继续对话，避免在已结束的上下文里写入数据。"""
    record = _session_record(db, payload.session_id)
    if record and record.status == session_service.STATUS_STOPPED:
        raise AppError(409, "会话已停止，请新建会话后继续")


def _workspace_path(
    db: Session,
    payload: ChatIn,
    profile: service.AgentProfile | None = None,
) -> str | None:
    """解析本次对话的工作区：会话 cwd > 请求显式传入 > 项目 ID > 智能体所属项目。"""
    record = _session_record(db, payload.session_id)
    if record and record.cwd:
        logger.info(
            "当前会话：id=%s，acp_session_id=%s，cwd=%s",
            record.id,
            record.acp_session_id,
            record.cwd,
        )
        return record.cwd
    if payload.workspace:
        return payload.workspace
    project_id = payload.project_id or (profile.project_id if profile else None)
    if not project_id:
        return None
    return get_project(db, project_id).workspace_path


def _model_config(db: Session, model_id: int | None) -> service.ModelConfig | None:
    """按模型 ID 取模型中心配置；未指定时取默认模型，均为空时返回 None。"""
    if model_id:
        row = model_service.get_model(db, model_id)
    else:
        row = model_service.get_default_model(db)
    if row is None:
        return None
    return service.ModelConfig(
        id=row.id,
        name=row.name,
        provider=row.provider,
        model_code=row.model_code,
        base_url=row.base_url,
        api_key=row.api_key,
    )


def _agent_profile(db: Session, agent_id: int) -> tuple[service.AgentProfile, int | None]:
    """读取智能体配置并解析 Skill 目录与 MCP 配置，返回（配置，绑定的模型 ID）。"""
    agent = agent_service.get_agent(db, agent_id)
    project = get_project(db, agent.project_id)
    workspace = Path(project.workspace_path or "")
    skills_root = workspace / SKILLS_SUBDIR

    skill_dirs: list[str] = []
    for name in agent.skills if isinstance(agent.skills, list) else []:
        skill_dir = skills_root / str(name)
        if skill_dir.is_dir() and (skill_dir / "SKILL.md").is_file():
            skill_dirs.append(str(skill_dir))
        else:
            logger.warning("智能体「%s」绑定的 Skill「%s」不存在，已跳过", agent.name, name)

    mcp_configs: list[tuple[str, dict]] = []
    for name in agent.mcp if isinstance(agent.mcp, list) else []:
        try:
            mcp_configs.append((str(name), mcp_service.get_mcp(db, agent.project_id, str(name))))
        except AppError:
            logger.warning("智能体「%s」绑定的 MCP「%s」不存在，已跳过", agent.name, name)

    model_id = int(agent.model) if str(agent.model or "").isdigit() else None
    # 智能体自己的工作目录（创建时生成并持久化），长期记忆 Memory/ 放在这里，
    # 保证同一智能体跨会话稳定复用、不同智能体之间互相隔离
    agent_workspace = agent_service.agent_workspace_dir(db, agent)
    if agent_workspace is None:
        logger.warning("智能体「%s」工作目录不可用，本次不挂载长期记忆", agent.name)
    profile = service.AgentProfile(
        id=agent.id,
        name=agent.name,
        project_id=agent.project_id,
        system_prompt=agent.system_prompt or "",
        skill_dirs=tuple(skill_dirs),
        mcp_configs=tuple(mcp_configs),
        agent_workspace=str(agent_workspace) if agent_workspace else None,
    )
    return profile, model_id


def _agent_context(
    db: Session, payload: ChatIn
) -> tuple[service.AgentProfile | None, service.ModelConfig | None]:
    """解析本次对话的智能体与模型：会话绑定 > 请求 agent_id；智能体模型优先。"""
    agent_id = payload.agent_id
    if not agent_id:
        record = _session_record(db, payload.session_id)
        if record and record.agent_id:
            agent_id = record.agent_id
            logger.info(
                "会话 %s 绑定智能体 id=%s，按会话记录加载该智能体",
                payload.session_id,
                agent_id,
            )
    if not agent_id:
        return None, _model_config(db, payload.model_id)
    profile, agent_model_id = _agent_profile(db, agent_id)
    if agent_model_id:
        return profile, _model_config(db, agent_model_id)
    return profile, _model_config(db, payload.model_id)


@router.post("/chat", summary="与 Agent 对话（一问一答）")
async def chat(
    payload: ChatIn,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
) -> dict:
    """接收用户一句话，调用 AgentScope Agent 跑一轮并返回回复文本。"""
    _ensure_session_active(db, payload)
    profile, model_config = _agent_context(db, payload)
    return ok(
        {
            "reply": await service.chat_once(
                payload.message,
                session_id=payload.session_id,
                workspace_path=_workspace_path(db, payload, profile),
                model_config=model_config,
                agent_profile=profile,
            ),
            "session_id": payload.session_id,
        }
    )


@router.post("/chat/stream", summary="与 Agent 对话（SSE 流式输出）")
async def chat_stream(
    payload: ChatIn,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
) -> StreamingResponse:
    """以 SSE 逐字返回 Agent 回复；事件为 delta / error / done。"""
    # 提前构建模型并解析项目，配置类/参数类错误仍能按统一 JSON 结构返回
    _ensure_session_active(db, payload)
    profile, model_config = _agent_context(db, payload)
    service.build_model_client(model_config)
    workspace_path = _workspace_path(db, payload, profile)
    return StreamingResponse(
        service.chat_stream(
            payload.message,
            session_id=payload.session_id,
            workspace_path=workspace_path,
            model_config=model_config,
            agent_profile=profile,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
