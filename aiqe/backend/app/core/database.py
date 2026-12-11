"""数据库：引擎、会话、ORM 基类与初始化。"""

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def ensure_database() -> None:
    """确保业务库存在，首次启动自动创建。"""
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
