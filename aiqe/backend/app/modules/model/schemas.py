"""模型中心出入参模型（Pydantic v2）。"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

# 接口类型：与参考系统下拉保持一致
Provider = Literal[
    "openai",
    "anthropic",
    "deepseek",
    "dashscope",
    "moonshot",
    "volcengine",
    "gemini",
    "xai",
    "minimax",
    "ollama",
]


def _check_name(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 100:
        raise ValueError("名称长度需为 1-100 位")
    return value


def _check_model_code(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 100:
        raise ValueError("模型代码长度需为 1-100 位")
    return value


def _check_base_url(value: str | None) -> str:
    """URL 选填；填写时必须是 http(s) 地址。"""
    value = (value or "").strip()
    if not value:
        return ""
    if not value.startswith(("http://", "https://")):
        raise ValueError("URL 需以 http:// 或 https:// 开头")
    if len(value) > 255:
        raise ValueError("URL 长度不能超过 255 位")
    return value


def _check_api_key(value: str | None) -> str:
    """Key 选填（本地模型可不填）；只做长度校验。"""
    value = (value or "").strip()
    if len(value) > 255:
        raise ValueError("Key 长度不能超过 255 位")
    return value


class ModelCreate(BaseModel):
    """新增模型入参：名称/接口类型/模型代码必填，URL 与 Key 选填。"""

    name: str = Field(..., description="展示名称")
    provider: Provider = Field(..., description="接口类型")
    model_code: str = Field(..., description="模型 ID")
    base_url: str = Field("", description="接口 base_url，留空用接口默认地址")
    api_key: str = Field("", description="接口 Key，选填")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("model_code")
    @classmethod
    def validate_model_code(cls, value: str) -> str:
        return _check_model_code(value)

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str:
        return _check_base_url(value)

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value: str | None) -> str:
        return _check_api_key(value)


class ModelUpdate(BaseModel):
    """编辑模型入参：Key 留空表示不修改。"""

    name: str = Field(..., description="展示名称")
    provider: Provider = Field(..., description="接口类型")
    model_code: str = Field(..., description="模型 ID")
    base_url: str = Field("", description="接口 base_url，留空用接口默认地址")
    api_key: str | None = Field(None, description="接口 Key，留空不修改")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("model_code")
    @classmethod
    def validate_model_code(cls, value: str) -> str:
        return _check_model_code(value)

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str:
        return _check_base_url(value)

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value: str | None) -> str | None:
        text = (value or "").strip()
        return _check_api_key(text) if text else None


class ModelOut(BaseModel):
    """模型出参：Key 只返回脱敏结果。"""

    id: int
    name: str
    provider: str
    model_code: str
    base_url: str
    key_masked: str
    is_default: bool
    created_at: str
    updated_at: str
