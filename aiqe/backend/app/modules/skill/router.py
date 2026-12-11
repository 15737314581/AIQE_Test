"""Skill 中心接口：/api/v1/skills，读写项目工作空间下的 .aiqe/skills。"""

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.skill import service
from app.modules.skill.schemas import SkillCreate, SkillUpdate
from app.modules.user.models import User

router = APIRouter(prefix="/skills", tags=["Skill 中心"])


@router.get("", summary="查询当前项目的 Skill 列表")
def list_skills(
    project_id: int = Query(..., gt=0, description="项目 ID"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_skills(db, project_id)
    return ok({"total": len(items), "items": items})


@router.post("", summary="新增 Skill")
def create_skill(
    payload: SkillCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    skill = service.create_skill(db, payload)
    return ok(skill, "Skill 已创建")


@router.post("/upload", summary="上传并解压 zip 技能包")
async def upload_skill_pack(
    project_id: int = Query(..., gt=0, description="项目 ID"),
    file: UploadFile = File(..., description="zip 技能包"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    data = await file.read()
    created = service.upload_skill_pack(db, project_id, file.filename or "", data)
    return ok({"created": created}, f"已导入 {len(created)} 个 Skill")


@router.get("/{name}", summary="查看 Skill 详情")
def get_skill(
    name: str,
    project_id: int = Query(..., gt=0, description="项目 ID"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.get_skill(db, project_id, name))


@router.put("/{name}", summary="保存 Skill 正文")
def update_skill(
    name: str,
    payload: SkillUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    skill = service.update_skill(
        db, payload.project_id, name, payload.content, payload.description
    )
    return ok(skill, "Skill 已保存")


@router.delete("/{name}", summary="删除 Skill")
def delete_skill(
    name: str,
    project_id: int = Query(..., gt=0, description="项目 ID"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_skill(db, project_id, name)
    return ok(None, "Skill 已删除")
