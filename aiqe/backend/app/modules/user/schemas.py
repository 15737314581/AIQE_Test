"""用户模块出入参模型（Pydantic v2）。"""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

Role = Literal["admin", "tester", "dev", "guest"]
Status = Literal["active", "disabled"]

USERNAME_RE = re.compile(r"[A-Za-z0-9_-]+")
PHONE_RE = re.compile(r"1\d{10}")


def _check_username(value: str) -> str:
    value = value.strip()
    if not 3 <= len(value) <= 20 or not USERNAME_RE.fullmatch(value):
        raise ValueError("账号需为 3-20 位字母、数字、下划线或短横线")
    return value


def _check_nickname(value: str) -> str:
    value = value.strip()
    if not 2 <= len(value) <= 20:
        raise ValueError("姓名长度需为 2-20 位")
    return value


def _check_phone(value: str) -> str:
    value = value.strip()
    if not PHONE_RE.fullmatch(value):
        raise ValueError("手机号格式不正确（需为 11 位数字）")
    return value


def _check_password(value: str) -> str:
    if not 6 <= len(value) <= 20:
        raise ValueError("密码长度为 6-20 位")
    return value


class UserCreate(BaseModel):
    """新增用户入参。"""

    username: str = Field(..., description="登录账号")
    nickname: str = Field(..., description="姓名")
    phone: str = Field(..., description="手机号")
    password: str = Field(..., description="登录密码")
    role: Role = Field("tester", description="角色")
    status: Status = Field("active", description="状态")

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        return _check_username(value)

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: str) -> str:
        return _check_nickname(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return _check_phone(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _check_password(value)


class UserUpdate(BaseModel):
    """编辑用户入参（不含密码）。"""

    username: str
    nickname: str
    phone: str
    role: Role = "tester"
    status: Status = "active"

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        return _check_username(value)

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: str) -> str:
        return _check_nickname(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return _check_phone(value)


class PasswordReset(BaseModel):
    """重置密码入参，缺省重置为 123456。"""

    password: str = Field("123456", description="新密码")

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _check_password(value)


class UserOut(BaseModel):
    """用户出参：不含密码哈希。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    nickname: str
    phone: str
    role: str
    status: str
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        return value.strftime("%Y-%m-%d %H:%M")
