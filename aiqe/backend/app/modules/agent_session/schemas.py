"""智能体会话出入参模型。"""

from pydantic import BaseModel, Field, field_validator


class SessionCreate(BaseModel):
    """新建会话入参：确定所属项目与智能体，cwd 由后端按智能体工作空间解析。"""

    project_id: int | None = Field(None, gt=0, description="所属项目 ID")
    agent_id: int | None = Field(None, gt=0, description="智能体 ID，空表示默认对话")
    session_type: str = Field("WEB界面分析", max_length=50, description="会话类型")
    title: str = Field("新会话", max_length=200, description="会话标题")

    @field_validator("session_type")
    @classmethod
    def validate_session_type(cls, value: str) -> str:
        text = (value or "").strip()
        return text or "WEB界面分析"

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        text = (value or "").strip()
        return text or "新会话"


class SessionStop(BaseModel):
    """停止/取消会话入参：停止原因选填。"""

    reason: str = Field("", max_length=200, description="停止原因")

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        return (value or "").strip()
