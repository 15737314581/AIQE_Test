"""智能体中心 ORM 模型。"""

from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AgentConfig(Base):
    """智能体配置表：一个项目下名称唯一，工作空间落在 .aiqe/agents/agent_*。"""

    __tablename__ = "agent_configs"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_agent_project_name"),
        {"comment": "智能体配置表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), comment="智能体名称")
    description: Mapped[str] = mapped_column(Text, default="", comment="说明")
    system_prompt: Mapped[str] = mapped_column(Text, default="", comment="系统提示词")
    model: Mapped[str | None] = mapped_column(
        String(100), nullable=True, default=None, comment="绑定模型（后续步骤写入）"
    )
    skills: Mapped[list] = mapped_column(JSON, default=list, comment="Skill 数据")
    mcp: Mapped[list] = mapped_column(JSON, default=list, comment="MCP 数据")
    workspace_path: Mapped[str] = mapped_column(
        String(300), default="", comment="相对项目工作空间的目录，如 .aiqe/agents/agent_20260101120000"
    )
    project_id: Mapped[int] = mapped_column(
        BigInteger, index=True, comment="所属项目 ID"
    )
    enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, comment="是否启用"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
