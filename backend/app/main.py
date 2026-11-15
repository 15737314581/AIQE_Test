"""FastAPI 应用入口：注册模块路由、中间件、异常处理与启动初始化。"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import SessionLocal, init_database
from app.core.exceptions import register_exception_handlers
from app.modules.auth.router import router as auth_router
from app.modules.user.router import router as user_router
from app.modules.user.seed import seed_users

# 模块路由注册表：新增业务模块时只在此追加一行
MODULE_ROUTERS = [auth_router, user_router]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时建库建表并写入演示数据。"""
    init_database()
    with SessionLocal() as db:
        seed_users(db)
    yield


app = FastAPI(
    title=settings.app_name,
    description="AIQE 测试管理平台后端服务：登录认证与用户管理",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

for module_router in MODULE_ROUTERS:
    app.include_router(module_router, prefix=settings.api_prefix)


@app.get("/", tags=["系统"], summary="服务信息")
def root():
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "docs": "/docs",
        "apiPrefix": settings.api_prefix,
    }
