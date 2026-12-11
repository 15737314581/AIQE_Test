"""自动化流程编排接口。

路径前缀：``/api/v1/projects/{project_id}/automation-flows``
一个编排对应工作空间 ``AI-自动化测试编排/{编排ID}.yaml`` 文件。
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.flow import service
from app.modules.flow.schemas import FlowCreate, FlowDetail, FlowListItem, FlowUpdate
from app.modules.project.service import get_project
from app.modules.user.models import User

router = APIRouter(tags=["自动化流程编排"])


@router.get("/projects/{project_id}/automation-flows", summary="编排列表")
def list_flows(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_flows(get_project(db, project_id))
    return ok([FlowListItem(**item) for item in items])


@router.post("/projects/{project_id}/automation-flows", summary="新增编排")
def create_flow(
    project_id: int,
    payload: FlowCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.create_flow(get_project(db, project_id), payload)
    return ok(FlowDetail(**item), "编排已创建")


@router.get("/projects/{project_id}/automation-flows/{flow_id}", summary="编排详情")
def get_flow(
    project_id: int,
    flow_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.get_flow(get_project(db, project_id), flow_id)
    return ok(FlowDetail(**item))


@router.put("/projects/{project_id}/automation-flows/{flow_id}", summary="编辑编排")
def update_flow(
    project_id: int,
    flow_id: str,
    payload: FlowUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.update_flow(get_project(db, project_id), flow_id, payload)
    return ok(FlowDetail(**item), "编排已保存")


@router.post("/projects/{project_id}/automation-flows/{flow_id}/copy", summary="复制编排")
def copy_flow(
    project_id: int,
    flow_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.copy_flow(get_project(db, project_id), flow_id)
    return ok(FlowDetail(**item), "编排已复制")


@router.delete("/projects/{project_id}/automation-flows/{flow_id}", summary="删除编排")
def delete_flow(
    project_id: int,
    flow_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_flow(get_project(db, project_id), flow_id)
    return ok(None, "编排已删除")
