"""动态函数出入参模型（Pydantic v2）。"""

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator

# 函数代码仅允许英文字母、数字、下划线，直接作为文件名
FUNCTION_CODE_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")
# 参数代码需要是合法的 Python 标识符，才能自动注入执行入口
PARAM_CODE_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# 输出标识允许点号，便于表达嵌套字段
OUTPUT_KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")

PARAM_TYPES = {"string", "integer", "number", "boolean", "array", "object"}
OUTPUT_TYPES = PARAM_TYPES | {"any"}

FUNCTION_CODE_MAX = 64
TYPE_NAME_MAX = 50
NAME_MAX = 50
DESC_MAX = 500
BODY_MAX = 100_000
PARAM_MAX = 50
OUTPUT_MAX = 50
DEFAULT_MAX = 2000
PARAM_DESC_MAX = 200


def _check_function_code(value: str) -> str:
    """函数代码必填，仅允许英文字母、数字、下划线。"""
    value = (value or "").strip()
    if not value:
        raise ValueError("函数代码不能为空")
    if len(value) > FUNCTION_CODE_MAX:
        raise ValueError(f"函数代码长度不能超过 {FUNCTION_CODE_MAX} 位")
    if not FUNCTION_CODE_PATTERN.match(value):
        raise ValueError("函数代码仅允许英文字母、数字、下划线，将作为文件名")
    return value


def _check_type_name(value: str) -> str:
    """函数类型作为文件夹名，禁止路径分隔符与隐藏目录写法。"""
    value = (value or "").strip()
    if not 1 <= len(value) <= TYPE_NAME_MAX:
        raise ValueError(f"函数类型名称长度需为 1-{TYPE_NAME_MAX} 位")
    if value in {".", ".."} or value.startswith("."):
        raise ValueError("函数类型名称不能以点号开头")
    if "/" in value or "\\" in value:
        raise ValueError("函数类型名称不能包含路径分隔符")
    if any(ord(char) < 32 for char in value):
        raise ValueError("函数类型名称不能包含控制字符")
    return value


def _check_name(value: str, label: str = "函数名称") -> str:
    value = (value or "").strip()
    if not 1 <= len(value) <= NAME_MAX:
        raise ValueError(f"{label}长度需为 1-{NAME_MAX} 位")
    return value


def _check_description(value: str | None) -> str:
    value = (value or "").strip()
    if len(value) > DESC_MAX:
        raise ValueError(f"函数说明长度不能超过 {DESC_MAX} 位")
    return value


def _check_body(value: str | None) -> str:
    value = value or ""
    if not value.strip():
        raise ValueError("代码体不能为空")
    if len(value) > BODY_MAX:
        raise ValueError(f"代码体长度不能超过 {BODY_MAX} 位")
    return value


def _check_param_type(value: str | None) -> str:
    value = (value or "string").strip().lower() or "string"
    if value not in PARAM_TYPES:
        raise ValueError(f"参数类型仅支持：{'、'.join(sorted(PARAM_TYPES))}")
    return value


def _check_output_type(value: str | None) -> str:
    value = (value or "any").strip().lower() or "any"
    if value not in OUTPUT_TYPES:
        raise ValueError(f"输出类型仅支持：{'、'.join(sorted(OUTPUT_TYPES))}")
    return value


class FunctionParam(BaseModel):
    """函数输入参数。"""

    code: str = Field(..., description="参数代码（合法 Python 标识符）")
    name: str = Field("", description="参数名称")
    type: str = Field("string", description="参数类型")
    required: bool = Field(False, description="是否必填")
    default: str = Field("", description="默认值")
    description: str = Field("", description="参数说明")
    test_value: str = Field("", description="测试值")

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        value = (value or "").strip()
        if not value:
            raise ValueError("参数代码不能为空")
        if not PARAM_CODE_PATTERN.match(value):
            raise ValueError("参数代码需为合法标识符，仅允许字母、数字、下划线且不能以数字开头")
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str:
        value = (value or "").strip()
        if len(value) > NAME_MAX:
            raise ValueError(f"参数名称长度不能超过 {NAME_MAX} 位")
        return value

    @field_validator("type")
    @classmethod
    def validate_type(cls, value: str | None) -> str:
        return _check_param_type(value)

    @field_validator("default", "test_value")
    @classmethod
    def validate_value(cls, value: str | None) -> str:
        value = "" if value is None else str(value)
        if len(value) > DEFAULT_MAX:
            raise ValueError(f"参数值长度不能超过 {DEFAULT_MAX} 位")
        return value

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        value = (value or "").strip()
        if len(value) > PARAM_DESC_MAX:
            raise ValueError(f"参数说明长度不能超过 {PARAM_DESC_MAX} 位")
        return value


class OutputField(BaseModel):
    """函数输出声明。"""

    key: str = Field(..., description="输出标识")
    name: str = Field("", description="输出名称")
    type: str = Field("any", description="输出类型")
    description: str = Field("", description="输出说明")

    @field_validator("key")
    @classmethod
    def validate_key(cls, value: str) -> str:
        value = (value or "").strip()
        if not value:
            raise ValueError("输出标识不能为空")
        if not OUTPUT_KEY_PATTERN.match(value):
            raise ValueError("输出标识需以字母或下划线开头，仅允许字母、数字、下划线与点号")
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str:
        value = (value or "").strip()
        if len(value) > NAME_MAX:
            raise ValueError(f"输出名称长度不能超过 {NAME_MAX} 位")
        return value

    @field_validator("type")
    @classmethod
    def validate_type(cls, value: str | None) -> str:
        return _check_output_type(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        value = (value or "").strip()
        if len(value) > PARAM_DESC_MAX:
            raise ValueError(f"输出说明长度不能超过 {PARAM_DESC_MAX} 位")
        return value


class FunctionPayload(BaseModel):
    """新增/更新函数的公共字段，code 由路径或新增入参提供。"""

    type: str = Field(..., description="函数类型（文件夹名）")
    name: str = Field(..., description="函数名称")
    description: str = Field("", description="函数说明")
    enabled: bool = Field(True, description="是否启用")
    params: list[FunctionParam] = Field(default_factory=list, description="输入参数列表")
    outputs: list[OutputField] = Field(default_factory=list, description="输出声明列表")
    body: str = Field(..., description="代码体")

    @field_validator("type")
    @classmethod
    def validate_type(cls, value: str) -> str:
        return _check_type_name(value)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)

    @field_validator("body")
    @classmethod
    def validate_body(cls, value: str | None) -> str:
        return _check_body(value)

    @field_validator("params")
    @classmethod
    def validate_params(cls, value: list[FunctionParam]) -> list[FunctionParam]:
        if len(value) > PARAM_MAX:
            raise ValueError(f"单次最多配置 {PARAM_MAX} 个输入参数")
        codes = [item.code for item in value]
        if len(codes) != len(set(codes)):
            raise ValueError("输入参数代码不能重复")
        return value

    @field_validator("outputs")
    @classmethod
    def validate_outputs(cls, value: list[OutputField]) -> list[OutputField]:
        if len(value) > OUTPUT_MAX:
            raise ValueError(f"单次最多配置 {OUTPUT_MAX} 个输出声明")
        keys = [item.key for item in value]
        if len(keys) != len(set(keys)):
            raise ValueError("输出标识不能重复")
        return value


class FunctionCreate(FunctionPayload):
    """新增函数入参。"""

    code: str = Field(..., description="函数代码（文件名）")

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        return _check_function_code(value)


class FunctionUpdate(FunctionPayload):
    """更新函数入参：函数代码作为路径参数，不支持修改。"""


class FunctionTypePayload(BaseModel):
    """新增/重命名函数类型入参。"""

    name: str = Field(..., description="类型名称")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_type_name(value)


class FunctionTypeOut(BaseModel):
    """函数类型出参。"""

    name: str
    count: int = 0


class FunctionListItem(BaseModel):
    """函数列表项：不返回代码体，减少传输量。"""

    code: str
    type: str
    name: str
    description: str
    enabled: bool
    param_count: int = 0
    output_count: int = 0
    updated_at: int = 0


class FunctionDetail(FunctionListItem):
    """函数详情：包含参数、输出与代码体。"""

    params: list[FunctionParam] = Field(default_factory=list)
    outputs: list[OutputField] = Field(default_factory=list)
    body: str = ""


class FunctionRunIn(BaseModel):
    """函数测试执行入参。"""

    env_key: str | None = Field(None, description="测试环境 Key，为空时上下文为空")
    params: dict = Field(default_factory=dict, description="输入参数")


class FunctionRunOut(BaseModel):
    """函数测试执行出参。"""

    result: Any = None
    env_context: dict[str, str] = Field(default_factory=dict)
    duration_ms: int = 0
    stdout: str = Field('', description='函数打印的标准输出')
    stderr: str = Field('', description='函数打印的错误输出')
