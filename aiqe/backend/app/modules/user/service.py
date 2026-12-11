"""用户管理业务逻辑：查询、增删改、重置密码、启停。"""

import math

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import hash_password
from app.modules.user.models import User
from app.modules.user.schemas import UserCreate, UserUpdate


def get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "用户不存在或已被删除")
    return user


def list_users(
    db: Session,
    keyword: str | None = None,
    role: str | None = None,
    status: str | None = None,
    page: int = 1,
    size: int = 10,
) -> tuple[list[User], int, int]:
    """分页查询，返回 (当前页数据, 总数, 归一化后的页码)。"""
    stmt = select(User)

    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        # PostgreSQL 区分大小写，统一用 ilike 保持与 MySQL 模糊搜索一致
        stmt = stmt.where(
            or_(User.username.ilike(like), User.nickname.ilike(like), User.phone.ilike(like))
        )
    if role:
        stmt = stmt.where(User.role == role)
    if status:
        stmt = stmt.where(User.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    # 页码越界时归一到最后一页，避免返回空白页
    total_pages = max(1, math.ceil(total / size))
    current = min(max(page, 1), total_pages)

    rows = db.scalars(
        stmt.order_by(User.created_at.desc(), User.id.desc())
        .offset((current - 1) * size)
        .limit(size)
    ).all()
    return list(rows), total, current


def _ensure_unique(
    db: Session,
    username: str | None = None,
    phone: str | None = None,
    exclude_id: int | None = None,
) -> None:
    """账号、手机号全局唯一校验；编辑时排除自身。"""
    if username:
        stmt = select(User.id).where(User.username == username)
        if exclude_id is not None:
            stmt = stmt.where(User.id != exclude_id)
        if db.scalar(stmt) is not None:
            raise AppError(400, "该账号已存在")

    if phone:
        stmt = select(User.id).where(User.phone == phone)
        if exclude_id is not None:
            stmt = stmt.where(User.id != exclude_id)
        if db.scalar(stmt) is not None:
            raise AppError(400, "该手机号已被使用")


def create_user(db: Session, payload: UserCreate) -> User:
    _ensure_unique(db, username=payload.username, phone=payload.phone)

    user = User(
        username=payload.username,
        nickname=payload.nickname,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=payload.role,
        status=payload.status,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, payload: UserUpdate) -> User:
    user = get_user(db, user_id)
    _ensure_unique(
        db, username=payload.username, phone=payload.phone, exclude_id=user.id
    )

    user.username = payload.username
    user.nickname = payload.nickname
    user.phone = payload.phone
    user.role = payload.role
    user.status = payload.status
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user_id: int) -> None:
    user = get_user(db, user_id)
    db.delete(user)
    db.commit()


def reset_password(db: Session, user_id: int, password: str = "123456") -> User:
    user = get_user(db, user_id)
    user.password_hash = hash_password(password)
    db.commit()
    db.refresh(user)
    return user


def toggle_status(db: Session, user_id: int) -> User:
    user = get_user(db, user_id)
    user.status = "disabled" if user.status == "active" else "active"
    db.commit()
    db.refresh(user)
    return user
