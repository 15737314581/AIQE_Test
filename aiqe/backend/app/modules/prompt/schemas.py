"""提示词中心出入参模型（Pydantic v2）。"""

from pydantic import BaseModel, Field, field_validator


def _check_name(value: str) -> str:
    """名称必填，长度 1-100 位。"""
    value = value.strip()
    if not 1 <= len(value) <= 100:
        raise ValueError("提示词名称长度需为 1-100 位")
    return value


def _check_content(value: str) -> str:
    """内容必填，长度不超过 20000 位。"""
    value = value.strip()
    if not value:
        raise ValueError("提示词内容不能为空")
    if len(value) > 20000:
        raise ValueError("提示词内容长度不能超过 20000 位")
    return value


class PromptCreate(BaseModel):
    """新增提示词入参：名称与内容必填。"""

    name: str = Field(..., description="提示词名称")
    content: str = Field(..., description="提示词内容")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        return _check_content(value)


class PromptUpdate(BaseModel):
    """编辑提示词入参：名称与内容必填。"""

    name: str = Field(..., description="提示词名称")
    content: str = Field(..., description="提示词内容")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        return _check_content(value)


class PromptOut(BaseModel):
    """提示词出参。"""

    id: int
    name: str
    content: str
    created_at: str
    updated_at: str
