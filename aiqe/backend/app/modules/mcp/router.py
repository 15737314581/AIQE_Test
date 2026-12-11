"""MCP 中心接口：/api/v1/mcps，读写项目工作空间下的 .aiqe/mcp。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.mcp import service
from app.modules.mcp.schemas import McpCreate, McpJsonCreate, McpUpdate
from app.modules.user.models import User

router = APIRouter(prefix="/mcps", tags=["MCP 中心"])


@router.get("", summary="查询当前项目的 MCP 列表")
def list_mcps(
    project_id: int = Query(..., gt=0, description="项目 ID"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_mcps(db, project_id)
    return ok({"total": len(items), "items": items})


@router.post("", summary="表单方式新增 MCP")
def create_mcp(
    payload: McpCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.create_mcp(db, payload), "MCP 已创建")


@router.post("/json", summary="JSON 方式新增 MCP")
def create_mcp_from_json(
    payload: McpJsonCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(
        service.create_mcp_from_json(db, payload.project_id, payload.content),
        "MCP 已创建",
    )


@router.get("/{name}", summary="查看 MCP 配置")
def get_mcp(
    name: str,
    project_id: int = Query(..., gt=0, description="项目 ID"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.get_mcp(db, project_id, name))


@router.put("/{name}", summary="保存 MCP 配置")
def update_mcp(
    name: str,
    payload: McpUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.update_mcp(db, payload.project_id, name, payload), "MCP 已保存")


@router.put("/{name}/json", summary="按 JSON 原文保存 MCP 配置")
def update_mcp_from_json(
    name: str,
    payload: McpJsonCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(
        service.update_mcp_from_json(db, payload.project_id, name, payload.content),
        "MCP 已保存",
    )


@router.delete("/{name}", summary="删除 MCP 配置")
def delete_mcp(
    name: str,
    project_id: int = Query(..., gt=0, description="项目 ID"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_mcp(db, project_id, name)
    return ok(None, "MCP 已删除")
