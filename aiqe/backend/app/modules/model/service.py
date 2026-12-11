"""模型中心业务逻辑：配置增删改查与默认模型切换。"""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.model.models import AiModel
from app.modules.model.schemas import ModelCreate, ModelUpdate


def mask_api_key(key: str) -> str:
    """密钥脱敏：保留前 3 位与后 4 位，中间用 *** 代替。"""
    if not key:
        return ""
    if len(key) <= 8:
        return "***"
    return f"{key[:3]}***{key[-4:]}"


def serialize_model(model: AiModel) -> dict:
    """转换成出参：绝不返回明文 Key。"""
    return {
        "id": model.id,
        "name": model.name,
        "provider": model.provider,
        "model_code": model.model_code,
        "base_url": model.base_url,
        "key_masked": mask_api_key(model.api_key),
        "is_default": bool(model.is_default),
        "created_at": model.created_at.strftime("%Y-%m-%d %H:%M") if model.created_at else "",
        "updated_at": model.updated_at.strftime("%Y-%m-%d %H:%M") if model.updated_at else "",
    }


def get_model(db: Session, model_id: int) -> AiModel:
    """按 ID 取模型，不存在时抛 404。"""
    model = db.get(AiModel, model_id)
    if model is None:
        raise AppError(404, "模型不存在")
    return model


def get_default_model(db: Session) -> AiModel | None:
    """取默认模型；尚未设置默认时返回 None。"""
    return db.scalar(select(AiModel).where(AiModel.is_default.is_(True)).limit(1))


def list_models(db: Session) -> list[AiModel]:
    """默认模型排在最前，其余按更新时间倒序。"""
    stmt = select(AiModel).order_by(
        AiModel.is_default.desc(), AiModel.updated_at.desc(), AiModel.id.desc()
    )
    return list(db.scalars(stmt).all())


def create_model(db: Session, payload: ModelCreate) -> AiModel:
    """新增模型；平台第一条记录自动设为默认。"""
    total = db.scalar(select(func.count()).select_from(AiModel)) or 0
    model = AiModel(
        name=payload.name,
        provider=payload.provider,
        model_code=payload.model_code,
        base_url=payload.base_url,
        api_key=payload.api_key,
        is_default=total == 0,
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return model


def update_model(db: Session, model_id: int, payload: ModelUpdate) -> AiModel:
    """编辑模型；Key 留空表示沿用原值。"""
    model = get_model(db, model_id)
    model.name = payload.name
    model.provider = payload.provider
    model.model_code = payload.model_code
    model.base_url = payload.base_url
    if payload.api_key:
        model.api_key = payload.api_key
    db.commit()
    db.refresh(model)
    return model


def delete_model(db: Session, model_id: int) -> None:
    """删除模型；删除默认模型后其余记录保持非默认。"""
    model = get_model(db, model_id)
    db.delete(model)
    db.commit()


def set_default(db: Session, model_id: int) -> AiModel:
    """把指定模型设为默认，同时取消其他模型的默认标记。"""
    model = get_model(db, model_id)
    db.execute(update(AiModel).values(is_default=False))
    model.is_default = True
    db.commit()
    db.refresh(model)
    return model
