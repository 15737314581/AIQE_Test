"""对话接口出入参。"""

from pydantic import BaseModel, Field, field_validator


class ChatIn(BaseModel):
    """对话入参：一句话提问 + 可选会话与项目绑定。"""

    message: str = Field(..., max_length=4000, description="用户输入的一句话")
    session_id: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9_-]{8,64}$",
        description="会话标识，相同标识共享上下文（推荐 UUID）",
    )
    project_id: int | None = Field(
        default=None, gt=0, description="绑定的项目 ID，用于挂载工作区工具"
    )
    workspace: str | None = Field(
        default=None,
        max_length=512,
        description="当前项目工作区路径，作为本次对话的工作区上下文",
    )
    model_id: int | None = Field(
        default=None, gt=0, description="模型中心里的模型 ID，不传则使用默认模型"
    )
    agent_id: int | None = Field(
        default=None,
        gt=0,
        description="智能体 ID，传入后使用该智能体绑定的模型、提示词、Skill 与 MCP",
    )

    @field_validator("workspace")
    @classmethod
    def _check_workspace(cls, value: str | None) -> str | None:
        """去掉首尾空白，空串视为未传。"""
        text = (value or "").strip()
        return text or None

    @field_validator("message")
    @classmethod
    def _check_message(cls, value: str) -> str:
        """去掉首尾空白，空白内容视为未填写。"""
        text = value.strip()
        if not text:
            raise ValueError("对话内容不能为空")
        return text
