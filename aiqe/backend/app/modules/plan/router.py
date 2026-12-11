"""AI 自动化测试计划接口。

路径前缀：``/api/v1/projects/{project_id}/automation-plans``
一个计划对应工作空间 ``AI-自动化测试计划/{目录名}/meta.yaml`` 文件。
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.plan import execution, service
from app.modules.plan.schemas import (
    PlanCreate,
    PlanDetail,
    PlanListItem,
    PlanRunRequest,
    PlanUpdate,
)
from app.modules.project.service import get_project
from app.modules.user.models import User

router = APIRouter(tags=["AI 自动化测试计划"])


@router.get("/projects/{project_id}/automation-plans", summary="计划列表")
def list_plans(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = get_project(db, project_id)
    items = service.list_plans(project)
    for item in items:
        item["run_status"], item["last_run_id"] = execution.latest_run(
            project, item["dir_name"]
        )
    return ok([PlanListItem(**item) for item in items])


@router.post("/projects/{project_id}/automation-plans", summary="新增计划")
def create_plan(
    project_id: int,
    payload: PlanCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.create_plan(get_project(db, project_id), payload)
    return ok(PlanListItem(**item), "计划已创建")


@router.get("/projects/{project_id}/automation-plans/{plan_key}", summary="计划详情")
def get_plan(
    project_id: int,
    plan_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = get_project(db, project_id)
    item = service.get_plan(project, plan_key)
    item["run_status"], item["last_run_id"] = execution.latest_run(
        project, item["dir_name"]
    )
    return ok(PlanDetail(**item))


@router.put("/projects/{project_id}/automation-plans/{plan_key}", summary="编辑计划")
def update_plan(
    project_id: int,
    plan_key: str,
    payload: PlanUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.update_plan(get_project(db, project_id), plan_key, payload)
    return ok(PlanListItem(**item), "计划已保存")


@router.post(
    "/projects/{project_id}/automation-plans/{plan_key}/run", summary="立即执行计划"
)
def run_plan(
    project_id: int,
    plan_key: str,
    payload: PlanRunRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    info = execution.start_run(get_project(db, project_id), plan_key, payload)
    return ok(info, "计划已开始执行")


@router.get(
    "/projects/{project_id}/automation-plans/{plan_key}/run/{run_id}",
    summary="执行状态与增量日志",
)
def get_run(
    project_id: int,
    plan_key: str,
    run_id: str,
    offset: int = 0,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    info = execution.get_run(
        get_project(db, project_id), plan_key, run_id, offset
    )
    return ok(info)


@router.get(
    "/projects/{project_id}/automation-plans/{plan_key}/runs", summary="执行记录"
)
def list_runs(
    project_id: int,
    plan_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = execution.list_runs(get_project(db, project_id), plan_key)
    return ok(items)


@router.post("/projects/{project_id}/automation-plans/{plan_key}/copy", summary="复制计划")
def copy_plan(
    project_id: int,
    plan_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.copy_plan(get_project(db, project_id), plan_key)
    return ok(PlanListItem(**item), "计划已复制")


@router.delete("/projects/{project_id}/automation-plans/{plan_key}", summary="删除计划")
def delete_plan(
    project_id: int,
    plan_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_plan(get_project(db, project_id), plan_key)
    return ok(None, "计划已删除")
