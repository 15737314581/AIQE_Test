"""自动化流程编排出入参模型（Pydantic v2）。"""

from typing import Any

from pydantic import BaseModel, Field, field_validator

NAME_MAX = 200
DESC_MAX = 5000
PRIORITIES = {"high", "medium", "low"}


def _check_name(value: str | None) -> str:
    """编排名称必填，长度 1-200。"""
    value = (value or "").strip()
    if not 1 <= len(value) <= NAME_MAX:
        raise ValueError(f"编排名称长度需为 1-{NAME_MAX} 位")
    return value


def _check_description(value: str | None) -> str:
    """说明选填，最长 5000。"""
    value = (value or "").strip()
    if len(value) > DESC_MAX:
        raise ValueError(f"编排说明长度不能超过 {DESC_MAX} 位")
    return value


def _check_priority(value: str | None) -> str:
    """用例等级仅允许 high / medium / low。"""
    value = (value or "medium").strip().lower()
    if value not in PRIORITIES:
        raise ValueError("用例等级仅支持 high / medium / low")
    return value


class FlowCreate(BaseModel):
    """新增编排入参：编排 ID 由后端生成。"""

    name: str = Field(..., description="编排名称")
    description: str = Field("", description="编排说明")
    priority: str = Field("medium", description="用例等级 high / medium / low")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: str | None) -> str:
        return _check_priority(value)


class FlowUpdate(BaseModel):
    """编辑编排入参：整体写回名称、说明、用例等级与节点列表。"""

    name: str = Field(..., description="编排名称")
    description: str = Field("", description="编排说明")
    priority: str | None = Field(None, description="用例等级，不传则保留原值")
    case_flows: list[Any] | None = Field(None, description="节点列表，不传则保留原值")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, value: str | None) -> str | None:
        return None if value is None else _check_priority(value)


class FlowListItem(BaseModel):
    """编排列表项：节点列表不返回，只返回节点数。"""

    id: str
    name: str
    description: str = ""
    priority: str = "medium"
    tags: list[str] = Field(default_factory=list)
    node_count: int = 0
    updated_at: str = ""
    file_name: str = ""


class FlowDetail(FlowListItem):
    """编排详情：包含节点列表。"""

    case_flows: list[Any] = Field(default_factory=list)
