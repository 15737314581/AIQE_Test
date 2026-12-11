"""MCP 中心接口测试：列表、表单新增、JSON 新增、查看、删除、项目隔离。"""

import json
import shutil
from pathlib import Path


def _default_project(client, auth_headers):
    response = client.get("/api/v1/projects", headers=auth_headers)
    project = response.json()["data"][0]
    # 每个用例从空的 .aiqe/mcp 开始，避免工作空间残留影响断言
    root = Path(project["workspace_path"]) / ".aiqe" / "mcp"
    shutil.rmtree(root, ignore_errors=True)
    return project


def test_mcp_list_empty(client, auth_headers):
    project = _default_project(client, auth_headers)
    data = client.get(
        "/api/v1/mcps", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert data == {"total": 0, "items": []}


def test_mcp_create_command_and_file(client, auth_headers):
    """表单新增后配置文件真实落盘，列表/详情可读。"""
    project = _default_project(client, auth_headers)
    payload = {
        "project_id": project["id"],
        "name": "示例服务",
        "type": "command",
        "target": "npx -y mcp-server-example",
        "env": {"API_KEY": "demo"},
        "description": "本地示例 MCP",
    }
    response = client.post("/api/v1/mcps", json=payload, headers=auth_headers)
    assert response.status_code == 200
    item = response.json()["data"]
    assert item["name"] == "示例服务"
    assert item["type"] == "command"

    file_path = Path(project["workspace_path"]) / ".aiqe" / "mcp" / "示例服务.json"
    assert file_path.is_file()
    config = json.loads(file_path.read_text(encoding="utf-8"))
    server = config["mcpServers"]["示例服务"]
    assert server["command"] == "npx"
    assert server["args"] == ["-y", "mcp-server-example"]
    assert server["env"]["API_KEY"] == "demo"

    listed = client.get(
        "/api/v1/mcps", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert listed["total"] == 1
    assert listed["items"][0]["description"] == "本地示例 MCP"

    detail = client.get(
        "/api/v1/mcps/示例服务",
        params={"project_id": project["id"]},
        headers=auth_headers,
    ).json()["data"]
    assert '"command": "npx"' in detail["content"]


def test_mcp_create_http_type(client, auth_headers):
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/mcps",
        json={
            "project_id": project["id"],
            "name": "远程服务",
            "type": "http",
            "target": "https://example.com/mcp",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    listed = client.get(
        "/api/v1/mcps", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert listed["items"][0]["type"] == "http"


def test_mcp_create_from_json(client, auth_headers):
    """JSON 方式新增：文件名取第一个 server 名称。"""
    project = _default_project(client, auth_headers)
    content = json.dumps(
        {
            "mcpServers": {
                "example-server": {
                    "command": "npx",
                    "args": ["-y", "mcp-server-example"],
                }
            }
        },
        ensure_ascii=False,
    )
    response = client.post(
        "/api/v1/mcps/json",
        json={"project_id": project["id"], "content": content},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["name"] == "example-server"
    file_path = (
        Path(project["workspace_path"]) / ".aiqe" / "mcp" / "example-server.json"
    )
    assert json.loads(file_path.read_text(encoding="utf-8"))["mcpServers"][
        "example-server"
    ]["args"] == ["-y", "mcp-server-example"]


def test_mcp_create_invalid(client, auth_headers):
    """重名 409、非法名称 422、非法 JSON / 非 mcpServers 400。"""
    project = _default_project(client, auth_headers)
    base = {
        "project_id": project["id"],
        "name": "dup",
        "type": "command",
        "target": "echo",
        "env": {},
        "description": "",
    }
    assert client.post("/api/v1/mcps", json=base, headers=auth_headers).status_code == 200
    assert client.post("/api/v1/mcps", json=base, headers=auth_headers).status_code == 409
    assert (
        client.post(
            "/api/v1/mcps", json={**base, "name": "../escape"}, headers=auth_headers
        ).status_code
        == 422
    )

    bad_json = client.post(
        "/api/v1/mcps/json",
        json={"project_id": project["id"], "content": "{oops"},
        headers=auth_headers,
    )
    assert bad_json.status_code == 400
    no_servers = client.post(
        "/api/v1/mcps/json",
        json={"project_id": project["id"], "content": '{"foo": 1}'},
        headers=auth_headers,
    )
    assert no_servers.status_code == 400


def test_mcp_detail_fields(client, auth_headers):
    """详情接口返回结构化字段：类型、命令、参数、环境变量、说明。"""
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/mcps",
        json={
            "project_id": project["id"],
            "name": "详情服务",
            "type": "command",
            "target": "npx -y mcp-server-example",
            "env": {"API_KEY": "demo"},
            "description": "详情说明",
        },
        headers=auth_headers,
    )
    detail = client.get(
        "/api/v1/mcps/详情服务",
        params={"project_id": project["id"]},
        headers=auth_headers,
    ).json()["data"]
    assert detail["type"] == "command"
    assert detail["command"] == "npx"
    assert detail["args"] == ["-y", "mcp-server-example"]
    assert detail["env"] == {"API_KEY": "demo"}
    assert detail["description"] == "详情说明"
    assert '"command": "npx"' in detail["content"]


def test_mcp_update_and_rename(client, auth_headers):
    """保存修改并重命名：旧文件消失、新文件内容正确、更新时间刷新。"""
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/mcps",
        json={
            "project_id": project["id"],
            "name": "编辑前",
            "type": "command",
            "target": "npx -y old",
            "env": {"A": "1"},
            "description": "旧说明",
        },
        headers=auth_headers,
    )
    root = Path(project["workspace_path"]) / ".aiqe" / "mcp"
    old_path = root / "编辑前.json"
    old_mtime = old_path.stat().st_mtime

    response = client.put(
        "/api/v1/mcps/编辑前",
        json={
            "project_id": project["id"],
            "name": "编辑后",
            "type": "command",
            "command": "python",
            "args": ["-m", "server", "--port", "8080"],
            "url": "",
            "env": {"B": "2"},
            "description": "新说明",
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    item = response.json()["data"]
    assert item["name"] == "编辑后"
    assert item["command"] == "python"
    assert item["args"] == ["-m", "server", "--port", "8080"]
    assert item["description"] == "新说明"

    assert not old_path.exists()
    new_path = root / "编辑后.json"
    server = json.loads(new_path.read_text(encoding="utf-8"))["mcpServers"]["编辑后"]
    assert server["command"] == "python"
    assert server["args"] == ["-m", "server", "--port", "8080"]
    assert server["env"] == {"B": "2"}
    assert server["description"] == "新说明"
    assert new_path.stat().st_mtime >= old_mtime

    listed = client.get(
        "/api/v1/mcps", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert listed["total"] == 1
    assert listed["items"][0]["name"] == "编辑后"


def test_mcp_update_switch_type(client, auth_headers):
    """命令与 HTTP 互转时清掉对面类型字段。"""
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/mcps",
        json={
            "project_id": project["id"],
            "name": "切换类型",
            "type": "http",
            "target": "https://old.example.com/mcp",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    root = Path(project["workspace_path"]) / ".aiqe" / "mcp"
    to_command = client.put(
        "/api/v1/mcps/切换类型",
        json={
            "project_id": project["id"],
            "name": "切换类型",
            "type": "command",
            "command": "echo",
            "args": ["hello"],
            "url": "",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    assert to_command.status_code == 200
    assert to_command.json()["data"]["type"] == "command"
    entry = json.loads((root / "切换类型.json").read_text(encoding="utf-8"))[
        "mcpServers"
    ]["切换类型"]
    assert entry["command"] == "echo"
    assert entry["args"] == ["hello"]
    assert "url" not in entry

    to_http = client.put(
        "/api/v1/mcps/切换类型",
        json={
            "project_id": project["id"],
            "name": "切换类型",
            "type": "http",
            "command": "",
            "args": [],
            "url": "https://new.example.com/mcp",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    assert to_http.status_code == 200
    entry = json.loads((root / "切换类型.json").read_text(encoding="utf-8"))[
        "mcpServers"
    ]["切换类型"]
    assert entry["url"] == "https://new.example.com/mcp"
    assert "command" not in entry
    assert "args" not in entry


def test_mcp_update_errors(client, auth_headers):
    """不存在 404、重命名冲突 409、缺少命令或地址 422。"""
    project = _default_project(client, auth_headers)
    missing = client.put(
        "/api/v1/mcps/不存在",
        json={
            "project_id": project["id"],
            "name": "不存在",
            "type": "command",
            "command": "echo",
            "args": [],
            "url": "",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    assert missing.status_code == 404

    for name in ("甲", "乙"):
        client.post(
            "/api/v1/mcps",
            json={
                "project_id": project["id"],
                "name": name,
                "type": "command",
                "target": "echo",
                "env": {},
                "description": "",
            },
            headers=auth_headers,
        )
    conflict = client.put(
        "/api/v1/mcps/甲",
        json={
            "project_id": project["id"],
            "name": "乙",
            "type": "command",
            "command": "echo",
            "args": [],
            "url": "",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    assert conflict.status_code == 409

    empty_command = client.put(
        "/api/v1/mcps/甲",
        json={
            "project_id": project["id"],
            "name": "甲",
            "type": "command",
            "command": "  ",
            "args": [],
            "url": "",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    assert empty_command.status_code == 422


def test_mcp_update_from_json(client, auth_headers):
    """JSON 原文保存：直接写盘，且支持按服务名重命名文件。"""
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/mcps",
        json={
            "project_id": project["id"],
            "name": "原始JSON",
            "type": "command",
            "target": "echo",
            "env": {},
            "description": "旧说明",
        },
        headers=auth_headers,
    )
    content = json.dumps(
        {
            "mcpServers": {
                "原始JSON": {
                    "type": "command",
                    "command": "npx",
                    "args": ["-y", "mcp-server-example"],
                    "env": {"X": "1"},
                    "description": "JSON 直接编辑",
                    "headers": {"X-Trace": "demo"},
                }
            }
        },
        ensure_ascii=False,
    )
    response = client.put(
        "/api/v1/mcps/原始JSON/json",
        json={"project_id": project["id"], "content": content},
        headers=auth_headers,
    )
    assert response.status_code == 200
    detail = response.json()["data"]
    assert detail["command"] == "npx"
    assert detail["args"] == ["-y", "mcp-server-example"]
    assert detail["description"] == "JSON 直接编辑"
    assert detail["env"] == {"X": "1"}

    root = Path(project["workspace_path"]) / ".aiqe" / "mcp"
    server = json.loads((root / "原始JSON.json").read_text(encoding="utf-8"))[
        "mcpServers"
    ]["原始JSON"]
    assert server["headers"] == {"X-Trace": "demo"}

    # 服务名变化时同步重命名文件
    renamed = json.dumps(
        {"mcpServers": {"JSON改名": {"command": "echo", "description": ""}}},
        ensure_ascii=False,
    )
    moved = client.put(
        "/api/v1/mcps/原始JSON/json",
        json={"project_id": project["id"], "content": renamed},
        headers=auth_headers,
    )
    assert moved.status_code == 200
    assert moved.json()["data"]["name"] == "JSON改名"
    assert not (root / "原始JSON.json").exists()
    assert (root / "JSON改名.json").is_file()


def test_mcp_update_from_json_errors(client, auth_headers):
    """非法 JSON 400、缺少 mcpServers 400、不存在 404、重命名冲突 409。"""
    project = _default_project(client, auth_headers)
    for name in ("甲", "乙"):
        client.post(
            "/api/v1/mcps",
            json={
                "project_id": project["id"],
                "name": name,
                "type": "command",
                "target": "echo",
                "env": {},
                "description": "",
            },
            headers=auth_headers,
        )

    assert (
        client.put(
            "/api/v1/mcps/甲/json",
            json={"project_id": project["id"], "content": "{oops"},
            headers=auth_headers,
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/v1/mcps/甲/json",
            json={"project_id": project["id"], "content": '{"foo": 1}'},
            headers=auth_headers,
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/v1/mcps/不存在/json",
            json={
                "project_id": project["id"],
                "content": '{"mcpServers": {"不存在": {"command": "echo"}}}',
            },
            headers=auth_headers,
        ).status_code
        == 404
    )
    assert (
        client.put(
            "/api/v1/mcps/甲/json",
            json={
                "project_id": project["id"],
                "content": '{"mcpServers": {"乙": {"command": "echo"}}}',
            },
            headers=auth_headers,
        ).status_code
        == 409
    )


def test_mcp_delete_removes_file(client, auth_headers):
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/mcps",
        json={
            "project_id": project["id"],
            "name": "待删除",
            "type": "command",
            "target": "echo",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    file_path = Path(project["workspace_path"]) / ".aiqe" / "mcp" / "待删除.json"
    assert file_path.is_file()

    response = client.delete(
        "/api/v1/mcps/待删除",
        params={"project_id": project["id"]},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert not file_path.exists()
    assert (
        client.delete(
            "/api/v1/mcps/待删除",
            params={"project_id": project["id"]},
            headers=auth_headers,
        ).status_code
        == 404
    )


def test_mcp_isolated_by_project(client, auth_headers):
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/mcps",
        json={
            "project_id": project["id"],
            "name": "only-a",
            "type": "command",
            "target": "echo",
            "env": {},
            "description": "",
        },
        headers=auth_headers,
    )
    created = client.post(
        "/api/v1/projects", json={"name": "MCP隔离项目"}, headers=auth_headers
    ).json()["data"]
    other = client.get(
        "/api/v1/mcps", params={"project_id": created["id"]}, headers=auth_headers
    ).json()["data"]
    assert other["total"] == 0


def test_mcp_requires_login(client):
    assert client.get("/api/v1/mcps", params={"project_id": 1}).status_code == 401
