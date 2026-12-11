"""MCP 中心出入参模型。"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


def _check_name(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 100:
        raise ValueError("MCP 名称长度需为 1-100 位")
    return value


class McpCreate(BaseModel):
    """表单方式新增：名称作为配置文件名。"""

    project_id: int = Field(..., gt=0, description="所属项目 ID")
    name: str = Field(..., description="MCP 名称（配置文件名）")
    type: Literal["command", "http"] = Field(..., description="类型：command / http")
    target: str = Field(..., min_length=1, max_length=500, description="启动命令或服务地址")
    env: dict[str, str] = Field(default_factory=dict, description="环境变量 / 参数键值对")
    description: str = Field("", max_length=500, description="说明")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("target")
    @classmethod
    def validate_target(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("请填写启动命令或地址")
        return value


class McpUpdate(BaseModel):
    """详情页保存：按字段回写配置，名称变更时同步重命名配置文件。"""

    project_id: int = Field(..., gt=0, description="所属项目 ID")
    name: str = Field(..., description="MCP 名称（配置文件名）")
    type: Literal["command", "http"] = Field(..., description="类型：command / http")
    command: str = Field("", max_length=500, description="启动命令（command 类型）")
    args: list[str] = Field(default_factory=list, description="命令参数（command 类型）")
    url: str = Field("", max_length=500, description="服务地址（http 类型）")
    env: dict[str, str] = Field(default_factory=dict, description="环境变量 / 参数键值对")
    description: str = Field("", max_length=500, description="说明")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @model_validator(mode="after")
    def validate_target(self) -> "McpUpdate":
        """命令类型必须有 command，HTTP 类型必须有 url。"""
        if self.type == "command" and not self.command.strip():
            raise ValueError("请填写启动命令")
        if self.type == "http" and not self.url.strip():
            raise ValueError("请填写服务地址")
        return self


class McpJsonCreate(BaseModel):
    """JSON 方式新增：直接提交完整的 mcpServers 配置。"""

    project_id: int = Field(..., gt=0, description="所属项目 ID")
    content: str = Field(..., min_length=1, max_length=20000, description="JSON 文本")
