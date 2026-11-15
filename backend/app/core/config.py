"""应用配置：统一从 backend/.env 读取，环境变量优先级高于 .env（测试用）。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend 目录（app/core/config.py 向上三级）
BASE_DIR = Path(__file__).resolve().parents[2]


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

    # 数据库
    db_host: str = "127.0.0.1"
    db_port: int = 3306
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

    @property
    def database_url(self) -> str:
        """业务库连接串。"""
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def server_url(self) -> str:
        """不带库名的连接串，用于自动建库。"""
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/?charset=utf8mb4"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
