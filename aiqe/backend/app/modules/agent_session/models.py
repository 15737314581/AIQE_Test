"""智能体会话 ORM 模型。"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AgentSession(Base):
    """对话页会话表：创建时即确定智能体与工作空间目录，后续对话复用。"""

    __tablename__ = "agent_sessions"
    __table_args__ = {"comment": "智能体会话表"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    agent_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True, index=True, comment="关联智能体 ID，空表示默认对话"
    )
    project_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True, index=True, comment="所属项目 ID"
    )
    session_type: Mapped[str] = mapped_column(
        String(50), default="WEB界面分析", comment="会话类型，如 WEB界面分析"
    )
    title: Mapped[str] = mapped_column(String(200), default="新会话", comment="会话标题")
    acp_session_id: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, comment="AgentScope 会话标识"
    )
    cwd: Mapped[str] = mapped_column(
        String(500), default="", comment="会话工作空间目录，如 .aiqe/agents/agent_20261026222419"
    )
    status: Mapped[str] = mapped_column(
        String(20), default="running", comment="会话状态：running / stopped"
    )
    stop_reason: Mapped[str | None] = mapped_column(
        String(200), nullable=True, default=None, comment="停止原因"
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, default=None, comment="取消时间"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
