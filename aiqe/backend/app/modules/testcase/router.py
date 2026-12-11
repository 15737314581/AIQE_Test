"""自动化测试用例读取与手工用例同步接口。

路径前缀：``/api/v1/projects/{project_id}/test-cases``
数据来自工作空间 ``AI-自动化测试用例/{类型}/_index.yaml``。
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.project.service import get_project
from app.modules.testcase import service
from app.modules.testcase.schemas import (
    CaseItem,
    CaseSyncPayload,
    CaseSyncResult,
    CaseTypeItem,
    CaseYaml,
)
from app.modules.user.models import User

router = APIRouter(tags=["自动化测试用例"])


@router.get("/projects/{project_id}/test-cases/types", summary="用例类型列表")
def list_case_types(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_types(get_project(db, project_id))
    return ok([CaseTypeItem(**item) for item in items])


@router.get("/projects/{project_id}/test-cases", summary="用例列表")
def list_cases(
    project_id: int,
    case_type: str = Query(..., alias="type", description="用例类型，即一级目录名"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_cases(get_project(db, project_id), case_type)
    return ok([CaseItem(**item) for item in items])


@router.get(
    "/projects/{project_id}/test-cases/{case_type}/{case_id}/yaml",
    summary="用例 YAML 原文",
)
def read_case_yaml(
    project_id: int,
    case_type: str,
    case_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.read_case_yaml(get_project(db, project_id), case_type, case_id)
    return ok(CaseYaml(**item))


@router.post(
    "/projects/{project_id}/test-cases/sync",
    summary="同步手工用例到自动化用例",
)
def sync_case(
    project_id: int,
    payload: CaseSyncPayload,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.sync_case(get_project(db, project_id), payload)
    return ok(CaseSyncResult(**item))
