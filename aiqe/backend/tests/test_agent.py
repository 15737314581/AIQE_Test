"""智能体中心接口测试：agent_configs 数据库记录 + .aiqe/agents/agent_* 工作空间。"""

import re
import shutil
from pathlib import Path

from sqlalchemy import select

from app.core.database import SessionLocal
from app.modules.agent.models import AgentConfig


def _project(client, auth_headers) -> dict:
    return client.get("/api/v1/projects", headers=auth_headers).json()["data"][0]


def _agents_root(project: dict) -> Path:
    return Path(project["workspace_path"]) / ".aiqe" / "agents"


def _reset_agent_dirs(project: dict) -> None:
    shutil.rmtree(_agents_root(project), ignore_errors=True)


def _db_agent(agent_id: int) -> AgentConfig | None:
    with SessionLocal() as db:
        return db.scalar(select(AgentConfig).where(AgentConfig.id == agent_id))


def test_agent_list_empty(client, auth_headers):
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    data = client.get(
        "/api/v1/agents", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert data == {"total": 0, "items": []}


def test_agent_create_writes_record_and_dir(client, auth_headers):
    """新增后数据库有记录、工作空间目录真实创建，模型 / Skill / MCP 为空。"""
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    payload = {
        "project_id": project["id"],
        "name": "需求分析助手",
        "system_prompt": "你是一名资深测试分析师。",
        "description": "负责拆解测试需求",
    }
    response = client.post("/api/v1/agents", json=payload, headers=auth_headers)
    assert response.status_code == 200
    item = response.json()["data"]
    assert item["name"] == "需求分析助手"
    assert item["description"] == "负责拆解测试需求"
    assert item["model"] == ""
    assert item["skill_count"] == 0
    assert item["mcp_count"] == 0
    assert item["enabled"] is True
    assert re.fullmatch(r"\.aiqe/agents/agent_\d{14}", item["workspace_path"])

    workspace_dir = Path(project["workspace_path"]) / item["workspace_path"]
    assert workspace_dir.is_dir()

    record = _db_agent(item["id"])
    assert record is not None
    assert record.system_prompt == "你是一名资深测试分析师。"
    assert record.skills == []
    assert record.mcp == []
    assert record.model is None
    assert record.enabled is True
    assert record.workspace_path == item["workspace_path"]
    assert record.created_at is not None

    listed = client.get(
        "/api/v1/agents", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == item["id"]

    detail = client.get(f"/api/v1/agents/{item['id']}", headers=auth_headers).json()["data"]
    assert detail["workspace_path"] == item["workspace_path"]
    assert detail["system_prompt"] == "你是一名资深测试分析师。"


def test_agent_update_changes_record(client, auth_headers):
    """编辑更新名称、提示词与说明，工作空间目录保持不变。"""
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    created = client.post(
        "/api/v1/agents",
        json={
            "project_id": project["id"],
            "name": "编辑前",
            "system_prompt": "旧提示词",
            "description": "旧说明",
        },
        headers=auth_headers,
    ).json()["data"]

    response = client.put(
        f"/api/v1/agents/{created['id']}",
        json={"name": "编辑后", "system_prompt": "新提示词", "description": "新说明"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    item = response.json()["data"]
    assert item["name"] == "编辑后"
    assert item["workspace_path"] == created["workspace_path"]

    record = _db_agent(created["id"])
    assert record.name == "编辑后"
    assert record.system_prompt == "新提示词"
    assert record.description == "新说明"
    assert (Path(project["workspace_path"]) / created["workspace_path"]).is_dir()


def _create_model(client, auth_headers, name: str) -> dict:
    return client.post(
        "/api/v1/models",
        json={
            "name": name,
            "provider": "openai",
            "model_code": "gpt-4o",
            "base_url": "https://api.openai.com/v1",
            "api_key": "sk-abcdefghijklmnop",
        },
        headers=auth_headers,
    ).json()["data"]


def test_agent_bind_model_skills_mcp(client, auth_headers):
    """保存模型 / Skill / MCP 绑定，详情回显、列表展示模型名与绑定数量。"""
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    model = _create_model(client, auth_headers, "语言模型")

    payload = {
        "project_id": project["id"],
        "name": "接口智能体",
        "system_prompt": "你是接口测试专家",
        "description": "负责接口测试",
        "model_id": model["id"],
        "skills": ["skill-a", "skill-b", "skill-a"],
        "mcp": ["server-a"],
    }
    response = client.post("/api/v1/agents", json=payload, headers=auth_headers)
    assert response.status_code == 200
    item = response.json()["data"]
    assert item["model"] == "语言模型"
    assert item["model_id"] == model["id"]
    assert item["skill_count"] == 2
    assert item["mcp_count"] == 1

    detail = client.get(f"/api/v1/agents/{item['id']}", headers=auth_headers).json()["data"]
    assert detail["skills"] == ["skill-a", "skill-b"]
    assert detail["mcp"] == ["server-a"]
    assert detail["model_id"] == model["id"]
    assert detail["model"] == "语言模型"

    record = _db_agent(item["id"])
    assert record.model == str(model["id"])
    assert record.skills == ["skill-a", "skill-b"]
    assert record.mcp == ["server-a"]

    # 更换模型与绑定项后整体覆盖
    other = _create_model(client, auth_headers, "视觉模型")
    updated = client.put(
        f"/api/v1/agents/{item['id']}",
        json={
            "name": "接口智能体",
            "system_prompt": "你是接口测试专家",
            "description": "负责接口测试",
            "model_id": other["id"],
            "skills": ["skill-b"],
            "mcp": [],
        },
        headers=auth_headers,
    ).json()["data"]
    assert updated["model"] == "视觉模型"
    assert updated["model_id"] == other["id"]
    assert updated["skill_count"] == 1
    assert updated["mcp_count"] == 0

    listed = client.get(
        "/api/v1/agents", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert listed["items"][0]["model"] == "视觉模型"


def test_agent_bind_unknown_model(client, auth_headers):
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    response = client.post(
        "/api/v1/agents",
        json={
            "project_id": project["id"],
            "name": "错误模型",
            "system_prompt": "",
            "description": "",
            "model_id": 999999,
        },
        headers=auth_headers,
    )
    assert response.status_code == 404
    assert not list(_agents_root(project).glob("agent_*"))


def test_agent_delete_removes_record_and_dir(client, auth_headers):
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    created = client.post(
        "/api/v1/agents",
        json={
            "project_id": project["id"],
            "name": "待删除",
            "system_prompt": "",
            "description": "",
        },
        headers=auth_headers,
    ).json()["data"]
    workspace_dir = Path(project["workspace_path"]) / created["workspace_path"]
    assert workspace_dir.is_dir()

    response = client.delete(f"/api/v1/agents/{created['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert _db_agent(created["id"]) is None
    assert not workspace_dir.exists()
    assert (
        client.delete(f"/api/v1/agents/{created['id']}", headers=auth_headers).status_code
        == 404
    )


def test_agent_errors(client, auth_headers):
    """重名 409、非法名称 422、记录/项目不存在 404。"""
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    base = {
        "project_id": project["id"],
        "name": "dup",
        "system_prompt": "",
        "description": "",
    }
    assert client.post("/api/v1/agents", json=base, headers=auth_headers).status_code == 200
    assert client.post("/api/v1/agents", json=base, headers=auth_headers).status_code == 409
    assert (
        client.post(
            "/api/v1/agents", json={**base, "name": "../escape"}, headers=auth_headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/agents",
            json={**base, "project_id": 999999, "name": "无项目"},
            headers=auth_headers,
        ).status_code
        == 404
    )
    assert client.get("/api/v1/agents/999999", headers=auth_headers).status_code == 404
    assert (
        client.put(
            "/api/v1/agents/999999",
            json={"name": "不存在", "system_prompt": "", "description": ""},
            headers=auth_headers,
        ).status_code
        == 404
    )


def test_agent_isolated_by_project(client, auth_headers):
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    client.post(
        "/api/v1/agents",
        json={
            "project_id": project["id"],
            "name": "only-a",
            "system_prompt": "",
            "description": "",
        },
        headers=auth_headers,
    )
    created = client.post(
        "/api/v1/projects", json={"name": "智能体隔离项目"}, headers=auth_headers
    ).json()["data"]
    other = client.get(
        "/api/v1/agents", params={"project_id": created["id"]}, headers=auth_headers
    ).json()["data"]
    assert other["total"] == 0


def test_agent_copy_to_other_project(client, auth_headers):
    """复制到其他项目：保留配置与模型，忽略目标项目缺失的绑定，新建空目录。"""
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    model = _create_model(client, auth_headers, "复制模型")
    source = client.post(
        "/api/v1/agents",
        json={
            "project_id": project["id"],
            "name": "原始智能体",
            "system_prompt": "复制用提示词",
            "description": "复制用说明",
            "model_id": model["id"],
            "skills": ["skill-a", "skill-b"],
            "mcp": ["server-a", "server-b"],
        },
        headers=auth_headers,
    ).json()["data"]

    # 目标项目只准备 skill-a 与 server-a，其余绑定应被忽略
    target = client.post(
        "/api/v1/projects", json={"name": "复制目标项目"}, headers=auth_headers
    ).json()["data"]
    target_root = Path(target["workspace_path"])
    (target_root / ".aiqe" / "skills" / "skill-a").mkdir(parents=True, exist_ok=True)
    mcp_dir = target_root / ".aiqe" / "mcp"
    mcp_dir.mkdir(parents=True, exist_ok=True)
    (mcp_dir / "server-a.json").write_text(
        '{"mcpServers": {"server-a": {}}}', encoding="utf-8"
    )

    response = client.post(
        f"/api/v1/agents/{source['id']}/copy",
        json={"project_id": target["id"], "name": "复制后的智能体"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    item = response.json()["data"]
    assert item["name"] == "复制后的智能体"
    assert item["project_id"] == target["id"]
    assert item["model"] == "复制模型"
    assert item["model_id"] == model["id"]
    assert item["skill_count"] == 1
    assert item["mcp_count"] == 1
    assert item["skipped_skills"] == ["skill-b"]
    assert item["skipped_mcp"] == ["server-b"]

    new_dir = target_root / item["workspace_path"]
    assert new_dir.is_dir()
    assert list(new_dir.iterdir()) == []
    assert (Path(project["workspace_path"]) / source["workspace_path"]).is_dir()

    record = _db_agent(item["id"])
    assert record.system_prompt == "复制用提示词"
    assert record.description == "复制用说明"
    assert record.skills == ["skill-a"]
    assert record.mcp == ["server-a"]

    # 源智能体的配置不受影响
    source_record = _db_agent(source["id"])
    assert source_record.skills == ["skill-a", "skill-b"]

    listed = client.get(
        "/api/v1/agents", params={"project_id": target["id"]}, headers=auth_headers
    ).json()["data"]
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == item["id"]


def test_agent_copy_errors(client, auth_headers):
    """复制异常：记录/项目不存在 404、目标项目重名 409、非法名称 422。"""
    project = _project(client, auth_headers)
    _reset_agent_dirs(project)
    source = client.post(
        "/api/v1/agents",
        json={
            "project_id": project["id"],
            "name": "复制源",
            "system_prompt": "",
            "description": "",
        },
        headers=auth_headers,
    ).json()["data"]
    target = client.post(
        "/api/v1/projects", json={"name": "复制异常目标"}, headers=auth_headers
    ).json()["data"]
    client.post(
        "/api/v1/agents",
        json={
            "project_id": target["id"],
            "name": "已存在",
            "system_prompt": "",
            "description": "",
        },
        headers=auth_headers,
    )

    copy_url = f"/api/v1/agents/{source['id']}/copy"
    assert (
        client.post(
            copy_url,
            json={"project_id": target["id"], "name": "已存在"},
            headers=auth_headers,
        ).status_code
        == 409
    )
    assert (
        client.post(
            copy_url,
            json={"project_id": 999999, "name": "无项目"},
            headers=auth_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/agents/999999/copy",
            json={"project_id": target["id"], "name": "无来源"},
            headers=auth_headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            copy_url,
            json={"project_id": target["id"], "name": "../escape"},
            headers=auth_headers,
        ).status_code
        == 422
    )


def test_agent_requires_login(client):
    assert client.get("/api/v1/agents", params={"project_id": 1}).status_code == 401
