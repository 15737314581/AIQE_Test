"""文件树与内容预览接口测试：排序、过滤、递归、路径安全、内容读取。"""

from pathlib import Path

from app.core.config import settings


def create_project(client, auth_headers, name: str = "文件树项目") -> dict:
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "workspace_path": "", "description": "文件树测试"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    return response.json()["data"]


def get_tree(client, auth_headers, project_id: int, path: str = ""):
    return client.get(
        f"/api/v1/projects/{project_id}/files",
        params={"path": path},
        headers=auth_headers,
    )


def get_content(client, auth_headers, project_id: int, path: str):
    return client.get(
        f"/api/v1/projects/{project_id}/files/content",
        params={"path": path},
        headers=auth_headers,
    )


def test_file_tree_root(client, auth_headers):
    """根目录树：返回预置一级目录，节点字段完整，目录排在文件之前。"""
    project = create_project(client, auth_headers)
    root = Path(project["workspace_path"])
    (root / "z说明.txt").write_text("文件排最后", encoding="utf-8")
    (root / "a说明.md").write_text("文件排最后", encoding="utf-8")

    response = get_tree(client, auth_headers, project["id"])
    assert response.status_code == 200

    data = response.json()["data"]
    assert data["project_id"] == project["id"]
    assert data["workspace_path"] == str(root)
    assert data["workspace_root"] == str(settings.workspace_root_path)

    tree = data["tree"]
    assert tree["name"] == root.name
    assert tree["type"] == "directory"
    assert tree["rel_path"] == ""
    assert tree["extension"] == ""
    assert tree["size"] == 0

    names = [child["name"] for child in tree["children"]]
    dir_names = [child["name"] for child in tree["children"] if child["type"] == "directory"]
    file_names = [child["name"] for child in tree["children"] if child["type"] == "file"]

    # 目录全部在文件之前，且各自按名称排序
    assert names == dir_names + file_names
    assert dir_names == sorted(dir_names)
    assert file_names == ["a说明.md", "z说明.txt"]
    assert set(dir_names) == set(settings.workspace_default_dirs)

    first_dir = tree["children"][0]
    assert first_dir["rel_path"] == first_dir["name"]
    assert first_dir["parent_path"] == str(root)
    assert first_dir["children"] == []

    md_node = next(item for item in tree["children"] if item["name"] == "a说明.md")
    assert md_node["extension"] == "md"
    assert md_node["size"] > 0
    assert md_node["children"] == []


def test_file_tree_filters_hidden_and_symlink(client, auth_headers):
    """隐藏文件与符号链接不返回。"""
    project = create_project(client, auth_headers)
    root = Path(project["workspace_path"])
    (root / ".hidden").mkdir()
    (root / ".env").write_text("SECRET=1", encoding="utf-8")
    (root / "可见目录").mkdir()
    (root / "可见文件.txt").write_text("hello", encoding="utf-8")

    outside = settings.workspace_root_path / "outside"
    outside.mkdir(parents=True, exist_ok=True)
    link = root / "外链"
    link.symlink_to(outside, target_is_directory=True)

    tree = get_tree(client, auth_headers, project["id"]).json()["data"]["tree"]
    names = [child["name"] for child in tree["children"]]

    assert ".hidden" not in names
    assert ".env" not in names
    assert "外链" not in names
    assert "可见目录" in names
    assert "可见文件.txt" in names


def test_file_tree_sub_directory(client, auth_headers):
    """传 path 时以该目录为根返回子树，且只递归该目录。"""
    project = create_project(client, auth_headers)
    root = Path(project["workspace_path"])
    target = root / "AI-测试用例" / "子目录A"
    target.mkdir(parents=True, exist_ok=True)
    (target / "用例.md").write_text("用例内容", encoding="utf-8")
    (root / "AI-测试用例" / "同级.md").write_text("同级", encoding="utf-8")

    response = get_tree(client, auth_headers, project["id"], "AI-测试用例")
    assert response.status_code == 200

    tree = response.json()["data"]["tree"]
    assert tree["name"] == "AI-测试用例"
    assert tree["rel_path"] == "AI-测试用例"
    assert [child["name"] for child in tree["children"]] == ["子目录A", "同级.md"]

    sub = get_tree(client, auth_headers, project["id"], "AI-测试用例/子目录A").json()["data"]["tree"]
    assert sub["rel_path"] == "AI-测试用例/子目录A"
    assert [child["name"] for child in sub["children"]] == ["用例.md"]


def test_file_tree_rejects_traversal(client, auth_headers):
    """目录穿越与绝对路径 → 400；不存在路径 → 404。"""
    project = create_project(client, auth_headers)

    for path in ("../..", "/etc", "AI-测试用例/../../.."):
        response = get_tree(client, auth_headers, project["id"], path)
        assert response.status_code == 400, path

    missing = get_tree(client, auth_headers, project["id"], "不存在的目录")
    assert missing.status_code == 404
    assert "路径不存在" in missing.json()["message"]


def test_file_tree_missing_project(client, auth_headers):
    """项目不存在 → 404。"""
    assert get_tree(client, auth_headers, 999999).status_code == 404


def test_read_text_content(client, auth_headers):
    """文本文件返回内容与元信息。"""
    project = create_project(client, auth_headers)
    root = Path(project["workspace_path"])
    file = root / "AI-测试用例" / "示例.md"
    file.write_text("# 标题\n内容", encoding="utf-8")

    response = get_content(client, auth_headers, project["id"], "AI-测试用例/示例.md")
    assert response.status_code == 200

    data = response.json()["data"]
    assert data["name"] == "示例.md"
    assert data["rel_path"] == "AI-测试用例/示例.md"
    assert data["extension"] == "md"
    assert data["is_binary"] is False
    assert data["content"] == "# 标题\n内容"
    assert data["size"] == file.stat().st_size


def test_read_binary_content(client, auth_headers):
    """二进制文件返回 is_binary=True，content 为空。"""
    project = create_project(client, auth_headers)
    file = Path(project["workspace_path"]) / "数据.bin"
    file.write_bytes(b"\x00\x01\x02\x03")

    data = get_content(client, auth_headers, project["id"], "数据.bin").json()["data"]
    assert data["is_binary"] is True
    assert data["content"] is None


def test_read_content_oversize(client, auth_headers):
    """超过 512KB 的文件 → 413。"""
    project = create_project(client, auth_headers)
    file = Path(project["workspace_path"]) / "大文件.txt"
    file.write_bytes(b"a" * (512 * 1024 + 1))

    response = get_content(client, auth_headers, project["id"], "大文件.txt")
    assert response.status_code == 413
    assert "无法预览" in response.json()["message"]


def test_read_content_errors(client, auth_headers):
    """目录、缺失文件、越界路径均报错。"""
    project = create_project(client, auth_headers)

    directory = get_content(client, auth_headers, project["id"], "AI-测试用例")
    assert directory.status_code == 400
    assert "不是文件" in directory.json()["message"]

    missing = get_content(client, auth_headers, project["id"], "不存在.txt")
    assert missing.status_code == 404

    traversal = get_content(client, auth_headers, project["id"], "../../etc/passwd")
    assert traversal.status_code == 400


def test_files_require_token(client):
    """未携带 token → 401。"""
    assert client.get("/api/v1/projects/1/files").status_code == 401
    assert (
        client.get("/api/v1/projects/1/files/content", params={"path": "a.txt"}).status_code
        == 401
    )
    assert client.post("/api/v1/projects/1/workspace/init").status_code == 401


def test_init_workspace_restores_preset_dirs(client, auth_headers):
    """初始化预置目录：删除后调用可恢复。"""
    project = create_project(client, auth_headers)
    root = Path(project["workspace_path"])
    removed = root / settings.workspace_default_dirs[0]
    removed.rmdir()
    assert not removed.exists()

    response = client.post(
        f"/api/v1/projects/{project['id']}/workspace/init", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["message"] == "预置目录已初始化"
    assert removed.is_dir()
