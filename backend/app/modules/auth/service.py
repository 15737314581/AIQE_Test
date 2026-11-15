"""登录业务逻辑。"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import verify_password
from app.modules.user.models import User


def authenticate(db: Session, username: str, password: str) -> User:
    """校验账号密码与状态：账号/密码错误 401，禁用 403。"""
    user = db.scalar(select(User).where(User.username == username.strip()))
    if user is None or not verify_password(password, user.password_hash):
        raise AppError(401, "账号或密码错误")
    if user.status != "active":
        raise AppError(403, "该账号已被禁用，请联系管理员")
    return user
