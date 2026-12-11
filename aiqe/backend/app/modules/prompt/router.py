"""提示词中心接口：/api/v1/prompts。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.prompt import service
from app.modules.prompt.schemas import PromptCreate, PromptUpdate
from app.modules.user.models import User

router = APIRouter(prefix="/prompts", tags=["提示词中心"])


@router.get("", summary="查询提示词列表")
def list_prompts(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok([service.serialize_prompt(item) for item in service.list_prompts(db)])


@router.post("", summary="新增提示词")
def create_prompt(
    payload: PromptCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    prompt = service.create_prompt(db, payload)
    return ok(service.serialize_prompt(prompt), "提示词已创建")


@router.put("/{prompt_id}", summary="编辑提示词")
def update_prompt(
    prompt_id: int,
    payload: PromptUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    prompt = service.update_prompt(db, prompt_id, payload)
    return ok(service.serialize_prompt(prompt), "提示词已更新")


@router.delete("/{prompt_id}", summary="删除提示词")
def delete_prompt(
    prompt_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_prompt(db, prompt_id)
    return ok(None, "提示词已删除")
