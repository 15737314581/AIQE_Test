"""模型中心接口：/api/v1/models。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.model import service
from app.modules.model.schemas import ModelCreate, ModelUpdate
from app.modules.user.models import User

router = APIRouter(prefix="/models", tags=["模型中心"])


@router.get("", summary="查询模型列表")
def list_models(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok([service.serialize_model(item) for item in service.list_models(db)])


@router.post("", summary="新增模型")
def create_model(
    payload: ModelCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    model = service.create_model(db, payload)
    return ok(service.serialize_model(model), "模型已创建")


@router.put("/{model_id}", summary="编辑模型")
def update_model(
    model_id: int,
    payload: ModelUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    model = service.update_model(db, model_id, payload)
    return ok(service.serialize_model(model), "模型已更新")


@router.delete("/{model_id}", summary="删除模型")
def delete_model(
    model_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_model(db, model_id)
    return ok(None, "模型已删除")


@router.post("/{model_id}/default", summary="设为默认模型")
def set_default(
    model_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    model = service.set_default(db, model_id)
    return ok(service.serialize_model(model), "已设为默认模型")
