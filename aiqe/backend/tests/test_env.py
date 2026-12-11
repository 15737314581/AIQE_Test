"""测试环境与环境变量接口测试：目录隔离、默认环境、跨环境同步。"""

import shutil
from pathlib import Path

import pytest
import yaml

from app.core.config import settings

ENV_PARENT = "AI-环境变量"
LEGACY_GROUP = "AI-自动化测试"


def _clean_env_dirs() -> None:
    """清理所有项目工作空间下的环境目录（数据库重置不会删除磁盘文件）。"""
    root = settings.workspace_root_path
    if not root.is_dir():
        return
    for project_dir in root.iterdir():
        if project_dir.is_dir():
            shutil.rmtree(project_dir / ENV_PARENT, ignore_errors=True)
            shutil.rmtree(project_dir / LEGACY_GROUP / ENV_PARENT, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_env_dirs():
    """数据库每个用例重置，但工作空间目录会保留，需清理环境目录避免串数据。"""
    _clean_env_dirs()
    yield
    _clean_env_dirs()


def default_project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def env_root(project: dict) -> Path:
    return Path(project["workspace_path"]) / ENV_PARENT


def list_envs(client, auth_headers, project_id: int) -> list[dict]:
    response = client.get(f"/api/v1/projects/{project_id}/envs", headers=auth_headers)
    assert response.status_code == 200
    return response.json()["data"]


def create_env(
    client,
    auth_headers,
    project_id: int,
    key: str = "dev",
    name: str = "开发环境",
    description: str = "开发联调使用",
):
    return client.post(
        f"/api/v1/projects/{project_id}/envs",
        json={"key": key, "name": name, "description": description},
        headers=auth_headers,
    )


def get_variables(client, auth_headers, project_id: int, env_key: str) -> list[dict]:
    response = client.get(
        f"/api/v1/projects/{project_id}/envs/{env_key}/variables", headers=auth_headers
    )
    assert response.status_code == 200
    return response.json()["data"]


def create_variable(client, auth_headers, project_id: int, env_key: str, key: str, value: str, desc: str = ""):
    return client.post(
        f"/api/v1/projects/{project_id}/envs/{env_key}/variables",
        json={"key": key, "description": desc, "value": value},
        headers=auth_headers,
    )


def test_list_envs_creates_default_env(client, auth_headers):
    """首次访问自动创建 default 默认环境，并落盘 meta.yaml / env_var.yaml。"""
    project = default_project(client, auth_headers)
    items = list_envs(client, auth_headers, project["id"])

    assert len(items) == 1
    env = items[0]
    assert env["key"] == "default"
    assert env["name"] == "默认环境"
    assert env["enabled"] is True
    assert env["is_default"] is True
    assert env["variable_count"] == 0

    env_dir = env_root(project) / "default"
    assert (env_dir / "meta.yaml").is_file()
    assert (env_dir / "env_var.yaml").is_file()

    meta = yaml.safe_load((env_dir / "meta.yaml").read_text(encoding="utf-8"))
    assert meta == {
        "name": "默认环境",
        "description": "系统自动创建的默认环境",
        "enabled": True,
        "is_default": True,
    }


def test_create_env_validates_key_and_name(client, auth_headers):
    """Key 仅允许英文字母；名称必填。"""
    project = default_project(client, auth_headers)

    for key in ("dev1", "dev_1", "dev-1", ""):
        response = create_env(client, auth_headers, project["id"], key=key)
        assert response.status_code == 422

    empty_name = client.post(
        f"/api/v1/projects/{project['id']}/envs",
        json={"key": "dev", "name": "   ", "description": ""},
        headers=auth_headers,
    )
    assert empty_name.status_code == 422


def test_create_env_duplicate_key(client, auth_headers):
    """Key 在项目内唯一，且大小写不敏感。"""
    project = default_project(client, auth_headers)
    list_envs(client, auth_headers, project["id"])

    assert create_env(client, auth_headers, project["id"], key="dev").status_code == 200
    assert create_env(client, auth_headers, project["id"], key="dev").status_code == 409
    assert create_env(client, auth_headers, project["id"], key="Dev").status_code == 409
    assert create_env(client, auth_headers, project["id"], key="default").status_code == 409


def test_env_update_default_and_toggle(client, auth_headers):
    """更新环境、切换启用、设置默认（清除其他默认标记）。"""
    project = default_project(client, auth_headers)
    list_envs(client, auth_headers, project["id"])
    create_env(client, auth_headers, project["id"], key="dev", name="开发环境")

    updated = client.put(
        f"/api/v1/projects/{project['id']}/envs/dev",
        json={"name": "开发环境-新", "description": "更新后的说明"},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["name"] == "开发环境-新"
    assert updated.json()["data"]["description"] == "更新后的说明"

    toggled = client.post(
        f"/api/v1/projects/{project['id']}/envs/dev/toggle", headers=auth_headers
    )
    assert toggled.status_code == 200
    assert toggled.json()["data"]["enabled"] is False

    defaulted = client.post(
        f"/api/v1/projects/{project['id']}/envs/dev/default", headers=auth_headers
    )
    assert defaulted.status_code == 200
    assert defaulted.json()["data"]["is_default"] is True
    assert defaulted.json()["data"]["enabled"] is True

    items = {item["key"]: item for item in list_envs(client, auth_headers, project["id"])}
    assert items["dev"]["is_default"] is True
    assert items["default"]["is_default"] is False
    assert list(items)[0] == "dev"  # 默认环境置顶

    # 默认环境不能禁用
    forbidden = client.post(
        f"/api/v1/projects/{project['id']}/envs/dev/toggle", headers=auth_headers
    )
    assert forbidden.status_code == 403
    assert "默认环境不能禁用" in forbidden.json()["message"]

    # 更新接口同样禁止禁用默认环境
    disabled = client.put(
        f"/api/v1/projects/{project['id']}/envs/dev",
        json={"name": "开发环境-新", "description": "", "enabled": False},
        headers=auth_headers,
    )
    assert disabled.status_code == 403


def test_delete_env(client, auth_headers):
    """删除普通环境成功，默认环境不允许删除，不存在返回 404。"""
    project = default_project(client, auth_headers)
    list_envs(client, auth_headers, project["id"])
    create_env(client, auth_headers, project["id"], key="dev")

    deleted = client.delete(
        f"/api/v1/projects/{project['id']}/envs/dev", headers=auth_headers
    )
    assert deleted.status_code == 200
    assert not (env_root(project) / "dev").exists()

    forbidden = client.delete(
        f"/api/v1/projects/{project['id']}/envs/default", headers=auth_headers
    )
    assert forbidden.status_code == 403
    assert "默认环境不允许删除" in forbidden.json()["message"]

    missing = client.delete(
        f"/api/v1/projects/{project['id']}/envs/dev", headers=auth_headers
    )
    assert missing.status_code == 404


def test_variables_sync_across_envs(client, auth_headers):
    """新增变量同步 Key 到其他环境（值留空），删除同步移除。"""
    project = default_project(client, auth_headers)
    list_envs(client, auth_headers, project["id"])
    create_env(client, auth_headers, project["id"], key="dev")

    created = create_variable(
        client, auth_headers, project["id"], "default", "Host", "https://api.demo.com", "接口域名"
    )
    assert created.status_code == 200
    assert created.json()["data"] == {
        "key": "Host",
        "description": "接口域名",
        "value": "https://api.demo.com",
    }

    dev_vars = get_variables(client, auth_headers, project["id"], "dev")
    assert dev_vars == [{"key": "Host", "description": "接口域名", "value": ""}]

    # dev 新增变量，default 同步 Key
    assert create_variable(
        client, auth_headers, project["id"], "dev", "Token", "abc", "登录令牌"
    ).status_code == 200
    default_vars = get_variables(client, auth_headers, project["id"], "default")
    assert [item["key"] for item in default_vars] == ["Host", "Token"]
    assert default_vars[1]["value"] == ""

    # 更新只改当前环境的值，说明同步到其他环境
    updated = client.put(
        f"/api/v1/projects/{project['id']}/envs/default/variables/Host",
        json={"description": "接口域名（更新）", "value": "https://prod.demo.com"},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    default_host = get_variables(client, auth_headers, project["id"], "default")[0]
    dev_host = get_variables(client, auth_headers, project["id"], "dev")[0]
    assert default_host == {
        "key": "Host",
        "description": "接口域名（更新）",
        "value": "https://prod.demo.com",
    }
    assert dev_host["description"] == "接口域名（更新）"
    assert dev_host["value"] == ""

    # 删除变量从所有环境移除
    removed = client.delete(
        f"/api/v1/projects/{project['id']}/envs/default/variables/Token",
        headers=auth_headers,
    )
    assert removed.status_code == 200
    assert [item["key"] for item in get_variables(client, auth_headers, project["id"], "default")] == ["Host"]
    assert [item["key"] for item in get_variables(client, auth_headers, project["id"], "dev")] == ["Host"]


def test_new_env_starts_with_empty_variables(client, auth_headers):
    """新增环境的变量文件为空，不继承其他环境已有变量。"""
    project = default_project(client, auth_headers)
    list_envs(client, auth_headers, project["id"])
    create_variable(client, auth_headers, project["id"], "default", "Host", "https://a.com", "域名")

    response = create_env(client, auth_headers, project["id"], key="stage", name="预发环境")
    assert response.status_code == 200
    assert response.json()["data"]["variable_count"] == 0

    assert get_variables(client, auth_headers, project["id"], "stage") == []
    assert yaml.safe_load(
        (env_root(project) / "stage" / "env_var.yaml").read_text(encoding="utf-8")
    ) in (None, {})


def test_batch_create_and_reload_and_context(client, auth_headers):
    """批量新增、重新加载与上下文接口。"""
    project = default_project(client, auth_headers)
    list_envs(client, auth_headers, project["id"])

    batch = client.post(
        f"/api/v1/projects/{project['id']}/envs/default/variables/batch",
        json={
            "variables": [
                {"key": "Host", "description": "域名", "value": "https://a.com"},
                {"key": "Token", "description": "令牌", "value": "t-1"},
            ]
        },
        headers=auth_headers,
    )
    assert batch.status_code == 200
    assert len(batch.json()["data"]) == 2

    # 批量内部 Key 重复 → 422
    duplicated = client.post(
        f"/api/v1/projects/{project['id']}/envs/default/variables/batch",
        json={
            "variables": [
                {"key": "A", "description": "", "value": ""},
                {"key": "A", "description": "", "value": ""},
            ]
        },
        headers=auth_headers,
    )
    assert duplicated.status_code == 422

    # 已存在的 Key 再批量新增 → 409
    conflict = client.post(
        f"/api/v1/projects/{project['id']}/envs/default/variables/batch",
        json={"variables": [{"key": "Host", "description": "", "value": ""}]},
        headers=auth_headers,
    )
    assert conflict.status_code == 409

    reloaded = client.post(
        f"/api/v1/projects/{project['id']}/envs/default/variables/reload",
        headers=auth_headers,
    )
    assert reloaded.status_code == 200
    assert [item["key"] for item in reloaded.json()["data"]] == ["Host", "Token"]

    context = client.get(
        f"/api/v1/projects/{project['id']}/envs/default/context", headers=auth_headers
    )
    assert context.status_code == 200
    assert context.json()["data"] == {
        "env_key": "default",
        "context": {"Host": "https://a.com", "Token": "t-1"},
    }


def test_variable_errors(client, auth_headers):
    """重复变量 409；更新/删除不存在变量 404；环境/项目不存在 404。"""
    project = default_project(client, auth_headers)
    list_envs(client, auth_headers, project["id"])
    create_variable(client, auth_headers, project["id"], "default", "Host", "https://a.com")
    assert create_variable(
        client, auth_headers, project["id"], "default", "Host", "x"
    ).status_code == 409

    base = f"/api/v1/projects/{project['id']}/envs/default/variables"
    assert client.put(
        f"{base}/Missing", json={"description": "", "value": "x"}, headers=auth_headers
    ).status_code == 404
    assert client.delete(f"{base}/Missing", headers=auth_headers).status_code == 404

    assert client.get(
        f"/api/v1/projects/{project['id']}/envs/notexist/variables", headers=auth_headers
    ).status_code == 404
    assert client.get(
        f"/api/v1/projects/{project['id']}/envs/dev1/variables", headers=auth_headers
    ).status_code == 400
    assert client.get("/api/v1/projects/999999/envs", headers=auth_headers).status_code == 404


def test_env_requires_token(client):
    """未登录访问环境接口 → 401。"""
    for method, url in (
        ("get", "/api/v1/projects/1/envs"),
        ("post", "/api/v1/projects/1/envs"),
        ("put", "/api/v1/projects/1/envs/default"),
        ("delete", "/api/v1/projects/1/envs/default"),
        ("get", "/api/v1/projects/1/envs/default/variables"),
        ("post", "/api/v1/projects/1/envs/default/default"),
        ("get", "/api/v1/projects/1/envs/default/context"),
    ):
        assert getattr(client, method)(url).status_code == 401
