"""FastAPI 应用入口：注册模块路由、中间件、异常处理与启动初始化。"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import SessionLocal, init_database
from app.core.exceptions import register_exception_handlers
from app.modules.auth.router import router as auth_router
from app.modules.agent.router import router as agent_router
from app.modules.agent_session.router import router as agent_session_router
from app.modules.chat.router import router as chat_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.dynfunc.router import router as dynfunc_router
from app.modules.env.router import router as env_router
from app.modules.flow.router import router as flow_router
from app.modules.knowledge.router import router as knowledge_router
from app.modules.model.router import router as model_router
from app.modules.plan.router import router as plan_router
from app.modules.project.router import router as project_router
from app.modules.prompt.router import router as prompt_router
from app.modules.project.seed import seed_projects
from app.modules.mcp.router import router as mcp_router
from app.modules.report.router import router as report_router
from app.modules.skill.router import router as skill_router
from app.modules.testcase.router import router as testcase_router
from app.modules.user.router import router as user_router
from app.modules.user.seed import seed_users

# 模块路由注册表：新增业务模块时只在此追加一行
MODULE_ROUTERS = [
    auth_router,
    user_router,
    project_router,
    dashboard_router,
    env_router,
    dynfunc_router,
    flow_router,
    knowledge_router,
    plan_router,
    report_router,
    testcase_router,
    model_router,
    prompt_router,
    skill_router,
    mcp_router,
    agent_router,
    agent_session_router,
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时建库建表并写入演示数据。"""
    init_database()
    with SessionLocal() as db:
        seed_users(db)
        seed_projects(db)
    yield


app = FastAPI(
    title=settings.app_name,
    description="AIQE 测试管理平台后端服务：登录认证、用户管理与项目管理",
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

# Agent 对话接口按约定对外暴露为 POST /api/chat；
# 同时保留 /api/v1/chat 别名，方便前端沿用统一前缀调用
app.include_router(chat_router, prefix="/api")
app.include_router(chat_router, prefix=settings.api_prefix, include_in_schema=False)


@app.get("/", tags=["系统"], summary="服务信息")
def root():
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "docs": "/docs",
        "apiPrefix": settings.api_prefix,
    }
