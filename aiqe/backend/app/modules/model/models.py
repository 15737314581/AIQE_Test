"""模型中心 ORM 模型。"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AiModel(Base):
    """模型配置表：一个平台内最多一条默认模型。"""

    __tablename__ = "ai_models"
    __table_args__ = {"comment": "模型中心配置表"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), comment="展示名称，如 GPT-4")
    provider: Mapped[str] = mapped_column(String(32), comment="接口类型，如 openai")
    model_code: Mapped[str] = mapped_column(String(128), comment="实际调用的模型 ID")
    base_url: Mapped[str] = mapped_column(String(255), comment="接口 base_url")
    api_key: Mapped[str] = mapped_column(String(255), comment="接口密钥（不对外返回）")
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否默认模型（全局唯一）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
