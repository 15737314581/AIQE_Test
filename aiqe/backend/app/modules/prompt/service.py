"""提示词中心业务逻辑：常用系统提示词的增删改查。"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.prompt.models import AiPrompt
from app.modules.prompt.schemas import PromptCreate, PromptUpdate


def serialize_prompt(prompt: AiPrompt) -> dict:
    """转换成出参。"""
    return {
        "id": prompt.id,
        "name": prompt.name,
        "content": prompt.content,
        "created_at": prompt.created_at.strftime("%Y-%m-%d %H:%M") if prompt.created_at else "",
        "updated_at": prompt.updated_at.strftime("%Y-%m-%d %H:%M") if prompt.updated_at else "",
    }


def get_prompt(db: Session, prompt_id: int) -> AiPrompt:
    """按 ID 取提示词，不存在时抛 404。"""
    prompt = db.get(AiPrompt, prompt_id)
    if prompt is None:
        raise AppError(404, "提示词不存在")
    return prompt


def list_prompts(db: Session) -> list[AiPrompt]:
    """按更新时间倒序返回全部提示词。"""
    stmt = select(AiPrompt).order_by(AiPrompt.updated_at.desc(), AiPrompt.id.desc())
    return list(db.scalars(stmt).all())


def create_prompt(db: Session, payload: PromptCreate) -> AiPrompt:
    """新增提示词。"""
    prompt = AiPrompt(name=payload.name, content=payload.content)
    db.add(prompt)
    db.commit()
    db.refresh(prompt)
    return prompt


def update_prompt(db: Session, prompt_id: int, payload: PromptUpdate) -> AiPrompt:
    """编辑提示词。"""
    prompt = get_prompt(db, prompt_id)
    prompt.name = payload.name
    prompt.content = payload.content
    db.commit()
    db.refresh(prompt)
    return prompt


def delete_prompt(db: Session, prompt_id: int) -> None:
    """删除提示词。"""
    prompt = get_prompt(db, prompt_id)
    db.delete(prompt)
    db.commit()
