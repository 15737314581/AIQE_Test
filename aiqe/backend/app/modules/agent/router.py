"""智能体中心接口：/api/v1/agents，配置存储于 agent_configs 表。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.agent import service
from app.modules.agent.schemas import AgentCopy, AgentCreate, AgentUpdate
from app.modules.user.models import User

router = APIRouter(prefix="/agents", tags=["智能体中心"])


@router.get("", summary="查询当前项目的智能体列表")
def list_agents(
    project_id: int = Query(..., gt=0, description="项目 ID"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_agents(db, project_id)
    return ok({"total": len(items), "items": items})


@router.post("", summary="新增智能体")
def create_agent(
    payload: AgentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.create_agent(db, payload), "智能体已创建")


@router.get("/{agent_id}", summary="查看智能体配置")
def get_agent(
    agent_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    agent = service.get_agent(db, agent_id)
    return ok(service.to_detail(db, agent))


@router.put("/{agent_id}", summary="保存智能体配置")
def update_agent(
    agent_id: int,
    payload: AgentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.update_agent(db, agent_id, payload), "智能体已保存")


@router.post("/{agent_id}/copy", summary="复制智能体到其他项目")
def copy_agent(
    agent_id: int,
    payload: AgentCopy,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(service.copy_agent(db, agent_id, payload), "智能体已复制")


@router.delete("/{agent_id}", summary="删除智能体")
def delete_agent(
    agent_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_agent(db, agent_id)
    return ok(None, "智能体已删除")
