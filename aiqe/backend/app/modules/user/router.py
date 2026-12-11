"""用户管理接口：/api/v1/users。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok, page_response
from app.modules.user import service
from app.modules.user.models import User
from app.modules.user.schemas import PasswordReset, UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["用户管理"])


@router.get("", summary="分页查询用户")
def list_users(
    keyword: str | None = Query(None, description="账号/姓名/手机号模糊搜索"),
    role: str | None = Query(None, description="角色筛选"),
    status: str | None = Query(None, description="状态筛选"),
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(10, ge=1, le=100, description="每页条数"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items, total, current = service.list_users(
        db, keyword=keyword, role=role, status=status, page=page, size=size
    )
    return page_response([UserOut.model_validate(item) for item in items], total, current, size)


@router.post("", summary="新增用户")
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    user = service.create_user(db, payload)
    return ok(UserOut.model_validate(user), "用户已创建")


@router.get("/{user_id}", summary="用户详情")
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(UserOut.model_validate(service.get_user(db, user_id)))


@router.put("/{user_id}", summary="编辑用户")
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    user = service.update_user(db, user_id, payload)
    return ok(UserOut.model_validate(user), "用户信息已更新")


@router.delete("/{user_id}", summary="删除用户")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_user(db, user_id)
    return ok(None, "用户已删除")


@router.post("/{user_id}/reset-password", summary="重置密码")
def reset_password(
    user_id: int,
    payload: PasswordReset | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    password = payload.password if payload else "123456"
    service.reset_password(db, user_id, password)
    return ok(None, "密码已重置")


@router.post("/{user_id}/toggle-status", summary="启用/禁用用户")
def toggle_status(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    user = service.toggle_status(db, user_id)
    message = "已禁用该用户" if user.status == "disabled" else "已启用该用户"
    return ok(UserOut.model_validate(user), message)
