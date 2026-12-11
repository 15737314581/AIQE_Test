"""登录接口：/api/v1/auth。"""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import TOKEN_COOKIE_NAME, get_current_user
from app.core.response import ok
from app.core.security import create_access_token
from app.modules.auth import service
from app.modules.auth.schemas import LoginPayload, LoginResult
from app.modules.user.models import User
from app.modules.user.schemas import UserOut

router = APIRouter(prefix="/auth", tags=["登录认证"])


def _set_token_cookie(response: Response, token: str, expires_in: int) -> None:
    """下发 HttpOnly Cookie，供图片 / iframe 等同源内嵌请求鉴权。"""
    response.set_cookie(
        TOKEN_COOKIE_NAME,
        token,
        max_age=expires_in,
        httponly=True,
        samesite="lax",
        path="/api",
    )


@router.post("/login", summary="账号密码登录")
def login(payload: LoginPayload, response: Response, db: Session = Depends(get_db)):
    user = service.authenticate(db, payload.username, payload.password)
    token, expires_in = create_access_token(user)
    _set_token_cookie(response, token, expires_in)
    result = LoginResult(
        token=token,
        expiresIn=expires_in,
        user=UserOut.model_validate(user),
    )
    return ok(result, "登录成功")


@router.post("/session", summary="同步内嵌请求鉴权 Cookie")
def sync_session(
    response: Response,
    current_user: User = Depends(get_current_user),
):
    """已有 Header 登录态时补齐 Cookie，兼容升级前已登录的会话。"""
    token, expires_in = create_access_token(current_user)
    _set_token_cookie(response, token, expires_in)
    return ok(None, "登录态已同步")


@router.get("/me", summary="获取当前登录用户")
def me(current_user: User = Depends(get_current_user)):
    return ok(UserOut.model_validate(current_user))


@router.post("/logout", summary="退出登录")
def logout(response: Response, _: User = Depends(get_current_user)):
    # 无状态 JWT，前端丢弃 token；同时清除内嵌请求使用的 Cookie
    response.delete_cookie(TOKEN_COOKIE_NAME, path="/api")
    return ok(None, "已退出登录")
