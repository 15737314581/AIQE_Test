"""AI-环境配置接口：/api/v1/projects/{project_id}/envs。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.env import service
from app.modules.env.schemas import (
    EnvContextOut,
    EnvCreate,
    EnvOut,
    EnvUpdate,
    VariableBatchIn,
    VariableCreate,
    VariableOut,
    VariableUpdate,
)
from app.modules.user.models import User

router = APIRouter(prefix="/projects/{project_id}/envs", tags=["测试环境管理"])


@router.get("", summary="环境列表（自动保障默认环境）")
def list_envs(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_envs(db, project_id)
    return ok([EnvOut(**item) for item in items])


@router.post("", summary="新增环境")
def create_env(
    project_id: int,
    payload: EnvCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(EnvOut(**service.create_env(db, project_id, payload)), "环境已创建")


@router.put("/{env_key}", summary="更新环境")
def update_env(
    project_id: int,
    env_key: str,
    payload: EnvUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(EnvOut(**service.update_env(db, project_id, env_key, payload)), "环境已更新")


@router.delete("/{env_key}", summary="删除环境")
def delete_env(
    project_id: int,
    env_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_env(db, project_id, env_key)
    return ok(None, "环境已删除")


@router.post("/{env_key}/default", summary="设为默认环境")
def set_default_env(
    project_id: int,
    env_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(
        EnvOut(**service.set_default_env(db, project_id, env_key)),
        "已设为默认环境",
    )


@router.post("/{env_key}/toggle", summary="切换环境启用/禁用")
def toggle_env(
    project_id: int,
    env_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(EnvOut(**service.toggle_env(db, project_id, env_key)), "环境状态已切换")


@router.get("/{env_key}/variables", summary="环境变量列表")
def list_variables(
    project_id: int,
    env_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_variables(db, project_id, env_key)
    return ok([VariableOut(**item) for item in items])


@router.post("/{env_key}/variables", summary="新增变量（同步到其他环境）")
def create_variable(
    project_id: int,
    env_key: str,
    payload: VariableCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(
        VariableOut(**service.create_variable(db, project_id, env_key, payload)),
        "变量已新增",
    )


@router.post("/{env_key}/variables/batch", summary="批量新增变量")
def batch_create_variables(
    project_id: int,
    env_key: str,
    payload: VariableBatchIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.batch_create_variables(db, project_id, env_key, payload.variables)
    return ok([VariableOut(**item) for item in items], f"已新增 {len(items)} 个变量")


@router.post("/{env_key}/variables/reload", summary="重新加载变量")
def reload_variables(
    project_id: int,
    env_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.reload_variables(db, project_id, env_key)
    return ok([VariableOut(**item) for item in items], "变量已重新加载")


@router.put("/{env_key}/variables/{var_key}", summary="更新变量")
def update_variable(
    project_id: int,
    env_key: str,
    var_key: str,
    payload: VariableUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(
        VariableOut(**service.update_variable(db, project_id, env_key, var_key, payload)),
        "变量已更新",
    )


@router.delete("/{env_key}/variables/{var_key}", summary="删除变量（同步到所有环境）")
def delete_variable(
    project_id: int,
    env_key: str,
    var_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_variable(db, project_id, env_key, var_key)
    return ok(None, "变量已删除")


@router.get("/{env_key}/context", summary="获取环境变量上下文（供用例执行注入）")
def get_env_context(
    project_id: int,
    env_key: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(EnvContextOut(**service.load_context(db, project_id, env_key)))
