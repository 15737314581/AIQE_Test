"""AI 自动化测试计划接口测试：meta.yaml 落盘、列表、编辑、复制与删除。"""

import shutil
from pathlib import Path

import pytest
import yaml

from app.core.config import settings

PLAN_DIR = "AI-自动化测试计划"
FLOW_DIR = "AI-自动化测试编排"
META_FILE = "meta.yaml"


def _clean_dirs(dir_name: str) -> None:
    """数据库每个用例重置，但工作空间目录保留，需清理目录避免串数据。"""
    root = settings.workspace_root_path
    if not root.is_dir():
        return
    for project_dir in root.iterdir():
        if project_dir.is_dir():
            shutil.rmtree(project_dir / dir_name, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_dirs():
    _clean_dirs(PLAN_DIR)
    _clean_dirs(FLOW_DIR)
    yield
    _clean_dirs(PLAN_DIR)
    _clean_dirs(FLOW_DIR)


def default_project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def plan_root(project: dict) -> Path:
    return Path(project["workspace_path"]) / PLAN_DIR


def meta_path(project: dict, dir_name: str) -> Path:
    return plan_root(project) / dir_name / META_FILE


def list_plans(client, auth_headers, project_id: int) -> list[dict]:
    response = client.get(
        f"/api/v1/projects/{project_id}/automation-plans", headers=auth_headers
    )
    assert response.status_code == 200
    return response.json()["data"]


def create_plan(
    client,
    auth_headers,
    project_id: int,
    name: str = "登录成功 → 生成反馈数据",
    description: str = "登录后发布反馈的完整链路",
) -> dict:
    response = client.post(
        f"/api/v1/projects/{project_id}/automation-plans",
        json={"name": name, "description": description},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_list_empty_and_directory_created(client, auth_headers):
    """空目录返回空列表，计划目录由预置模板保障存在。"""
    project = default_project(client, auth_headers)

    assert list_plans(client, auth_headers, project["id"]) == []
    assert plan_root(project).is_dir()


def test_create_writes_meta_file(client, auth_headers):
    """新增计划：ID 与目录名一致，字段结构对齐参考系统。"""
    project = default_project(client, auth_headers)
    item = create_plan(client, auth_headers, project["id"])

    assert item["name"] == "登录成功 → 生成反馈数据"
    assert item["description"] == "登录后发布反馈的完整链路"
    assert item["priority"] == "medium"
    assert item["flow_count"] == 0
    assert item["environment_key"] == ""
    assert item["execution_strategy"] == "serial"
    assert item["id"] == item["dir_name"]
    assert item["dir_name"].startswith("plan-")

    path = meta_path(project, item["dir_name"])
    assert path.is_file()

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert list(data.keys()) == [
        "id",
        "name",
        "description",
        "priority",
        "environmentKey",
        "executionStrategy",
        "flows",
        "notification",
        "created_at",
    ]
    assert data["id"] == item["dir_name"]
    assert data["flows"] == []
    assert data["environmentKey"] is None
    assert data["executionStrategy"] == "serial"
    assert data["notification"] == {}
    assert data["created_at"]

    items = list_plans(client, auth_headers, project["id"])
    assert len(items) == 1
    assert items[0]["id"] == item["id"]


def test_update_plan_writes_back(client, auth_headers):
    """编辑计划：名称与说明写回，其余字段原样保留。"""
    project = default_project(client, auth_headers)
    item = create_plan(client, auth_headers, project["id"])
    path = meta_path(project, item["dir_name"])

    # 模拟后续阶段已写入的编排、执行环境等字段，编辑时不应被清空
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["flows"] = [{"sourceFlowId": "flow-1", "name": "登录"}]
    data["environmentKey"] = "default"
    data["executionStrategy"] = "serial"
    data["notification"] = {"channels": ["email"]}
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")

    response = client.put(
        f"/api/v1/projects/{project['id']}/automation-plans/{item['id']}",
        json={"name": "登录成功 → 发布反馈", "description": "更新后的说明"},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    updated = response.json()["data"]

    assert updated["id"] == item["id"]
    assert updated["name"] == "登录成功 → 发布反馈"
    assert updated["description"] == "更新后的说明"
    assert updated["flow_count"] == 1
    assert updated["environment_key"] == "default"
    assert updated["execution_strategy"] == "serial"

    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert saved["id"] == item["dir_name"]
    assert saved["name"] == "登录成功 → 发布反馈"
    assert saved["flows"] == [
        {
            "sourceFlowId": "flow-1",
            "sourceFlowFile": "flow-1.yaml",
            "name": "登录",
            "priority": "medium",
            "tags": [],
        }
    ]
    assert saved["environmentKey"] == "default"
    assert saved["executionStrategy"] == "serial"
    assert saved["notification"] == {"channels": ["email"], "recipients": ""}
    assert saved["created_at"]


def create_flow(
    client, auth_headers, project_id: int, name: str = "登录后搜索"
) -> dict:
    response = client.post(
        f"/api/v1/projects/{project_id}/automation-flows",
        json={"name": name, "description": ""},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_update_full_configuration_writes_meta(client, auth_headers):
    """整体保存：编排顺序、执行环境、执行策略与通知配置写回 meta.yaml。"""
    project = default_project(client, auth_headers)
    first = create_flow(client, auth_headers, project["id"], "登录下单")
    second = create_flow(client, auth_headers, project["id"], "生成反馈数据")
    item = create_plan(client, auth_headers, project["id"])
    path = meta_path(project, item["dir_name"])

    response = client.put(
        f"/api/v1/projects/{project['id']}/automation-plans/{item['id']}",
        json={
            "name": "冒烟回归",
            "description": "每晚执行",
            "priority": "high",
            "flows": [second["id"], first["id"]],
            "environment_key": "default",
            "execution_strategy": "parallel",
            "notification": {
                "channels": ["email", "feishu"],
                "recipients": "qa@example.com, lead@example.com",
            },
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    updated = response.json()["data"]
    assert updated["priority"] == "high"
    assert updated["flow_count"] == 2
    assert updated["environment_key"] == "default"
    assert updated["execution_strategy"] == "parallel"

    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert saved["id"] == item["dir_name"]
    assert saved["priority"] == "high"
    assert [flow["sourceFlowId"] for flow in saved["flows"]] == [second["id"], first["id"]]
    assert saved["flows"][0] == {
        "sourceFlowId": second["id"],
        "sourceFlowFile": f"{second['id']}.yaml",
        "name": "生成反馈数据",
        "priority": "medium",
        "tags": [],
    }
    assert saved["environmentKey"] == "default"
    assert saved["executionStrategy"] == "parallel"
    assert saved["notification"] == {
        "channels": ["email", "feishu"],
        "recipients": "qa@example.com, lead@example.com",
    }
    assert saved["created_at"]

    detail = client.get(
        f"/api/v1/projects/{project['id']}/automation-plans/{item['id']}",
        headers=auth_headers,
    )
    assert detail.status_code == 200, detail.text
    data = detail.json()["data"]
    assert data["flows"] == [second["id"], first["id"]]
    assert data["execution_strategy"] == "parallel"
    assert data["notification"]["channels"] == ["email", "feishu"]


def test_update_rejects_missing_flow_and_invalid_strategy(client, auth_headers):
    """执行范围引用不存在的编排返回 400，非法策略/渠道返回 422。"""
    project = default_project(client, auth_headers)
    item = create_plan(client, auth_headers, project["id"])
    url = f"/api/v1/projects/{project['id']}/automation-plans/{item['id']}"

    missing = client.put(
        url,
        json={
            "name": "计划",
            "flows": ["00000000-0000-4000-8000-000000000000"],
        },
        headers=auth_headers,
    )
    assert missing.status_code == 400

    bad_strategy = client.put(
        url,
        json={"name": "计划", "execution_strategy": "random"},
        headers=auth_headers,
    )
    assert bad_strategy.status_code == 422

    bad_priority = client.put(
        url,
        json={"name": "计划", "priority": "urgent"},
        headers=auth_headers,
    )
    assert bad_priority.status_code == 422

    bad_channel = client.put(
        url,
        json={"name": "计划", "notification": {"channels": ["sms"], "recipients": ""}},
        headers=auth_headers,
    )
    assert bad_channel.status_code == 422


def test_copy_plan_keeps_fields(client, auth_headers):
    """复制计划：新 ID，名称追加「-副本」，其余字段一并带过去。"""
    project = default_project(client, auth_headers)
    item = create_plan(client, auth_headers, project["id"])
    path = meta_path(project, item["dir_name"])

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["flows"] = [{"sourceFlowId": "flow-1", "name": "登录"}]
    data["environmentKey"] = "default"
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")

    response = client.post(
        f"/api/v1/projects/{project['id']}/automation-plans/{item['id']}/copy",
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    copied = response.json()["data"]

    assert copied["id"] != item["id"]
    assert copied["name"] == "登录成功 → 生成反馈数据-副本"
    assert copied["description"] == item["description"]
    assert copied["flow_count"] == 1
    assert copied["environment_key"] == "default"

    copied_data = yaml.safe_load(meta_path(project, copied["dir_name"]).read_text(encoding="utf-8"))
    assert copied_data["id"] == copied["dir_name"]
    assert copied_data["flows"] == [
        {
            "sourceFlowId": "flow-1",
            "sourceFlowFile": "flow-1.yaml",
            "name": "登录",
            "priority": "medium",
            "tags": [],
        }
    ]


def test_delete_removes_directory(client, auth_headers):
    """删除计划：目录与 meta.yaml 一并移除，列表同步为空。"""
    project = default_project(client, auth_headers)
    item = create_plan(client, auth_headers, project["id"])
    directory = plan_root(project) / item["dir_name"]
    assert directory.is_dir()

    response = client.delete(
        f"/api/v1/projects/{project['id']}/automation-plans/{item['id']}",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert not directory.exists()
    assert list_plans(client, auth_headers, project["id"]) == []


def test_create_validation(client, auth_headers):
    """名称为空、说明超长均返回 422。"""
    project = default_project(client, auth_headers)
    url = f"/api/v1/projects/{project['id']}/automation-plans"

    empty = client.post(url, json={"name": "   ", "description": ""}, headers=auth_headers)
    assert empty.status_code == 422

    too_long = client.post(
        url, json={"name": "计划", "description": "说" * 5001}, headers=auth_headers
    )
    assert too_long.status_code == 422


def test_not_found_and_illegal_key(client, auth_headers):
    """不存在的计划返回 404，非法 ID 返回 400。"""
    project = default_project(client, auth_headers)
    base = f"/api/v1/projects/{project['id']}/automation-plans"

    not_found = client.delete(
        f"{base}/00000000-0000-4000-8000-000000000000", headers=auth_headers
    )
    assert not_found.status_code == 404

    illegal = client.delete(f"{base}/..%2Fetc%2Fpasswd", headers=auth_headers)
    assert illegal.status_code in (400, 404)


def test_requires_login(client):
    """未登录访问返回 401。"""
    response = client.get("/api/v1/projects/1/automation-plans")
    assert response.status_code == 401
