"""提示词中心 ORM 模型。"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AiPrompt(Base):
    """提示词表：维护常用系统提示词。"""

    __tablename__ = "ai_prompts"
    __table_args__ = {"comment": "提示词中心表"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), comment="提示词名称")
    content: Mapped[str] = mapped_column(Text, comment="提示词内容")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
