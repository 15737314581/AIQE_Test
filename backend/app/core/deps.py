"""公共依赖：从 Bearer token 解析当前登录用户。"""

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.security import decode_token
from app.modules.user.models import User

bearer_scheme = HTTPBearer(auto_error=False)

# 浏览器内嵌请求（<img> / <iframe>）无法带 Authorization 头，改用登录时下发的 Cookie
TOKEN_COOKIE_NAME = "aiqe_token"


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """校验令牌并返回用户；优先 Header，其次 Cookie；未登录 401。"""
    token = credentials.credentials if credentials else ""
    if not token:
        token = request.cookies.get(TOKEN_COOKIE_NAME, "")
    if not token:
        raise AppError(401, "未登录或登录已失效，请重新登录")

    payload = decode_token(token)
    try:
        user_id = int(payload.get("sub", 0))
    except (TypeError, ValueError):
        raise AppError(401, "登录已失效，请重新登录")

    user = db.get(User, user_id)
    if user is None:
        raise AppError(401, "用户不存在或已被删除")
    if user.status != "active":
        raise AppError(403, "该账号已被禁用，请联系管理员")
    return user
