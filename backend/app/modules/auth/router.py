"""登录接口：/api/v1/auth。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.core.security import create_access_token
from app.modules.auth import service
from app.modules.auth.schemas import LoginPayload, LoginResult
from app.modules.user.models import User
from app.modules.user.schemas import UserOut

router = APIRouter(prefix="/auth", tags=["登录认证"])


@router.post("/login", summary="账号密码登录")
def login(payload: LoginPayload, db: Session = Depends(get_db)):
    user = service.authenticate(db, payload.username, payload.password)
    token, expires_in = create_access_token(user)
    result = LoginResult(
        token=token,
        expiresIn=expires_in,
        user=UserOut.model_validate(user),
    )
    return ok(result, "登录成功")


@router.get("/me", summary="获取当前登录用户")
def me(current_user: User = Depends(get_current_user)):
    return ok(UserOut.model_validate(current_user))


@router.post("/logout", summary="退出登录")
def logout(_: User = Depends(get_current_user)):
    # 无状态 JWT，前端丢弃 token 即可
    return ok(None, "已退出登录")
