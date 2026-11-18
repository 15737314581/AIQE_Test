"""种子数据：默认项目。默认项目供项目中心兜底，禁止编辑与删除。"""

import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.project.models import Project

DEFAULT_PROJECT_NAME = "默认项目"
logger = logging.getLogger(__name__)


def _ensure_dir(path: Path) -> None:
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("工作空间目录创建失败 %s：%s", path, exc)


def _normalize_relative_paths(db: Session) -> None:
    """历史数据兼容：相对路径按用户主目录解析为绝对路径，并补建目录。"""
    changed = False
    for project in db.scalars(select(Project).where(Project.is_deleted.is_(False))):
        path = Path(project.workspace_path or "")
        if not project.workspace_path or path.is_absolute():
            continue
        target = (Path.home() / path).resolve()
        _ensure_dir(target)
        project.workspace_path = str(target)
        changed = True
    if changed:
        db.commit()


def seed_projects(db: Session) -> None:
    """写入默认项目，并确保默认项目工作空间目录真实存在。"""
    default_dir = (settings.workspace_root_path / DEFAULT_PROJECT_NAME).resolve()
    _ensure_dir(default_dir)
    for name in settings.workspace_default_dirs:
        _ensure_dir(default_dir / name)

    existing = db.scalar(
        select(Project).where(
            Project.is_default.is_(True), Project.is_deleted.is_(False)
        )
    )
    if existing is not None:
        if existing.workspace_path != str(default_dir):
            existing.workspace_path = str(default_dir)
            db.commit()
    else:
        db.add(
            Project(
                name=DEFAULT_PROJECT_NAME,
                description="系统内置默认项目，不可编辑或删除",
                workspace_path=str(default_dir),
                is_active=True,
                is_default=True,
            )
        )
        db.commit()

    _normalize_relative_paths(db)
