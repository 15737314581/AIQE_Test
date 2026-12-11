"""智能体中心出入参模型。"""

from pydantic import BaseModel, Field, field_validator


def _check_name(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 100:
        raise ValueError("智能体名称长度需为 1-100 位")
    return value


def _clean_refs(values: list[str]) -> list[str]:
    """绑定项去空、去重并保持顺序。"""
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in result:
            result.append(text)
    return result


class AgentBase(BaseModel):
    """智能体可编辑字段：基础信息 + 模型 / Skill / MCP 绑定。"""

    name: str = Field(..., description="智能体名称")
    system_prompt: str = Field("", max_length=20000, description="系统提示词")
    description: str = Field("", max_length=500, description="说明")
    model_id: int | None = Field(None, gt=0, description="绑定模型 ID")
    skills: list[str] = Field(default_factory=list, description="绑定的 Skill 目录名")
    mcp: list[str] = Field(default_factory=list, description="绑定的 MCP 名称")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("skills", "mcp")
    @classmethod
    def validate_refs(cls, value: list[str]) -> list[str]:
        return _clean_refs(value)


class AgentCreate(AgentBase):
    """新增智能体：在项目工作空间下创建独立目录并写入数据库。"""

    project_id: int = Field(..., gt=0, description="所属项目 ID")


class AgentUpdate(AgentBase):
    """保存智能体修改：基础字段与绑定关系整体写回。"""


class AgentCopy(BaseModel):
    """复制智能体到其他项目：入参为目标项目与复制后的名称。"""

    project_id: int = Field(..., gt=0, description="目标项目 ID")
    name: str = Field(..., description="复制后的智能体名称")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)
