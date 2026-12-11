"""项目管理业务逻辑：列表、增改查、软删除。"""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.modules.project.models import Project
from app.modules.project.schemas import ProjectCreate, ProjectUpdate
from app.modules.project.workspace import ensure_writable, init_workspace_tree


def get_project(db: Session, project_id: int) -> Project:
    """按 ID 获取未删除的项目，不存在时抛 404。"""
    project = db.get(Project, project_id)
    if project is None or project.is_deleted:
        raise AppError(404, "项目不存在或已被删除")
    return project


def list_projects(db: Session) -> list[Project]:
    """项目中心只展示启用且未删除的项目，默认项目置顶。"""
    rows = db.scalars(
        select(Project)
        .where(Project.is_deleted.is_(False), Project.is_active.is_(True))
        .order_by(Project.is_default.desc(), Project.created_at.asc(), Project.id.asc())
    ).all()
    return list(rows)


def _ensure_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    """项目名称在未删除的项目中唯一，编辑时排除自身。"""
    stmt = select(Project.id).where(
        Project.name == name, Project.is_deleted.is_(False)
    )
    if exclude_id is not None:
        stmt = stmt.where(Project.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise AppError(400, "该项目名称已存在")


def _resolve_workspace_path(name: str, workspace_path: str | None) -> Path:
    """计算项目工作空间的绝对路径。

    - 未填写：默认根目录 ~/.huace_data/workspace/{项目名称}
    - 相对路径：相对用户主目录解析
    - 绝对路径：直接使用
    """
    if workspace_path and workspace_path.strip():
        raw = Path(workspace_path.strip()).expanduser()
        target = raw if raw.is_absolute() else Path.home() / raw
    else:
        target = settings.workspace_root_path / name
    return target.resolve()


def create_project(db: Session, payload: ProjectCreate) -> Project:
    _ensure_name_unique(db, payload.name)

    workspace_dir = _resolve_workspace_path(payload.name, payload.workspace_path)
    # 新建项目即落地真实目录，并初始化预置目录树
    init_workspace_tree(workspace_dir)
    ensure_writable(workspace_dir)

    project = Project(
        name=payload.name,
        description=payload.description,
        workspace_path=str(workspace_dir),
        is_active=True,
        is_default=False,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(db: Session, project_id: int, payload: ProjectUpdate) -> Project:
    project = get_project(db, project_id)
    # 默认项目是系统兜底项目，不允许改名或改目录
    if project.is_default:
        raise AppError(403, "默认项目不允许编辑")

    _ensure_name_unique(db, payload.name, exclude_id=project.id)

    workspace_dir = _resolve_workspace_path(payload.name, payload.workspace_path)
    # 修改路径时立即校验可写，避免保存成功后才在新建编排时报错
    ensure_writable(workspace_dir)

    project.name = payload.name
    project.description = payload.description
    project.workspace_path = str(workspace_dir)
    if payload.is_active is not None:
        project.is_active = payload.is_active

    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project_id: int) -> None:
    """软删除：只置 is_deleted，保留数据便于追溯。"""
    project = get_project(db, project_id)
    if project.is_default:
        raise AppError(403, "默认项目不允许删除")

    project.is_deleted = True
    db.commit()
