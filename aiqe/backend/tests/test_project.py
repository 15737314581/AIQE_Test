"""项目中心接口测试：列表、新建、详情、编辑、软删除、工作空间扫描。"""

import shutil
from pathlib import Path

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.modules.project.models import Project


def new_project_payload(**overrides) -> dict:
    payload = {
        "name": "回归测试项目",
        "workspace_path": "",
        "description": "用于接口测试的项目",
    }
    payload.update(overrides)
    return payload


def find_default_project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def create_project(client, auth_headers, **overrides) -> dict:
    response = client.post(
        "/api/v1/projects", json=new_project_payload(**overrides), headers=auth_headers
    )
    assert response.status_code == 200
    return response.json()["data"]


def test_list_projects_only_active(client, auth_headers):
    """列表默认只有种子默认项目，且启用、带默认标识。"""
    response = client.get("/api/v1/projects", headers=auth_headers)
    assert response.status_code == 200

    items = response.json()["data"]
    assert len(items) == 1
    assert items[0]["name"] == "默认项目"
    assert items[0]["is_default"] is True
    assert items[0]["is_active"] is True
    assert items[0]["workspace_path"] == str(settings.workspace_root_path / "默认项目")
    assert Path(items[0]["workspace_path"]).is_dir()


def test_create_project_default_and_custom_workspace(client, auth_headers):
    """未填目录时落到 workspace/{项目名称} 并建目录；绝对路径按入参保存。"""
    without_path = create_project(client, auth_headers, name="接口自动化项目")
    assert without_path["workspace_path"] == str(
        settings.workspace_root_path / "接口自动化项目"
    )
    assert Path(without_path["workspace_path"]).is_dir()
    assert without_path["is_default"] is False
    assert without_path["is_active"] is True

    custom_dir = settings.workspace_root_path / "custom" / "dir"
    with_path = create_project(
        client,
        auth_headers,
        name="带目录项目",
        workspace_path=str(custom_dir),
        description="自定义目录",
    )
    assert with_path["workspace_path"] == str(custom_dir)
    assert custom_dir.is_dir()
    assert with_path["description"] == "自定义目录"

    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    # 默认项目置顶，其余按创建时间正序
    assert [item["name"] for item in items] == ["默认项目", "接口自动化项目", "带目录项目"]


def test_create_project_initializes_workspace_tree(client, auth_headers):
    """新建项目后自动创建配置文件中预置的一级目录。"""
    project = create_project(client, auth_headers, name="目录树项目")
    root = Path(project["workspace_path"])
    preset = settings.workspace_default_dirs

    assert preset
    for name in preset:
        assert (root / name).is_dir()


def test_scan_workspace_directories(client, auth_headers):
    """扫描接口只返回一、二级目录，文件与三级目录不返回。"""
    project = create_project(client, auth_headers, name="扫描项目")
    root = Path(project["workspace_path"])
    (root / "自定义一级" / "二级A").mkdir(parents=True)
    (root / "自定义一级" / "二级B" / "三级").mkdir(parents=True)
    (root / "说明.txt").write_text("文件不参与扫描", encoding="utf-8")

    response = client.get(
        f"/api/v1/projects/{project['id']}/workspace", headers=auth_headers
    )
    assert response.status_code == 200

    data = response.json()["data"]
    assert data["project_id"] == project["id"]
    assert data["workspace_path"] == str(root)
    assert data["workspace_root"] == str(settings.workspace_root_path)

    names = [item["name"] for item in data["directories"]]
    assert names == sorted(names)
    assert set(names) == set(settings.workspace_default_dirs) | {"自定义一级"}

    custom = next(item for item in data["directories"] if item["name"] == "自定义一级")
    assert [child["name"] for child in custom["children"]] == ["二级A", "二级B"]
    assert all(child["children"] == [] for child in custom["children"])


def test_scan_workspace_missing_dir(client, auth_headers):
    """工作空间目录不存在 → 404；项目不存在 → 404。"""
    project = create_project(client, auth_headers, name="目录丢失项目")
    shutil.rmtree(project["workspace_path"])

    response = client.get(
        f"/api/v1/projects/{project['id']}/workspace", headers=auth_headers
    )
    assert response.status_code == 404
    assert "工作空间目录不存在" in response.json()["message"]

    missing = client.get("/api/v1/projects/999999/workspace", headers=auth_headers)
    assert missing.status_code == 404


def test_create_project_duplicate_name(client, auth_headers):
    """同名项目（未删除范围内）不允许重复创建 → 400。"""
    create_project(client, auth_headers, name="唯一名称")
    response = client.post(
        "/api/v1/projects",
        json=new_project_payload(name="唯一名称"),
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert response.json()["message"] == "该项目名称已存在"


def test_create_project_invalid_payload(client, auth_headers):
    """名称为空、目录超长 → 422。"""
    empty_name = client.post(
        "/api/v1/projects", json=new_project_payload(name="   "), headers=auth_headers
    )
    assert empty_name.status_code == 422

    long_path = client.post(
        "/api/v1/projects",
        json=new_project_payload(name="超长目录", workspace_path="a" * 201),
        headers=auth_headers,
    )
    assert long_path.status_code == 422
    assert "工作空间目录" in long_path.json()["message"]


def test_project_detail(client, auth_headers):
    """详情：存在返回，不存在 404。"""
    project = create_project(client, auth_headers, name="详情项目")

    response = client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"]["name"] == "详情项目"

    missing = client.get("/api/v1/projects/999999", headers=auth_headers)
    assert missing.status_code == 404
    assert missing.json()["message"] == "项目不存在或已被删除"


def test_update_project(client, auth_headers):
    """编辑名称/描述/目录成功；同名冲突 400；不存在 404。"""
    project = create_project(client, auth_headers, name="待改名项目")
    create_project(client, auth_headers, name="已占用名称")

    renamed_dir = settings.workspace_root_path / "renamed"
    updated = client.put(
        f"/api/v1/projects/{project['id']}",
        json={
            "name": "改名后的项目",
            "workspace_path": str(renamed_dir),
            "description": "更新后的描述",
        },
        headers=auth_headers,
    )
    assert updated.status_code == 200
    data = updated.json()["data"]
    assert data["name"] == "改名后的项目"
    assert data["workspace_path"] == str(renamed_dir)
    assert renamed_dir.is_dir()
    assert data["description"] == "更新后的描述"

    duplicate = client.put(
        f"/api/v1/projects/{project['id']}",
        json={"name": "已占用名称"},
        headers=auth_headers,
    )
    assert duplicate.status_code == 400

    missing = client.put(
        "/api/v1/projects/999999",
        json={"name": "不存在项目"},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_update_default_project_forbidden(client, auth_headers):
    """默认项目禁止编辑 → 403。"""
    default_project = find_default_project(client, auth_headers)
    response = client.put(
        f"/api/v1/projects/{default_project['id']}",
        json={"name": "试图修改默认项目"},
        headers=auth_headers,
    )
    assert response.status_code == 403
    assert response.json()["message"] == "默认项目不允许编辑"


def test_list_hides_inactive_project(client, auth_headers):
    """停用项目不出现在列表中，但详情仍可查询。"""
    project = create_project(client, auth_headers, name="待停用项目")

    disabled = client.put(
        f"/api/v1/projects/{project['id']}",
        json={"name": project["name"], "is_active": False},
        headers=auth_headers,
    )
    assert disabled.status_code == 200
    assert disabled.json()["data"]["is_active"] is False

    names = [
        item["name"]
        for item in client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    ]
    assert "待停用项目" not in names
    assert client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers).status_code == 200


def test_delete_project_soft(client, auth_headers):
    """删除为软删除：列表与详情不可见，数据库仍保留记录。"""
    project = create_project(client, auth_headers, name="待删除项目")

    deleted = client.delete(f"/api/v1/projects/{project['id']}", headers=auth_headers)
    assert deleted.status_code == 200
    assert deleted.json()["message"] == "项目已删除"

    names = [
        item["name"]
        for item in client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    ]
    assert "待删除项目" not in names
    assert client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers).status_code == 404
    assert (
        client.delete(f"/api/v1/projects/{project['id']}", headers=auth_headers).status_code
        == 404
    )

    with SessionLocal() as db:
        row = db.scalar(select(Project).where(Project.id == project["id"]))
        assert row is not None
        assert row.is_deleted is True


def test_delete_default_project_forbidden(client, auth_headers):
    """默认项目禁止删除 → 403。"""
    default_project = find_default_project(client, auth_headers)
    response = client.delete(
        f"/api/v1/projects/{default_project['id']}", headers=auth_headers
    )
    assert response.status_code == 403
    assert response.json()["message"] == "默认项目不允许删除"


def test_projects_require_token(client):
    """未携带 token 访问项目接口 → 401。"""
    for method, url in (
        ("get", "/api/v1/projects"),
        ("post", "/api/v1/projects"),
        ("get", "/api/v1/projects/1"),
        ("get", "/api/v1/projects/1/workspace"),
        ("put", "/api/v1/projects/1"),
        ("delete", "/api/v1/projects/1"),
    ):
        response = getattr(client, method)(url)
        assert response.status_code == 401
