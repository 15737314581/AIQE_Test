"""项目 ORM 模型。"""

from datetime import datetime

from sqlalchemy import Boolean, BigInteger, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Project(Base):
    """项目表：项目中心展示与当前项目切换的数据来源。"""

    __tablename__ = "projects"
    __table_args__ = {"comment": "项目表"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), index=True, comment="项目名称")
    description: Mapped[str] = mapped_column(Text, default="", comment="项目描述")
    workspace_path: Mapped[str] = mapped_column(
        String(200), default="", comment="工作空间目录"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, comment="是否启用（列表只展示启用项目）"
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否默认项目（禁止编辑与删除）"
    )
    # 软删除标记：删除只置位，不做物理删除
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True, comment="是否已删除"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
