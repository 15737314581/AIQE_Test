"""登录入参与返回结构。"""

from pydantic import BaseModel, Field, field_validator

from app.modules.user.schemas import UserOut


class LoginPayload(BaseModel):
    """登录入参。"""

    username: str = Field(..., description="登录账号")
    password: str = Field(..., description="登录密码")

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("请输入账号")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value:
            raise ValueError("请输入密码")
        return value


class LoginResult(BaseModel):
    """登录成功返回。"""

    token: str
    tokenType: str = "Bearer"
    expiresIn: int
    user: UserOut
