"""动态函数管理接口测试：类型、函数 CRUD、代码校验与执行。"""

import json
import shutil
from pathlib import Path

import pytest

from app.core.config import settings
from app.modules.dynfunc.codegen import parse_file

FUNC_GROUP = "AI-自动化测试"
FUNC_DIR = "AI-动态函数管理"
ENV_PARENT = "AI-环境变量"


def _clean_workspace() -> None:
    """清理所有项目工作空间下的函数与环境目录，避免用例串数据。"""
    root = settings.workspace_root_path
    if not root.is_dir():
        return
    for project_dir in root.iterdir():
        if not project_dir.is_dir():
            continue
        shutil.rmtree(project_dir / FUNC_DIR, ignore_errors=True)
        shutil.rmtree(project_dir / FUNC_GROUP / FUNC_DIR, ignore_errors=True)
        shutil.rmtree(project_dir / ENV_PARENT, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_dirs():
    _clean_workspace()
    yield
    _clean_workspace()


def default_project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def func_root(project: dict) -> Path:
    return Path(project["workspace_path"]) / FUNC_DIR


def get_types(client, auth_headers, project_id: int) -> list[dict]:
    response = client.get(
        f"/api/v1/projects/{project_id}/function-types", headers=auth_headers
    )
    assert response.status_code == 200
    return response.json()["data"]


def function_payload(**overrides) -> dict:
    payload = {
        "code": "gen_phone",
        "type": "数据生成",
        "name": "生成手机号",
        "description": "按号段生成测试手机号",
        "enabled": True,
        "params": [
            {
                "code": "prefix",
                "name": "号段",
                "type": "string",
                "required": False,
                "default": "138",
                "description": "手机号前缀",
                "test_value": "139",
            }
        ],
        "outputs": [
            {
                "key": "phone",
                "name": "手机号",
                "type": "string",
                "description": "生成的手机号",
            }
        ],
        "body": "phone = prefix + '00000000'\nreturn {\"phone\": phone}",
    }
    payload.update(overrides)
    return payload


def create_function(client, auth_headers, project_id: int, **overrides):
    return client.post(
        f"/api/v1/projects/{project_id}/functions",
        json=function_payload(**overrides),
        headers=auth_headers,
    )


def test_function_types_presets_and_crud(client, auth_headers):
    """首次访问初始化三类预置类型，并支持新增/重命名/删除。"""
    project = default_project(client, auth_headers)
    types = get_types(client, auth_headers, project["id"])

    assert [item["name"] for item in types] == ["数据生成", "时间处理", "通用工具"]
    assert all(item["count"] == 0 for item in types)
    for name in ("数据生成", "时间处理", "通用工具"):
        assert (func_root(project) / name).is_dir()

    created = client.post(
        f"/api/v1/projects/{project['id']}/function-types",
        json={"name": "自定义类型"},
        headers=auth_headers,
    )
    assert created.status_code == 200
    assert created.json()["data"] == {"name": "自定义类型", "count": 0}

    duplicate = client.post(
        f"/api/v1/projects/{project['id']}/function-types",
        json={"name": "自定义类型"},
        headers=auth_headers,
    )
    assert duplicate.status_code == 409

    invalid = client.post(
        f"/api/v1/projects/{project['id']}/function-types",
        json={"name": "bad/type"},
        headers=auth_headers,
    )
    assert invalid.status_code == 422

    renamed = client.put(
        f"/api/v1/projects/{project['id']}/function-types/自定义类型",
        json={"name": "业务工具"},
        headers=auth_headers,
    )
    assert renamed.status_code == 200
    assert (func_root(project) / "业务工具").is_dir()
    assert not (func_root(project) / "自定义类型").exists()

    deleted = client.delete(
        f"/api/v1/projects/{project['id']}/function-types/业务工具",
        headers=auth_headers,
    )
    assert deleted.status_code == 200
    assert not (func_root(project) / "业务工具").exists()

    # 类型下存在函数时禁止删除
    assert create_function(client, auth_headers, project["id"]).status_code == 200
    blocked = client.delete(
        f"/api/v1/projects/{project['id']}/function-types/数据生成",
        headers=auth_headers,
    )
    assert blocked.status_code == 400
    assert "存在函数" in blocked.json()["message"]


def test_create_function_storage_and_list(client, auth_headers):
    """新增函数落盘为 类型/函数代码.py，并支持搜索、类型筛选与禁用过滤。"""
    project = default_project(client, auth_headers)
    response = create_function(client, auth_headers, project["id"])
    assert response.status_code == 200, response.text

    detail = response.json()["data"]
    assert detail["code"] == "gen_phone"
    assert detail["type"] == "数据生成"
    assert detail["param_count"] == 1
    assert detail["output_count"] == 1
    assert detail["body"] == "phone = prefix + '00000000'\nreturn {\"phone\": phone}"
    assert detail["params"][0]["test_value"] == "139"

    path = func_root(project) / "数据生成" / "gen_phone.py"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "# AIQE-META:" in text
    assert "def execute(env_context" in text
    assert 'prefix = str(params.get("prefix")' in text
    assert "AIQE-BODY-BEGIN" in text

    # 列表支持关键字（代码/名称/说明）
    for keyword in ("gen", "手机", "测试手机号"):
        items = client.get(
            f"/api/v1/projects/{project['id']}/functions",
            params={"keyword": keyword},
            headers=auth_headers,
        ).json()["data"]
        assert len(items) == 1
        assert items[0]["code"] == "gen_phone"
        assert items[0]["param_count"] == 1
        assert items[0]["updated_at"] > 0

    # 类型筛选
    items = client.get(
        f"/api/v1/projects/{project['id']}/functions",
        params={"type": "数据生成"},
        headers=auth_headers,
    ).json()["data"]
    assert len(items) == 1
    empty = client.get(
        f"/api/v1/projects/{project['id']}/functions",
        params={"type": "时间处理"},
        headers=auth_headers,
    ).json()["data"]
    assert empty == []

    # 禁用过滤
    assert client.post(
        f"/api/v1/projects/{project['id']}/functions/gen_phone/toggle",
        headers=auth_headers,
    ).status_code == 200
    disabled = client.get(
        f"/api/v1/projects/{project['id']}/functions",
        params={"include_disabled": False},
        headers=auth_headers,
    ).json()["data"]
    assert disabled == []
    all_items = client.get(
        f"/api/v1/projects/{project['id']}/functions",
        params={"include_disabled": True},
        headers=auth_headers,
    ).json()["data"]
    assert len(all_items) == 1


def test_function_validation(client, auth_headers):
    """函数代码、类型、参数、代码语法与安全校验。"""
    project = default_project(client, auth_headers)
    base = f"/api/v1/projects/{project['id']}/functions"

    assert create_function(client, auth_headers, project["id"], code="中文函数").status_code == 422
    assert create_function(client, auth_headers, project["id"], code="gen-phone").status_code == 422
    assert create_function(client, auth_headers, project["id"], code="").status_code == 422
    assert create_function(
        client, auth_headers, project["id"], type="不存在的类型"
    ).status_code == 404

    assert create_function(client, auth_headers, project["id"]).status_code == 200
    duplicate = create_function(client, auth_headers, project["id"], code="gen_phone")
    assert duplicate.status_code == 409

    syntax = create_function(
        client, auth_headers, project["id"], code="bad_syntax", body="return ("
    )
    assert syntax.status_code == 422
    assert "语法错误" in syntax.json()["message"]

    for body in ("import os\nreturn os.getcwd()", "return eval('1+1')", "return open('x')"):
        blocked = create_function(client, auth_headers, project["id"], code="danger", body=body)
        assert blocked.status_code == 422
        assert "不允许" in blocked.json()["message"]

    invalid_param = function_payload(
        code="bad_param",
        params=[
            {
                "code": "1abc",
                "name": "",
                "type": "string",
                "required": False,
                "default": "",
                "description": "",
                "test_value": "",
            }
        ],
    )
    assert client.post(base, json=invalid_param, headers=auth_headers).status_code == 422

    duplicated_param = function_payload(
        code="dup_param",
        params=[
            {"code": "a", "name": "", "type": "string", "required": False, "default": "", "description": "", "test_value": ""},
            {"code": "a", "name": "", "type": "string", "required": False, "default": "", "description": "", "test_value": ""},
        ],
    )
    assert client.post(base, json=duplicated_param, headers=auth_headers).status_code == 422


def test_update_move_toggle_delete(client, auth_headers):
    """更新函数可切换类型并移动文件，启用切换与删除生效。"""
    project = default_project(client, auth_headers)
    assert create_function(client, auth_headers, project["id"]).status_code == 200
    old_path = func_root(project) / "数据生成" / "gen_phone.py"
    assert old_path.is_file()

    updated = client.put(
        f"/api/v1/projects/{project['id']}/functions/gen_phone",
        json=function_payload(
            type="时间处理",
            name="生成手机号-新",
            description="更新后的说明",
            body="return {\"value\": prefix}",
        ),
        headers=auth_headers,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["type"] == "时间处理"
    assert updated.json()["data"]["body"] == "return {\"value\": prefix}"

    new_path = func_root(project) / "时间处理" / "gen_phone.py"
    assert new_path.is_file()
    assert not old_path.exists()

    toggled = client.post(
        f"/api/v1/projects/{project['id']}/functions/gen_phone/toggle",
        headers=auth_headers,
    )
    assert toggled.status_code == 200
    assert toggled.json()["data"]["enabled"] is False

    missing_type = client.put(
        f"/api/v1/projects/{project['id']}/functions/gen_phone",
        json=function_payload(type="不存在的类型"),
        headers=auth_headers,
    )
    assert missing_type.status_code == 404

    deleted = client.delete(
        f"/api/v1/projects/{project['id']}/functions/gen_phone",
        headers=auth_headers,
    )
    assert deleted.status_code == 200
    assert not new_path.exists()
    assert client.get(
        f"/api/v1/projects/{project['id']}/functions/gen_phone", headers=auth_headers
    ).status_code == 404
    assert client.delete(
        f"/api/v1/projects/{project['id']}/functions/gen_phone", headers=auth_headers
    ).status_code == 404


def test_run_function_with_env_context(client, auth_headers):
    """测试执行注入环境变量上下文；必填参数缺失与禁用状态返回明确错误。"""
    project = default_project(client, auth_headers)
    base = f"/api/v1/projects/{project['id']}"

    # 准备默认环境的变量
    created = client.post(
        f"{base}/envs/default/variables",
        json={"key": "Host", "description": "接口域名", "value": "https://api.demo.com"},
        headers=auth_headers,
    )
    assert created.status_code == 200

    payload = function_payload(
        code="greet",
        params=[
            {"code": "name", "name": "名称", "type": "string", "required": True, "default": "", "description": "", "test_value": "AIQE"},
            {"code": "count", "name": "次数", "type": "integer", "required": False, "default": "2", "description": "", "test_value": "3"},
        ],
        outputs=[{"key": "greeting", "name": "问候语", "type": "string", "description": ""}],
        body=(
            "greeting = 'Hello ' + name\n"
            "return {'greeting': greeting, 'count': count, 'host': context.get('Host')}"
        ),
    )
    assert client.post(f"{base}/functions", json=payload, headers=auth_headers).status_code == 200

    response = client.post(
        f"{base}/functions/greet/run",
        json={"env_key": "default", "params": {"name": "AIQE"}},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["result"] == {
        "greeting": "Hello AIQE",
        "count": 2,
        "host": "https://api.demo.com",
    }
    assert data["env_context"] == {"Host": "https://api.demo.com"}
    assert data["duration_ms"] >= 0

    no_env = client.post(
        f"{base}/functions/greet/run",
        json={"params": {"name": "AIQE"}},
        headers=auth_headers,
    )
    assert no_env.status_code == 200
    assert no_env.json()["data"]["result"]["host"] is None

    missing = client.post(
        f"{base}/functions/greet/run",
        json={"params": {}},
        headers=auth_headers,
    )
    assert missing.status_code == 400
    assert "缺少必填参数" in missing.json()["message"]

    assert client.post(
        f"{base}/functions/greet/toggle", headers=auth_headers
    ).status_code == 200
    disabled = client.post(
        f"{base}/functions/greet/run",
        json={"params": {"name": "AIQE"}},
        headers=auth_headers,
    )
    assert disabled.status_code == 403
    assert "已禁用" in disabled.json()["message"]

    assert client.post(
        f"{base}/functions/not_exists/run",
        json={"params": {}},
        headers=auth_headers,
    ).status_code == 404


def test_dynfunc_requires_token(client):
    """未登录访问动态函数接口 → 401。"""
    for method, url in (
        ("get", "/api/v1/projects/1/function-types"),
        ("post", "/api/v1/projects/1/function-types"),
        ("get", "/api/v1/projects/1/functions"),
        ("post", "/api/v1/projects/1/functions"),
        ("get", "/api/v1/projects/1/functions/demo"),
        ("put", "/api/v1/projects/1/functions/demo"),
        ("delete", "/api/v1/projects/1/functions/demo"),
        ("post", "/api/v1/projects/1/functions/demo/toggle"),
    ):
        assert getattr(client, method)(url).status_code == 401


def test_parse_legacy_dynamic_function_meta():
    """兼容 AIQE_DYNAMIC_FUNCTION_META 旧标记与 value_type 字段。"""
    text = (
        '# AIQE_DYNAMIC_FUNCTION_META {"function_code": "get_login_credentials", '
        '"function_type": "通用工具", "function_name": "获取登录凭证", "enabled": true, '
        '"params": [], "outputs": [{"key": "phone_number", "name": "手机号", '
        '"value_type": "string", "description": "测试手机号"}]}\n'
        'print("ok")\n'
    )
    meta, body = parse_file(text, "fallback")
    assert meta["code"] == "get_login_credentials"
    assert meta["name"] == "获取登录凭证"
    assert meta["outputs"][0]["type"] == "string"
    assert "AIQE_DYNAMIC_FUNCTION_META" not in body


def test_metadata_file_roundtrip(client, auth_headers):
    """落盘文件中的元数据可被重新解析，代码体保持一致。"""
    project = default_project(client, auth_headers)
    assert create_function(client, auth_headers, project["id"]).status_code == 200

    path = func_root(project) / "数据生成" / "gen_phone.py"
    text = path.read_text(encoding="utf-8")
    meta_line = next(line for line in text.splitlines() if line.startswith("# AIQE-META:"))
    meta = json.loads(meta_line[len("# AIQE-META:") :].strip())
    assert meta["code"] == "gen_phone"
    assert meta["name"] == "生成手机号"
    assert meta["enabled"] is True
    assert meta["params"][0]["code"] == "prefix"
    assert meta["outputs"][0]["key"] == "phone"

    # 文件是合法 Python 且包含标准入口
    compile(text, str(path), "exec")
    assert "def execute(" in text
