"""用户 ORM 模型。"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class User(Base):
    """系统用户表：登录认证与用户管理共用。"""

    __tablename__ = "users"
    __table_args__ = {"comment": "系统用户表"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, comment="登录账号"
    )
    nickname: Mapped[str] = mapped_column(String(32), comment="姓名/显示名")
    phone: Mapped[str] = mapped_column(
        String(20), unique=True, index=True, comment="手机号"
    )
    password_hash: Mapped[str] = mapped_column(String(128), comment="bcrypt 密码哈希")
    role: Mapped[str] = mapped_column(String(16), default="tester", comment="角色")
    status: Mapped[str] = mapped_column(String(16), default="active", comment="状态")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间"
    )
