"""Skill 中心出入参模型。"""

from pydantic import BaseModel, Field, field_validator


def _check_name(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 64:
        raise ValueError("Skill 名称长度需为 1-64 位")
    return value


class SkillCreate(BaseModel):
    """新增 Skill：名称作为目录名，内容写入 SKILL.md 正文。"""

    project_id: int = Field(..., gt=0, description="所属项目 ID")
    name: str = Field(..., description="Skill 名称（目录名）")
    description: str = Field("", max_length=500, description="Skill 说明")
    content: str = Field("", max_length=20000, description="Markdown 正文")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)


class SkillUpdate(BaseModel):
    """编辑 Skill：更新 SKILL.md 正文，可选同时更新描述，名称（目录名）不可改。"""

    project_id: int = Field(..., gt=0, description="所属项目 ID")
    content: str = Field("", max_length=20000, description="Markdown 正文")
    description: str | None = Field(None, max_length=500, description="说明，不传则保留原值")


class SkillOut(BaseModel):
    """列表/详情出参。"""

    name: str
    description: str
    updated_at: str
    content: str = ""
