"""测试环境与环境变量出入参模型（Pydantic v2）。"""

import re

from pydantic import BaseModel, Field, field_validator

# 环境标识仅允许英文字母，直接作为工作空间下的文件夹名
ENV_KEY_PATTERN = re.compile(r"^[A-Za-z]+$")
# 变量 Key 允许字母开头，可含数字、下划线、点与短横线
VAR_KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")

ENV_KEY_MAX = 50
NAME_MAX = 50
DESC_MAX = 500
VAR_KEY_MAX = 100
VAR_VALUE_MAX = 5000
BATCH_MAX = 200


def _check_env_key(value: str) -> str:
    """环境标识必填且仅允许英文字母。"""
    value = (value or "").strip()
    if not value:
        raise ValueError("环境标识不能为空")
    if len(value) > ENV_KEY_MAX:
        raise ValueError(f"环境标识长度不能超过 {ENV_KEY_MAX} 位")
    if not ENV_KEY_PATTERN.match(value):
        raise ValueError("环境标识仅允许英文字母，将作为文件夹名")
    return value


def _check_name(value: str) -> str:
    """环境名称必填，去除首尾空白后校验长度。"""
    value = (value or "").strip()
    if not 1 <= len(value) <= NAME_MAX:
        raise ValueError(f"环境名称长度需为 1-{NAME_MAX} 位")
    return value


def _check_description(value: str | None) -> str:
    value = (value or "").strip()
    if len(value) > DESC_MAX:
        raise ValueError(f"用途说明长度不能超过 {DESC_MAX} 位")
    return value


def _check_var_key(value: str) -> str:
    """变量 Key 必填，禁止路径分隔符与空白。"""
    value = (value or "").strip()
    if not value:
        raise ValueError("变量 Key 不能为空")
    if len(value) > VAR_KEY_MAX:
        raise ValueError(f"变量 Key 长度不能超过 {VAR_KEY_MAX} 位")
    if not VAR_KEY_PATTERN.match(value):
        raise ValueError("变量 Key 需以字母或下划线开头，仅允许字母、数字、下划线、点与短横线")
    return value


def _check_var_value(value: str | None) -> str:
    value = "" if value is None else str(value)
    if len(value) > VAR_VALUE_MAX:
        raise ValueError(f"变量值长度不能超过 {VAR_VALUE_MAX} 位")
    return value


class EnvCreate(BaseModel):
    """新增环境入参：Key 作为文件夹名且项目内唯一。"""

    key: str = Field(..., description="环境标识（仅英文字母）")
    name: str = Field(..., description="环境名称")
    description: str = Field("", description="用途说明")

    @field_validator("key")
    @classmethod
    def validate_key(cls, value: str) -> str:
        return _check_env_key(value)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)


class EnvUpdate(BaseModel):
    """更新环境入参：Key 不可修改，enabled 为空表示不调整启用状态。"""

    name: str = Field(..., description="环境名称")
    description: str = Field("", description="用途说明")
    enabled: bool | None = Field(None, description="是否启用")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)


class EnvOut(BaseModel):
    """环境出参。"""

    key: str
    name: str
    description: str
    enabled: bool
    is_default: bool
    variable_count: int = 0


class VariableCreate(BaseModel):
    """新增变量入参：新增后会自动同步 Key 到项目其他环境（值留空）。"""

    key: str = Field(..., description="变量 Key")
    description: str = Field("", description="变量说明")
    value: str = Field("", description="变量值")

    @field_validator("key")
    @classmethod
    def validate_key(cls, value: str) -> str:
        return _check_var_key(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)

    @field_validator("value")
    @classmethod
    def validate_value(cls, value: str | None) -> str:
        return _check_var_value(value)


class VariableUpdate(BaseModel):
    """更新变量入参：说明同步到其他环境，值只改当前环境。"""

    description: str = Field("", description="变量说明")
    value: str = Field("", description="变量值")

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)

    @field_validator("value")
    @classmethod
    def validate_value(cls, value: str | None) -> str:
        return _check_var_value(value)


class VariableOut(BaseModel):
    """变量出参。"""

    key: str
    description: str
    value: str


class VariableBatchIn(BaseModel):
    """批量新增变量入参。"""

    variables: list[VariableCreate] = Field(..., description="变量列表")

    @field_validator("variables")
    @classmethod
    def validate_variables(cls, value: list[VariableCreate]) -> list[VariableCreate]:
        if not value:
            raise ValueError("请至少填写一个变量")
        if len(value) > BATCH_MAX:
            raise ValueError(f"单次最多新增 {BATCH_MAX} 个变量")
        keys = [item.key for item in value]
        if len(keys) != len(set(keys)):
            raise ValueError("批量新增的变量 Key 不能重复")
        return value


class EnvContextOut(BaseModel):
    """环境变量上下文：供用例执行时注入。"""

    env_key: str
    context: dict[str, str] = {}
