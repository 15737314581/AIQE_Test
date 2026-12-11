"""数据库：引擎、会话、ORM 基类与初始化（MySQL / PostgreSQL 双库兼容）。"""

import re
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# 库名会拼进 DDL，先做标识符白名单校验，避免注入
_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def check_identifier(name: str) -> str:
    """校验库名等标识符合法性，返回原值。"""
    if not _IDENTIFIER_PATTERN.match(name):
        raise ValueError(f"数据库名不合法：{name}")
    return name


def ensure_database() -> None:
    """确保业务库存在，首次启动自动创建。"""
    if settings.db_dialect_name == "postgresql":
        _ensure_postgresql_database()
        return

    server_engine = create_engine(settings.server_url, pool_pre_ping=True)
    try:
        with server_engine.connect() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{settings.db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci"
                )
            )
            conn.commit()
    finally:
        server_engine.dispose()


def _ensure_postgresql_database() -> None:
    """PostgreSQL 没有 CREATE DATABASE IF NOT EXISTS，先查 pg_database 再建库。"""
    name = check_identifier(settings.db_name)
    server_engine = create_engine(
        settings.server_url, isolation_level="AUTOCOMMIT", pool_pre_ping=True
    )
    try:
        with server_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
            ).first()
            if exists is None:
                # template0 保证新库统一为 UTF8 编码，不受集群模板库设置影响
                conn.execute(
                    text(f'CREATE DATABASE "{name}" ENCODING \'UTF8\' TEMPLATE template0')
                )
    finally:
        server_engine.dispose()


def init_database() -> None:
    """建库 + 建表。模型需先导入，metadata 才包含建表信息。"""
    ensure_database()
    import app.modules.agent.models  # noqa: F401  确保模型注册到 metadata
    import app.modules.agent_session.models  # noqa: F401  确保模型注册到 metadata
    import app.modules.model.models  # noqa: F401  确保模型注册到 metadata
    import app.modules.prompt.models  # noqa: F401  确保模型注册到 metadata
    import app.modules.project.models  # noqa: F401  确保模型注册到 metadata
    import app.modules.user.models  # noqa: F401  确保模型注册到 metadata

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """请求级数据库会话依赖。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
