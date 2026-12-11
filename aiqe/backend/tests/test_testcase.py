"""测试用例读取接口测试。"""

import hashlib
from pathlib import Path

import pytest
import yaml

CASE_DIR = "AI-自动化测试用例"


def default_project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def case_root(project: dict) -> Path:
    return Path(project["workspace_path"]) / CASE_DIR


def seed_case(project: dict, case_id: str = "case_abc123") -> Path:
    """写入一个类型为 web 的用例及其索引，返回用例根目录。"""
    root = case_root(project)
    case_dir = root / "web" / "登录"
    case_dir.mkdir(parents=True, exist_ok=True)
    (case_dir / f"{case_id}.yaml").write_text(
        yaml.safe_dump(
            {
                "case_id": case_id,
                "case_type": "web",
                "case_priority": "P0",
                "case_title": "登录表单-正常登录",
                "case_content": {
                    "steps": [
                        "打开登录页",
                        '"手机号码"输入框 输入 "{{手机号}}"',
                        '"密码"输入框 输入 "{{登录密码}}"',
                    ],
                    "expected": ["登录成功"],
                },
                "updated_at": "2026-07-10 15:36:00",
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (root / "web" / "_index.yaml").write_text(
        yaml.safe_dump(
            {case_id: {"case_path": f"登录/{case_id}.yaml"}},
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return root


def test_case_types_and_listing(client, auth_headers):
    """类型、用例列表与输入参数解析正确。"""
    project = default_project(client, auth_headers)
    root = seed_case(project)
    try:
        base = f"/api/v1/projects/{project['id']}/test-cases"
        types = client.get(f"{base}/types", headers=auth_headers)
        assert types.status_code == 200, types.text
        assert types.json()["data"] == [{"name": "web", "count": 1}]

        cases = client.get(f"{base}?type=web", headers=auth_headers)
        assert cases.status_code == 200, cases.text
        item = cases.json()["data"][0]
        assert item["id"] == "case_abc123"
        assert item["title"] == "登录表单-正常登录"
        assert item["priority"] == "P0"
        assert item["module"] == "登录"
        assert item["inputs"] == ["手机号", "登录密码"]

        # 文件被删除但索引残留时，列表不再返回占位用例，类型计数同步归零
        (root / "web" / "登录" / "case_abc123.yaml").unlink()
        after_delete = client.get(f"{base}?type=web", headers=auth_headers)
        assert after_delete.status_code == 200, after_delete.text
        assert after_delete.json()["data"] == []
        types_after = client.get(f"{base}/types", headers=auth_headers)
        assert types_after.json()["data"] == [{"name": "web", "count": 0}]
    finally:
        import shutil

        shutil.rmtree(root, ignore_errors=True)


def test_case_yaml_content(client, auth_headers):
    """Yaml 面板可读取用例原文。"""
    project = default_project(client, auth_headers)
    root = seed_case(project)
    try:
        response = client.get(
            f"/api/v1/projects/{project['id']}/test-cases/web/case_abc123/yaml",
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["case_path"] == "登录/case_abc123.yaml"
        assert "case_title: 登录表单-正常登录" in data["content"]
    finally:
        import shutil

        shutil.rmtree(root, ignore_errors=True)


def test_case_missing_dir_and_invalid_type(client, auth_headers):
    """目录缺失、类型非法、用例不存在时返回可读错误。"""
    project = default_project(client, auth_headers)
    root = case_root(project)
    import shutil

    shutil.rmtree(root, ignore_errors=True)
    base = f"/api/v1/projects/{project['id']}/test-cases"

    missing = client.get(f"{base}?type=web", headers=auth_headers)
    assert missing.status_code == 404
    assert "AI-自动化测试用例" in missing.json()["message"]

    types = client.get(f"{base}/types", headers=auth_headers)
    assert types.status_code == 200
    assert types.json()["data"] == []

    root = seed_case(project)
    try:
        invalid = client.get(f"{base}?type=..%2Fetc", headers=auth_headers)
        assert invalid.status_code == 400

        missing_case = client.get(
            f"{base}/web/not_exist/yaml", headers=auth_headers
        )
        assert missing_case.status_code == 404
        assert "用例索引" in missing_case.json()["message"]
    finally:
        shutil.rmtree(root, ignore_errors=True)


MANUAL_DIR = "AI-测试用例"


def seed_manual_case(project: dict, module: str, filename: str) -> str:
    """在 AI-测试用例 下准备一条手工用例文件，返回工作空间相对路径。"""
    workspace = Path(project["workspace_path"])
    path = workspace / MANUAL_DIR / module / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\nconvert: uitest\n---\n\n## 占位用例\n", encoding="utf-8")
    return path.relative_to(workspace).as_posix()


def sync_payload(source_path: str, **overrides) -> dict:
    payload = {
        "source_path": source_path,
        "case_type": "uitest",
        "case_id": "cdee446f8170470fad3e8dae4320a87a",
        "case_title": "正常登录-有效手机号11位+正确密码",
        "case_priority": "P0",
        "case_precondition": "未登录态；APP 处于登录页",
        "platform": "",
        "steps": ['"账号"输入框 输入 "{{手机号}}"', '点击 "登录"按钮'],
        "expected": ["登录成功", "个人中心显示账号"],
    }
    payload.update(overrides)
    return payload


def test_sync_api_case_and_update_index(client, auth_headers):
    """apitest 落到 api 目录，重复同步覆盖索引而不是追加。"""
    project = default_project(client, auth_headers)
    source_path = seed_manual_case(project, "用户模块", "POST_user_login_测试用例.md")
    base = f"/api/v1/projects/{project['id']}/test-cases"
    root = case_root(project)
    case_id = "a1b2c3d4e5f647899aabbccddeeff001"
    payload = sync_payload(
        source_path,
        case_type="apitest",
        case_id=case_id,
        case_title="正常登录-有效账号密码登录成功",
        steps=[],
        request={
            "url": "{{api_project_url}}/user/login",
            "method": "POST",
            "headers": [
                {"name": "content-type", "value": "application/x-www-form-urlencoded", "desc": "表单格式"}
            ],
            "urlParams": [],
            "bodyParams": [{"name": "username", "value": "{{ 正确账号 }}", "desc": "已注册账号"}],
        },
    )
    try:
        first = client.post(f"{base}/sync", json=payload, headers=auth_headers)
        assert first.status_code == 200, first.text
        data = first.json()["data"]
        assert data["target_dir"] == "AI-自动化测试用例/api/用户模块"
        assert data["updated"] is False

        case_file = root / "api" / "用户模块" / f"{case_id}.yaml"
        assert case_file.is_file()
        content = yaml.safe_load(case_file.read_text(encoding="utf-8"))
        assert content["case_title"] == payload["case_title"]
        assert content["case_priority"] == "P0"
        assert content["case_content"]["request"] == payload["request"]
        assert "steps" not in content["case_content"]
        assert content["case_content"]["expected"] == payload["expected"]

        index = yaml.safe_load((root / "api" / "_index.yaml").read_text(encoding="utf-8"))
        entry = index[case_id]
        assert entry["case_path"] == f"用户模块/{case_id}.yaml"
        assert entry["case_type"] == "api"
        assert entry["case_title"] == payload["case_title"]
        assert entry["updated_at"]

        import time

        time.sleep(1.05)
        second = client.post(
            f"{base}/sync",
            json={**payload, "case_title": "正常登录-已更新", "case_priority": "P1"},
            headers=auth_headers,
        )
        assert second.status_code == 200, second.text
        assert second.json()["data"]["updated"] is True
        index = yaml.safe_load((root / "api" / "_index.yaml").read_text(encoding="utf-8"))
        assert list(index) == [case_id]
        assert index[case_id]["case_title"] == "正常登录-已更新"
        assert index[case_id]["case_priority"] == "P1"
        assert index[case_id]["updated_at"] > entry["updated_at"]

        listed = client.get(f"{base}?type=api", headers=auth_headers)
        assert listed.status_code == 200, listed.text
        assert [item["id"] for item in listed.json()["data"]] == [case_id]
    finally:
        import shutil

        shutil.rmtree(root, ignore_errors=True)


@pytest.mark.parametrize(
    ("platform", "target_type"),
    [("安卓", "app"), ("浏览器", "web"), ("", "ui")],
)
def test_sync_uitest_routes_by_platform(client, auth_headers, platform, target_type):
    """uitest 按平台落到 app / web / ui 目录。"""
    project = default_project(client, auth_headers)
    source_path = seed_manual_case(project, "个人中心", "登录页面_测试用例.md")
    case_id = hashlib.md5(target_type.encode("utf-8")).hexdigest()
    payload = sync_payload(source_path, case_id=case_id, platform=platform)
    base = f"/api/v1/projects/{project['id']}/test-cases"
    root = case_root(project)
    try:
        response = client.post(f"{base}/sync", json=payload, headers=auth_headers)
        assert response.status_code == 200, response.text
        assert response.json()["data"]["case_type"] == target_type
        assert (
            root / target_type / "个人中心" / f"{case_id}.yaml"
        ).is_file()
    finally:
        import shutil

        shutil.rmtree(root, ignore_errors=True)


def test_sync_rejects_invalid_source(client, auth_headers):
    """非 AI-测试用例 目录或非法类型时返回可读错误。"""
    project = default_project(client, auth_headers)
    base = f"/api/v1/projects/{project['id']}/test-cases"
    outside = "AI-自动化测试用例/web/_index.yaml"
    response = client.post(
        f"{base}/sync",
        json=sync_payload(outside),
        headers=auth_headers,
    )
    assert response.status_code in {400, 404}

    source_path = seed_manual_case(project, "个人中心", "登录页面_测试用例.md")
    invalid = client.post(
        f"{base}/sync",
        json=sync_payload(source_path, case_type="uitest2"),
        headers=auth_headers,
    )
    assert invalid.status_code == 400
