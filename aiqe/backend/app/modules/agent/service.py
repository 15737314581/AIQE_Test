"""智能体中心业务逻辑：配置存 agent_configs 表，工作空间存 .aiqe/agents/agent_时间戳。"""

import re
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.agent.models import AgentConfig
from app.modules.agent.schemas import AgentCopy, AgentCreate, AgentUpdate
from app.modules.mcp.service import MCP_SUBDIR
from app.modules.model.models import AiModel
from app.modules.project.models import Project
from app.modules.project.service import get_project
from app.modules.skill.service import SKILLS_SUBDIR

AGENT_SUBDIR = Path(".aiqe") / "agents"
NAME_PATTERN = re.compile(r"^[\w\u4e00-\u9fa5][\w\u4e00-\u9fa5 ._-]{0,99}$")


def _validate_name(name: str) -> str:
    name = (name or "").strip()
    if not NAME_PATTERN.match(name) or ".." in name:
        raise AppError(422, "智能体名称只能包含中文、字母、数字、空格、下划线、点或短横线（1-100 位）")
    return name


def _format_time(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else ""


def _model_id(agent: AgentConfig) -> int | None:
    """数据库里 model 存模型 ID 文本，转为整数出参。"""
    text = str(agent.model or "")
    return int(text) if text.isdigit() else None


def _model_names(db: Session, agents: list[AgentConfig]) -> dict[int, str]:
    """批量取绑定模型名称，避免列表逐条查询。"""
    ids = {model_id for model_id in (_model_id(agent) for agent in agents) if model_id}
    if not ids:
        return {}
    rows = db.scalars(select(AiModel).where(AiModel.id.in_(ids))).all()
    return {row.id: row.name for row in rows}


def to_dict(agent: AgentConfig, model_name: str = "") -> dict:
    """出参：卡片展示所需字段 + 绑定统计。"""
    skills = agent.skills if isinstance(agent.skills, list) else []
    mcp = agent.mcp if isinstance(agent.mcp, list) else []
    return {
        "id": agent.id,
        "name": agent.name,
        "description": agent.description or "",
        "model": model_name,
        "model_id": _model_id(agent),
        "skill_count": len(skills),
        "mcp_count": len(mcp),
        "workspace_path": agent.workspace_path,
        "project_id": agent.project_id,
        "enabled": bool(agent.enabled),
        "created_at": _format_time(agent.created_at),
        "updated_at": _format_time(agent.updated_at),
    }


def to_detail(db: Session, agent: AgentConfig) -> dict:
    """详情出参：补充系统提示词与绑定列表，供编辑弹窗回显。"""
    model_id = _model_id(agent)
    model_name = ""
    if model_id:
        model = db.scalar(select(AiModel).where(AiModel.id == model_id))
        model_name = model.name if model else ""
    return {
        **to_dict(agent, model_name),
        "system_prompt": agent.system_prompt or "",
        "skills": agent.skills if isinstance(agent.skills, list) else [],
        "mcp": agent.mcp if isinstance(agent.mcp, list) else [],
    }


def _resolve_model(db: Session, model_id: int | None) -> tuple[str | None, str]:
    """校验绑定模型存在，返回库中存储值与展示名称。"""
    if not model_id:
        return None, ""
    model = db.scalar(select(AiModel).where(AiModel.id == model_id))
    if not model:
        raise AppError(404, "绑定的模型不存在")
    return str(model.id), model.name


def get_agent(db: Session, agent_id: int) -> AgentConfig:
    """按主键取智能体，不存在时抛 404。"""
    agent = db.scalar(select(AgentConfig).where(AgentConfig.id == agent_id))
    if not agent:
        raise AppError(404, "智能体配置不存在")
    return agent


def list_agents(db: Session, project_id: int) -> list[dict]:
    """列出当前项目的智能体，按更新时间倒序。"""
    get_project(db, project_id)
    agents = db.scalars(
        select(AgentConfig)
        .where(AgentConfig.project_id == project_id)
        .order_by(AgentConfig.updated_at.desc(), AgentConfig.id.desc())
    ).all()
    names = _model_names(db, agents)
    return [to_dict(agent, names.get(_model_id(agent), "")) for agent in agents]


def _make_workspace(project: Project) -> tuple[Path, str]:
    """在项目工作空间下创建 agent_时间戳 目录，返回绝对路径与相对路径。"""
    workspace = Path(project.workspace_path or "")
    if not project.workspace_path or not workspace.is_dir():
        raise AppError(404, "项目工作空间不存在，请先在工作空间页初始化项目目录")
    agent_root = workspace / AGENT_SUBDIR
    agent_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    dir_name = f"agent_{stamp}"
    counter = 1
    while (agent_root / dir_name).exists():
        counter += 1
        dir_name = f"agent_{stamp}_{counter}"
    target = agent_root / dir_name
    target.mkdir(parents=True)
    return target, (AGENT_SUBDIR / dir_name).as_posix()


def _agent_dir(db: Session, agent: AgentConfig) -> Path | None:
    """把 workspace_path 解析为绝对目录，越界或项目缺失时返回 None。"""
    project = db.scalar(select(Project).where(Project.id == agent.project_id))
    if not project or not project.workspace_path:
        return None
    workspace = Path(project.workspace_path)
    if not workspace.is_dir() or not agent.workspace_path:
        return None
    root = (workspace / AGENT_SUBDIR).resolve()
    target = (workspace / agent.workspace_path).resolve()
    return target if root in target.parents else None


def agent_workspace_dir(db: Session, agent: AgentConfig) -> Path | None:
    """对话时使用：解析智能体工作目录，目录缺失时按原路径补建。

    目录由创建智能体时生成并持久化在 ``workspace_path``，同一智能体每次
    对话都会得到相同路径，因此 Memory 目录可以稳定跨会话复用。
    """
    target = _agent_dir(db, agent)
    if target is not None:
        target.mkdir(parents=True, exist_ok=True)
    return target


def create_agent(db: Session, payload: AgentCreate) -> dict:
    """新增智能体：先建工作空间目录，再插入记录；入库失败时回滚目录。"""
    project = get_project(db, payload.project_id)
    name = _validate_name(payload.name)
    duplicate = db.scalar(
        select(AgentConfig).where(
            AgentConfig.project_id == payload.project_id,
            AgentConfig.name == name,
        )
    )
    if duplicate:
        raise AppError(409, f"智能体「{name}」已存在")

    model_value, model_name = _resolve_model(db, payload.model_id)
    target, relative_path = _make_workspace(project)
    agent = AgentConfig(
        name=name,
        description=payload.description.strip(),
        system_prompt=payload.system_prompt.strip(),
        model=model_value,
        skills=payload.skills,
        mcp=payload.mcp,
        workspace_path=relative_path,
        project_id=payload.project_id,
        enabled=True,
    )
    try:
        db.add(agent)
        db.commit()
        db.refresh(agent)
    except IntegrityError as exc:
        db.rollback()
        shutil.rmtree(target, ignore_errors=True)
        raise AppError(409, f"智能体「{name}」已存在") from exc
    return to_dict(agent, model_name)


def _kept_bindings(
    root: Path, names: list, suffix: str = "", require_dir: bool = False
) -> list[str]:
    """过滤出目标项目根目录下真实存在的绑定项，忽略非法路径片段。"""
    kept: list[str] = []
    for item in names:
        text = str(item or "").strip()
        if not text or "/" in text or "\\" in text or ".." in text:
            continue
        target = root / f"{text}{suffix}"
        exists = target.is_dir() if require_dir else target.is_file()
        if exists:
            kept.append(text)
    return kept


def copy_agent(db: Session, agent_id: int, payload: AgentCopy) -> dict:
    """复制智能体到目标项目：配置整体复制，新建空工作空间目录。

    目标项目缺失的同名 Skill / MCP 绑定会被忽略，并在出参中告知；
    模型为全局资源，直接沿用源智能体的绑定。
    """
    source = get_agent(db, agent_id)
    target_project = get_project(db, payload.project_id)
    name = _validate_name(payload.name)
    duplicate = db.scalar(
        select(AgentConfig).where(
            AgentConfig.project_id == payload.project_id,
            AgentConfig.name == name,
        )
    )
    if duplicate:
        raise AppError(409, f"智能体「{name}」已存在")

    workspace = Path(target_project.workspace_path or "")
    if not target_project.workspace_path or not workspace.is_dir():
        raise AppError(404, "项目工作空间不存在，请先在工作空间页初始化项目目录")

    skills = source.skills if isinstance(source.skills, list) else []
    mcp = source.mcp if isinstance(source.mcp, list) else []
    kept_skills = _kept_bindings(workspace / SKILLS_SUBDIR, skills, require_dir=True)
    kept_mcp = _kept_bindings(workspace / MCP_SUBDIR, mcp, suffix=".json")
    skipped_skills = [item for item in skills if item not in kept_skills]
    skipped_mcp = [item for item in mcp if item not in kept_mcp]

    model_name = _model_names(db, [source]).get(_model_id(source), "")
    target, relative_path = _make_workspace(target_project)
    agent = AgentConfig(
        name=name,
        description=source.description or "",
        system_prompt=source.system_prompt or "",
        model=source.model,
        skills=kept_skills,
        mcp=kept_mcp,
        workspace_path=relative_path,
        project_id=payload.project_id,
        enabled=source.enabled,
    )
    try:
        db.add(agent)
        db.commit()
        db.refresh(agent)
    except IntegrityError as exc:
        db.rollback()
        shutil.rmtree(target, ignore_errors=True)
        raise AppError(409, f"智能体「{name}」已存在") from exc
    return {
        **to_dict(agent, model_name),
        "skipped_skills": skipped_skills,
        "skipped_mcp": skipped_mcp,
    }


def update_agent(db: Session, agent_id: int, payload: AgentUpdate) -> dict:
    """保存智能体修改：基础字段与模型 / Skill / MCP 绑定整体写回。"""
    agent = get_agent(db, agent_id)
    name = _validate_name(payload.name)
    if name != agent.name:
        duplicate = db.scalar(
            select(AgentConfig).where(
                AgentConfig.project_id == agent.project_id,
                AgentConfig.name == name,
                AgentConfig.id != agent_id,
            )
        )
        if duplicate:
            raise AppError(409, f"智能体「{name}」已存在")
    model_value, model_name = _resolve_model(db, payload.model_id)
    agent.name = name
    agent.description = payload.description.strip()
    agent.system_prompt = payload.system_prompt.strip()
    agent.model = model_value
    agent.skills = payload.skills
    agent.mcp = payload.mcp
    db.commit()
    db.refresh(agent)
    return to_dict(agent, model_name)


def delete_agent(db: Session, agent_id: int) -> None:
    """删除智能体：同时移除数据库记录与对应的工作空间目录。"""
    agent = get_agent(db, agent_id)
    target = _agent_dir(db, agent)
    db.delete(agent)
    db.commit()
    if target and target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
