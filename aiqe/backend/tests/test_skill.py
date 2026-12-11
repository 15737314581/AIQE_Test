"""Skill 中心接口测试：列表、新增、查看、删除、上传、项目隔离。"""

import io
import zipfile
from pathlib import Path


def _default_project(client, auth_headers):
    response = client.get("/api/v1/projects", headers=auth_headers)
    return response.json()["data"][0]


def test_skill_list_empty(client, auth_headers):
    """新项目 .aiqe/skills 不存在时返回空列表。"""
    project = _default_project(client, auth_headers)
    response = client.get(
        "/api/v1/skills", params={"project_id": project["id"]}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["data"] == {"total": 0, "items": []}


def test_skill_create_and_file(client, auth_headers):
    """新增后目录与 SKILL.md 真实落盘，列表与详情可读。"""
    project = _default_project(client, auth_headers)
    payload = {
        "project_id": project["id"],
        "name": "代码审查助手",
        "description": "审查代码风格与潜在缺陷",
        "content": "## 使用步骤\n1. 读取文件\n2. 给出建议",
    }
    response = client.post("/api/v1/skills", json=payload, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()["data"]
    assert body["name"] == "代码审查助手"
    assert body["description"] == "审查代码风格与潜在缺陷"

    skill_dir = Path(project["workspace_path"]) / ".aiqe" / "skills" / "代码审查助手"
    md_file = skill_dir / "SKILL.md"
    assert md_file.is_file()
    text = md_file.read_text(encoding="utf-8")
    assert "name:" in text and "## 使用步骤" in text

    listed = client.get(
        "/api/v1/skills", params={"project_id": project["id"]}, headers=auth_headers
    ).json()["data"]
    assert listed["total"] == 1
    assert listed["items"][0]["dir_name"] == "代码审查助手"

    detail = client.get(
        "/api/v1/skills/代码审查助手",
        params={"project_id": project["id"]},
        headers=auth_headers,
    ).json()["data"]
    assert "读取文件" in detail["content"]


def test_skill_duplicate_and_invalid_name(client, auth_headers):
    """重名返回 409，非法目录名返回 422。"""
    project = _default_project(client, auth_headers)
    base = {"project_id": project["id"], "description": "", "content": ""}
    first = client.post(
        "/api/v1/skills", json={**base, "name": "demo"}, headers=auth_headers
    )
    assert first.status_code == 200

    again = client.post(
        "/api/v1/skills", json={**base, "name": "demo"}, headers=auth_headers
    )
    assert again.status_code == 409

    bad = client.post(
        "/api/v1/skills", json={**base, "name": "../escape"}, headers=auth_headers
    )
    assert bad.status_code == 422


def test_skill_update_content(client, auth_headers):
    """保存正文后 SKILL.md 被改写，front matter 中的名称与说明保留。"""
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/skills",
        json={
            "project_id": project["id"],
            "name": "可编辑技能",
            "description": "保留说明",
            "content": "旧正文",
        },
        headers=auth_headers,
    )
    md_file = (
        Path(project["workspace_path"]) / ".aiqe" / "skills" / "可编辑技能" / "SKILL.md"
    )
    before = md_file.stat().st_mtime

    response = client.put(
        "/api/v1/skills/可编辑技能",
        json={"project_id": project["id"], "content": "## 新正文\n- 第一步"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["description"] == "保留说明"
    assert "新正文" in data["content"]

    text = md_file.read_text(encoding="utf-8")
    assert 'name: "可编辑技能"' in text
    assert 'description: "保留说明"' in text
    assert "新正文" in text and "旧正文" not in text
    assert md_file.stat().st_mtime >= before

    # 传 description 时同步更新 front matter
    changed = client.put(
        "/api/v1/skills/可编辑技能",
        json={"project_id": project["id"], "content": "## 新正文", "description": "新的说明"},
        headers=auth_headers,
    ).json()["data"]
    assert changed["description"] == "新的说明"
    assert 'description: "新的说明"' in md_file.read_text(encoding="utf-8")

    missing = client.put(
        "/api/v1/skills/不存在的技能",
        json={"project_id": project["id"], "content": "x"},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_skill_delete_removes_dir(client, auth_headers):
    """删除后整个目录消失，再次删除返回 404。"""
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/skills",
        json={"project_id": project["id"], "name": "临时技能", "description": "", "content": ""},
        headers=auth_headers,
    )
    skill_dir = Path(project["workspace_path"]) / ".aiqe" / "skills" / "临时技能"
    assert skill_dir.is_dir()

    response = client.delete(
        "/api/v1/skills/临时技能",
        params={"project_id": project["id"]},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert not skill_dir.exists()

    missing = client.delete(
        "/api/v1/skills/临时技能",
        params={"project_id": project["id"]},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def _zip_bytes(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buffer.getvalue()


def test_skill_upload_zip(client, auth_headers):
    """上传 zip 后解压到 .aiqe/skills，返回新增 Skill 列表。"""
    project = _default_project(client, auth_headers)
    data = _zip_bytes(
        {
            "api-review/SKILL.md": "---\nname: api-review\ndescription: 接口审查\n---\n\n正文",
            "api-review/example.md": "# 示例",
            "__MACOSX/._SKILL.md": "junk",
        }
    )
    response = client.post(
        "/api/v1/skills/upload",
        params={"project_id": project["id"]},
        files={"file": ("skills.zip", data, "application/zip")},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["created"] == ["api-review"]

    target = Path(project["workspace_path"]) / ".aiqe" / "skills" / "api-review"
    assert (target / "SKILL.md").is_file()
    assert (target / "example.md").is_file()


def test_skill_upload_rejects_traversal_and_non_zip(client, auth_headers):
    """非法路径与非 zip 文件被拒绝。"""
    project = _default_project(client, auth_headers)
    evil = _zip_bytes({"../evil/SKILL.md": "x"})
    traversal = client.post(
        "/api/v1/skills/upload",
        params={"project_id": project["id"]},
        files={"file": ("evil.zip", evil, "application/zip")},
        headers=auth_headers,
    )
    assert traversal.status_code == 400

    not_zip = client.post(
        "/api/v1/skills/upload",
        params={"project_id": project["id"]},
        files={"file": ("a.txt", b"hello", "text/plain")},
        headers=auth_headers,
    )
    assert not_zip.status_code == 400


def test_skill_isolated_by_project(client, auth_headers):
    """Skill 只属于当前项目，切到另一个项目列表为空。"""
    project = _default_project(client, auth_headers)
    client.post(
        "/api/v1/skills",
        json={"project_id": project["id"], "name": "only-a", "description": "", "content": ""},
        headers=auth_headers,
    )
    created = client.post(
        "/api/v1/projects", json={"name": "Skill隔离项目"}, headers=auth_headers
    ).json()["data"]

    other = client.get(
        "/api/v1/skills", params={"project_id": created["id"]}, headers=auth_headers
    ).json()["data"]
    assert other["total"] == 0


def test_skill_requires_login(client):
    """未登录访问返回 401。"""
    response = client.get("/api/v1/skills", params={"project_id": 1})
    assert response.status_code == 401
