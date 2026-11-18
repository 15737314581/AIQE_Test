"""AI-动态函数管理接口。

路径前缀：``/api/v1/projects/{project_id}``
- ``/function-types``：函数类型管理
- ``/functions``：函数列表、详情、增删改、启用切换与测试执行
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.dynfunc import service
from app.modules.dynfunc.schemas import (
    FunctionCreate,
    FunctionDetail,
    FunctionListItem,
    FunctionRunIn,
    FunctionRunOut,
    FunctionTypeOut,
    FunctionTypePayload,
    FunctionUpdate,
)
from app.modules.project.service import get_project
from app.modules.user.models import User

router = APIRouter(tags=["AI-动态函数管理"])


@router.get("/projects/{project_id}/function-types", summary="函数类型列表")
def list_types(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_types(get_project(db, project_id))
    return ok([FunctionTypeOut(**item) for item in items])


@router.post("/projects/{project_id}/function-types", summary="新增函数类型")
def create_type(
    project_id: int,
    payload: FunctionTypePayload,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.create_type(get_project(db, project_id), payload.name)
    return ok(FunctionTypeOut(**item), "函数类型已创建")


@router.put("/projects/{project_id}/function-types/{type_name}", summary="重命名函数类型")
def rename_type(
    project_id: int,
    type_name: str,
    payload: FunctionTypePayload,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.rename_type(get_project(db, project_id), type_name, payload.name)
    return ok(FunctionTypeOut(**item), "函数类型已重命名")


@router.delete("/projects/{project_id}/function-types/{type_name}", summary="删除函数类型")
def delete_type(
    project_id: int,
    type_name: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_type(get_project(db, project_id), type_name)
    return ok(None, "函数类型已删除")


@router.get("/projects/{project_id}/functions", summary="函数列表")
def list_functions(
    project_id: int,
    keyword: str = Query("", description="关键字（函数代码/名称/说明）"),
    type_name: str = Query("", alias="type", description="函数类型"),
    include_disabled: bool = Query(True, description="是否包含禁用函数"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_functions(
        get_project(db, project_id),
        keyword=keyword,
        type_name=type_name,
        include_disabled=include_disabled,
    )
    return ok([FunctionListItem(**item) for item in items])


@router.post("/projects/{project_id}/functions", summary="新增函数")
def create_function(
    project_id: int,
    payload: FunctionCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.create_function(get_project(db, project_id), payload)
    return ok(FunctionDetail(**item), "函数已创建")


@router.get("/projects/{project_id}/functions/{func_code}", summary="函数详情")
def get_function(
    project_id: int,
    func_code: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.get_function(get_project(db, project_id), func_code)
    return ok(FunctionDetail(**item))


@router.put("/projects/{project_id}/functions/{func_code}", summary="更新函数")
def update_function(
    project_id: int,
    func_code: str,
    payload: FunctionUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.update_function(get_project(db, project_id), func_code, payload)
    return ok(FunctionDetail(**item), "函数已更新")


@router.delete("/projects/{project_id}/functions/{func_code}", summary="删除函数")
def delete_function(
    project_id: int,
    func_code: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_function(get_project(db, project_id), func_code)
    return ok(None, "函数已删除")


@router.post("/projects/{project_id}/functions/{func_code}/toggle", summary="切换函数启用/禁用")
def toggle_function(
    project_id: int,
    func_code: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.toggle_function(get_project(db, project_id), func_code)
    return ok(FunctionDetail(**item), "函数状态已切换")


@router.post("/projects/{project_id}/functions/{func_code}/run", summary="测试执行函数")
def run_function(
    project_id: int,
    func_code: str,
    payload: FunctionRunIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = service.run_function(db, project_id, func_code, payload)
    return ok(FunctionRunOut(**item), "函数执行完成")
