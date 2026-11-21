"""自动化流程编排接口测试：YAML 落盘、列表、详情、复制与删除。"""

import shutil
from pathlib import Path

import pytest
import yaml

from app.core.config import settings

FLOW_DIR = "AI-自动化测试编排"


def _clean_flow_dirs() -> None:
    """数据库每个用例重置，但工作空间目录保留，需清理编排目录避免串数据。"""
    root = settings.workspace_root_path
    if not root.is_dir():
        return
    for project_dir in root.iterdir():
        if project_dir.is_dir():
            shutil.rmtree(project_dir / FLOW_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_flow_dirs():
    _clean_flow_dirs()
    yield
    _clean_flow_dirs()


def default_project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def flow_root(project: dict) -> Path:
    return Path(project["workspace_path"]) / FLOW_DIR


def list_flows(client, auth_headers, project_id: int) -> list[dict]:
    response = client.get(
        f"/api/v1/projects/{project_id}/automation-flows", headers=auth_headers
    )
    assert response.status_code == 200
    return response.json()["data"]


def create_flow(
    client,
    auth_headers,
    project_id: int,
    name: str = "登录后搜索",
    description: str = "登录成功 → 实现搜索功能",
) -> dict:
    response = client.post(
        f"/api/v1/projects/{project_id}/automation-flows",
        json={"name": name, "description": description},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_list_empty_and_directory_created(client, auth_headers):
    """空目录返回空列表，编排目录由预置模板保障存在。"""
    project = default_project(client, auth_headers)
    root = flow_root(project)

    assert list_flows(client, auth_headers, project["id"]) == []
    assert root.is_dir()


def test_create_writes_yaml_file(client, auth_headers):
    """新增编排：生成 UUID 文件名，字段与参考系统一致，节点列表为空。"""
    project = default_project(client, auth_headers)
    item = create_flow(client, auth_headers, project["id"])

    assert item["name"] == "登录后搜索"
    assert item["description"] == "登录成功 → 实现搜索功能"
    assert item["priority"] == "medium"
    assert item["tags"] == []
    assert item["node_count"] == 0
    assert item["case_flows"] == []

    path = flow_root(project) / f"{item['id']}.yaml"
    assert path.is_file()

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert list(data.keys()) == ["name", "priority", "tags", "description", "case_flows"]
    assert data["name"] == "登录后搜索"
    assert data["priority"] == "medium"
    assert data["tags"] == []
    assert data["description"] == "登录成功 → 实现搜索功能"
    # 参考系统结构：一个分组，节点放在 tasks 中
    assert len(data["case_flows"]) == 1
    group = data["case_flows"][0]
    assert group["id"]
    assert group["title"] == "登录后搜索"
    assert group["priority"] == "medium"
    assert group["tags"] == []
    assert group["tasks"] == []

    items = list_flows(client, auth_headers, project["id"])
    assert len(items) == 1
    assert items[0]["id"] == item["id"]
    assert items[0]["priority"] == "medium"
    assert items[0]["tags"] == []
    assert items[0]["node_count"] == 0


def test_copy_flow_keeps_nodes(client, auth_headers):
    """复制编排：生成新 ID，名称追加「-副本」，节点写入新分组的 tasks。"""
    project = default_project(client, auth_headers)
    item = create_flow(client, auth_headers, project["id"])

    node = {
        "title": "正常登录",
        "type": "dynamic-function",
        "source_id": "login",
        "input_datas": [],
        "output_datas": [],
    }
    source = flow_root(project) / f"{item['id']}.yaml"
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    # 兼容早期扁平结构
    data["case_flows"] = [node]
    source.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")

    response = client.post(
        f"/api/v1/projects/{project['id']}/automation-flows/{item['id']}/copy",
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    copied = response.json()["data"]

    assert copied["id"] != item["id"]
    assert copied["name"] == "登录后搜索-副本"
    assert copied["node_count"] == 1
    assert copied["case_flows"] == [node]

    copied_data = yaml.safe_load(
        (flow_root(project) / f"{copied['id']}.yaml").read_text(encoding="utf-8")
    )
    assert copied_data["priority"] == "medium"
    assert copied_data["case_flows"][0]["title"] == "登录后搜索-副本"
    assert copied_data["case_flows"][0]["tasks"] == [node]


def test_update_flow_writes_back(client, auth_headers):
    """编辑编排：名称、说明、用例等级、节点整体写回，分组字段与参考系统一致。"""
    project = default_project(client, auth_headers)
    item = create_flow(client, auth_headers, project["id"])
    path = flow_root(project) / f"{item['id']}.yaml"

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["priority"] = "high"
    data["tags"] = ["冒烟"]
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")

    nodes = [
        {
            "title": "获取登录凭证",
            "type": "dynamic-function",
            "source_id": "get_login_credentials_app",
            "input_datas": [{"name": "TEST_PHONE_NUMBER", "value": "15096268001"}],
            "output_datas": [{"name": "手机号", "value": "phone_number"}],
        },
        {
            "title": "正常登录",
            "type": "app",
            "case_type": "app",
            "source_id": "cdee446f8170470fad3e8dae4320a87a",
            "input_datas": [{"name": "手机号", "value": "{{手机号}}"}],
            "output_datas": [],
        },
    ]
    response = client.put(
        f"/api/v1/projects/{project['id']}/automation-flows/{item['id']}",
        json={
            "name": "登录后下单",
            "description": "登录成功 → 创建订单",
            "priority": "low",
            "case_flows": nodes,
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    updated = response.json()["data"]

    assert updated["id"] == item["id"]
    assert updated["name"] == "登录后下单"
    assert updated["description"] == "登录成功 → 创建订单"
    assert updated["node_count"] == 2
    assert updated["priority"] == "low"
    assert updated["case_flows"] == nodes

    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert saved["name"] == "登录后下单"
    assert saved["description"] == "登录成功 → 创建订单"
    assert saved["priority"] == "low"
    assert saved["tags"] == ["冒烟"]
    assert len(saved["case_flows"]) == 1
    group = saved["case_flows"][0]
    assert group["title"] == "登录后下单"
    assert group["priority"] == "low"
    assert group["tags"] == ["冒烟"]
    assert group["tasks"] == nodes

    items = list_flows(client, auth_headers, project["id"])
    assert items[0]["name"] == "登录后下单"


def test_update_flow_keeps_nodes_when_omitted(client, auth_headers):
    """未传 case_flows 时保留原有节点与分组 ID，避免误清空。"""
    project = default_project(client, auth_headers)
    item = create_flow(client, auth_headers, project["id"])
    path = flow_root(project) / f"{item['id']}.yaml"

    node = {
        "title": "正常登录",
        "type": "web",
        "case_type": "web",
        "source_id": "case-1",
        "input_datas": [],
        "output_datas": [],
    }
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["case_flows"] = [
        {"id": "group-fixed", "title": "旧名称", "priority": "medium", "tags": [], "tasks": [node]}
    ]
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")

    response = client.put(
        f"/api/v1/projects/{project['id']}/automation-flows/{item['id']}",
        json={"name": "保留节点", "description": ""},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["case_flows"] == [node]

    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert saved["case_flows"][0]["id"] == "group-fixed"
    assert saved["case_flows"][0]["title"] == "保留节点"
    assert saved["case_flows"][0]["tasks"] == [node]


def test_update_flow_validation_and_not_found(client, auth_headers):
    """名称为空返回 422，不存在的编排返回 404。"""
    project = default_project(client, auth_headers)
    item = create_flow(client, auth_headers, project["id"])
    base = f"/api/v1/projects/{project['id']}/automation-flows"

    empty = client.put(
        f"{base}/{item['id']}", json={"name": "  "}, headers=auth_headers
    )
    assert empty.status_code == 422

    missing = client.put(
        f"{base}/00000000-0000-4000-8000-000000000000",
        json={"name": "不存在"},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_delete_removes_file(client, auth_headers):
    """删除编排：文件从目录移除，列表同步为空。"""
    project = default_project(client, auth_headers)
    item = create_flow(client, auth_headers, project["id"])
    path = flow_root(project) / f"{item['id']}.yaml"
    assert path.is_file()

    response = client.delete(
        f"/api/v1/projects/{project['id']}/automation-flows/{item['id']}",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert not path.exists()
    assert list_flows(client, auth_headers, project["id"]) == []


def test_create_validation(client, auth_headers):
    """名称为空、说明超长、用例等级非法均返回 422。"""
    project = default_project(client, auth_headers)
    url = f"/api/v1/projects/{project['id']}/automation-flows"

    empty = client.post(url, json={"name": "   ", "description": ""}, headers=auth_headers)
    assert empty.status_code == 422

    too_long = client.post(
        url, json={"name": "编排", "description": "说" * 5001}, headers=auth_headers
    )
    assert too_long.status_code == 422

    bad_priority = client.post(
        url, json={"name": "编排", "priority": "urgent"}, headers=auth_headers
    )
    assert bad_priority.status_code == 422


def test_not_found_and_illegal_id(client, auth_headers):
    """不存在的编排返回 404，非法 ID 返回 400。"""
    project = default_project(client, auth_headers)
    base = f"/api/v1/projects/{project['id']}/automation-flows"

    missing = client.get(f"{base}/00000000-0000-4000-8000-000000000000", headers=auth_headers)
    assert missing.status_code == 404

    illegal = client.get(f"{base}/..%2Fetc%2Fpasswd", headers=auth_headers)
    assert illegal.status_code in (400, 404)


def test_requires_login(client):
    """未登录访问返回 401。"""
    response = client.get("/api/v1/projects/1/automation-flows")
    assert response.status_code == 401
