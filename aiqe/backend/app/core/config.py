"""应用配置：统一从 aiqe/backend/.env 读取，环境变量优先级高于 .env（测试用）。"""

import json
import logging
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend 目录（app/core/config.py 向上三级）
BASE_DIR = Path(__file__).resolve().parents[2]
logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """项目级配置项。"""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AIQE 测试管理平台 API"
    api_prefix: str = "/api/v1"
    debug: bool = True

    # 数据库：DB_DIALECT 切换 mysql / postgresql，两套库共用同一份连接参数
    db_dialect: str = "mysql"
    db_host: str = "127.0.0.1"
    # 留空时按方言取默认端口（mysql 3306 / postgresql 5432）
    db_port: int | None = None
    db_user: str = "root"
    db_password: str = "root"
    db_name: str = "aiqe_project"

    # 认证
    jwt_secret: str = "aiqe-demo-secret-change-me-please-2026"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # 跨域与测试库
    cors_origins: str = "http://localhost:5175,http://127.0.0.1:5175"
    test_db_name: str = "aiqe_project_test"

    # 工作空间：为空时使用 ~/.huace_data/workspace
    workspace_root: str = ""
    # 预置目录结构配置文件，相对 backend 目录
    workspace_template_file: str = "config/workspace_template.json"
    # 测试计划执行器命令，需在 PATH 中或填写绝对路径
    test_runner_bin: str = "huace-test-runner"

    # Agent 对话模型：第一步只内置 DashScope 默认模型，模型配置页后续再做
    ai_chat_model: str = "qwen-plus"
    dashscope_api_key: str = ""
    # 对话会话状态目录，相对路径以 backend 目录为基准
    chat_session_dir: str = "data/chat_sessions"

    @property
    def chat_session_path(self) -> Path:
        """会话状态落盘目录（绝对路径）。"""
        path = Path(self.chat_session_dir).expanduser()
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def workspace_root_path(self) -> Path:
        """默认工作空间根目录，用于生成缺省项目目录。"""
        if self.workspace_root.strip():
            return Path(self.workspace_root).expanduser().resolve()
        return Path.home() / ".huace_data" / "workspace"

    @property
    def workspace_template_path(self) -> Path:
        return BASE_DIR / self.workspace_template_file

    @property
    def workspace_default_dirs(self) -> tuple[str, ...]:
        """读取预置目录模板，目录增删只需修改 JSON 配置文件。"""
        try:
            data = json.loads(self.workspace_template_path.read_text(encoding="utf-8"))
        except OSError as exc:
            logger.warning("工作空间目录模板读取失败：%s", exc)
            return ()
        except json.JSONDecodeError as exc:
            logger.warning("工作空间目录模板格式错误：%s", exc)
            return ()

        directories = data.get("directories", [])
        if not isinstance(directories, list):
            logger.warning("工作空间目录模板 directories 需为数组")
            return ()
        return tuple(str(item).strip() for item in directories if str(item).strip())

    @property
    def db_dialect_name(self) -> str:
        """归一化后的数据库方言，仅支持 mysql / postgresql。"""
        name = self.db_dialect.strip().lower()
        aliases = {"mysql": "mysql", "postgresql": "postgresql", "postgres": "postgresql"}
        if name not in aliases:
            raise ValueError(f"DB_DIALECT 仅支持 mysql / postgresql，当前为：{self.db_dialect}")
        return aliases[name]

    @property
    def db_port_resolved(self) -> int:
        """实际连接端口：显式配置优先，否则按方言取默认。"""
        if self.db_port is not None:
            return self.db_port
        return 5432 if self.db_dialect_name == "postgresql" else 3306

    @property
    def database_url(self) -> str:
        """业务库连接串。"""
        if self.db_dialect_name == "postgresql":
            return (
                f"postgresql+psycopg://{self.db_user}:{self.db_password}"
                f"@{self.db_host}:{self.db_port_resolved}/{self.db_name}"
            )
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port_resolved}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def server_url(self) -> str:
        """不连业务库的连接串，用于自动建库/删库。"""
        if self.db_dialect_name == "postgresql":
            # PostgreSQL 必须连到一个已存在的库，统一用内置 postgres 维护库
            return (
                f"postgresql+psycopg://{self.db_user}:{self.db_password}"
                f"@{self.db_host}:{self.db_port_resolved}/postgres"
            )
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port_resolved}/?charset=utf8mb4"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
