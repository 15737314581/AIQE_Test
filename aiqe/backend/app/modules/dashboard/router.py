"""全局数据报表接口。

路径前缀：``/api/v1/projects/{project_id}/dashboard``
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.dashboard import service
from app.modules.project.service import get_project
from app.modules.user.models import User

router = APIRouter(tags=["全局数据报表"])

BASE = "/projects/{project_id}/dashboard"


@router.get(BASE, summary="报表中心总览")
def get_overview(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """手工用例分布与自动化执行汇总，供全局数据报表页面展示。"""
    return ok(service.overview(get_project(db, project_id)))
