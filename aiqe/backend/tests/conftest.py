"""测试夹具：使用独立测试库 aiqe_project_test，避免污染业务库。"""

import os
import tempfile

# engine 在导入应用时创建，因此必须先切换库名（与 .env 中 TEST_DB_NAME 保持一致）
os.environ["DB_NAME"] = "aiqe_project_test"
# 工作空间落到临时目录，避免测试在仓库里创建项目目录
os.environ["WORKSPACE_ROOT"] = os.path.join(
    tempfile.mkdtemp(prefix="aiqe-workspace-"), "workspace"
)
# 会话状态也落到临时目录，避免污染本地 data 目录
os.environ["CHAT_SESSION_DIR"] = os.path.join(
    tempfile.mkdtemp(prefix="aiqe-chat-"), "sessions"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, delete, text  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import Base, SessionLocal, engine, init_database  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.agent.models import AgentConfig  # noqa: E402
from app.modules.agent_session.models import AgentSession  # noqa: E402
from app.modules.model.models import AiModel  # noqa: E402
from app.modules.project.models import Project  # noqa: E402
from app.modules.project.seed import seed_projects  # noqa: E402
from app.modules.user.models import User  # noqa: E402
from app.modules.user.seed import seed_users  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    """建库建表并写入种子数据；测试结束后删表删库。"""
    assert settings.db_name == "aiqe_project_test", "测试必须使用独立测试库"
    init_database()
    with SessionLocal() as db:
        seed_users(db)
        seed_projects(db)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()

    if settings.db_dialect_name == "postgresql":
        # PostgreSQL 删库需避开残留连接，用维护库 + WITH (FORCE)（PG 13+）
        server_engine = create_engine(settings.server_url, isolation_level="AUTOCOMMIT")
        with server_engine.connect() as conn:
            conn.execute(
                text(f'DROP DATABASE IF EXISTS "{settings.db_name}" WITH (FORCE)')
            )
    else:
        server_engine = create_engine(settings.server_url)
        with server_engine.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS `{settings.db_name}`"))
            conn.commit()
    server_engine.dispose()


@pytest.fixture(autouse=True)
def reset_data(database):
    """每个用例前重置用户、项目、智能体与模型表，保证用例互不影响。"""
    with SessionLocal() as db:
        db.execute(delete(AgentSession))
        db.execute(delete(AgentConfig))
        db.execute(delete(AiModel))
        db.execute(delete(Project))
        db.execute(delete(User))
        db.commit()
        seed_users(db)
        seed_projects(db)
    yield


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def login_user(client):
    """返回登录调用函数，默认 admin/123456。"""

    def _login(username: str = "admin", password: str = "123456"):
        return client.post("/api/v1/auth/login", json={"username": username, "password": password})

    return _login


@pytest.fixture()
def auth_headers(login_user):
    """管理员登录后的鉴权头。"""
    token = login_user().json()["data"]["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def find_user(client, auth_headers):
    """按账号精确查找用户（返回列表项 dict）。"""

    def _find(username: str) -> dict:
        response = client.get(
            "/api/v1/users",
            params={"keyword": username, "size": 100},
            headers=auth_headers,
        )
        items = response.json()["data"]["items"]
        return next(item for item in items if item["username"] == username)

    return _find
