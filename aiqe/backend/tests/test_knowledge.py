"""知识库接口测试：目录树、文件列表、新建文件夹、上传、搜索、预览与删除。"""

import uuid
from pathlib import Path


def create_project(client, auth_headers, name: str | None = None) -> dict:
    # 每个用例使用独立项目目录，避免同一工作空间下的文件互相干扰
    project_name = name or f"知识库项目-{uuid.uuid4().hex[:8]}"
    response = client.post(
        "/api/v1/projects",
        json={"name": project_name, "workspace_path": "", "description": "知识库测试"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    return response.json()["data"]


def list_dir(client, auth_headers, project_id: int, path: str = ""):
    return client.get(
        "/api/v1/knowledge",
        params={"project_id": project_id, "path": path},
        headers=auth_headers,
    )


def get_tree(client, auth_headers, project_id: int):
    return client.get(
        "/api/v1/knowledge/tree",
        params={"project_id": project_id},
        headers=auth_headers,
    )


def create_folder(client, auth_headers, project_id: int, parent_path: str, name: str):
    return client.post(
        "/api/v1/knowledge/folders",
        json={"project_id": project_id, "parent_path": parent_path, "name": name},
        headers=auth_headers,
    )


def test_knowledge_requires_login(client):
    """未登录不可访问知识库。"""
    assert client.get("/api/v1/knowledge", params={"project_id": 1}).status_code == 401


def test_root_auto_created_and_empty(client, auth_headers):
    """首次访问自动创建 AI-知识库 目录，列表为空且面包屑含根目录。"""
    project = create_project(client, auth_headers)
    response = list_dir(client, auth_headers, project["id"])
    assert response.status_code == 200

    data = response.json()["data"]
    assert data["path"] == ""
    assert data["folders"] == []
    assert data["files"] == []
    assert data["breadcrumbs"] == [{"name": "AI-知识库", "path": ""}]
    assert (Path(project["workspace_path"]) / "AI-知识库").is_dir()


def test_create_folder_and_tree(client, auth_headers):
    """新建文件夹后：当前列表可见、文件夹树与磁盘同步。"""
    project = create_project(client, auth_headers)
    created = create_folder(client, auth_headers, project["id"], "", "接口文档")
    assert created.status_code == 200
    assert created.json()["data"] == {"name": "接口文档", "path": "接口文档"}

    listing = list_dir(client, auth_headers, project["id"]).json()["data"]
    assert [item["name"] for item in listing["folders"]] == ["接口文档"]
    assert listing["files"] == []

    tree = get_tree(client, auth_headers, project["id"]).json()["data"]
    assert tree["name"] == "AI-知识库"
    assert tree["path"] == ""
    assert [item["name"] for item in tree["children"]] == ["接口文档"]

    disk = Path(project["workspace_path"]) / "AI-知识库" / "接口文档"
    assert disk.is_dir()


def test_upload_file_and_enter_subfolder(client, auth_headers):
    """上传文档到子文件夹：根目录只看到文件夹，进入后能看到文件。"""
    project = create_project(client, auth_headers)
    create_folder(client, auth_headers, project["id"], "", "接口文档")

    response = client.post(
        "/api/v1/knowledge/upload",
        data={"project_id": str(project["id"]), "parent_path": "接口文档"},
        files=[("files", ("登录接口.md", "# 登录接口\n".encode("utf-8"), "text/markdown"))],
        headers=auth_headers,
    )
    assert response.status_code == 200
    saved = response.json()["data"]
    assert saved[0]["name"] == "登录接口.md"
    assert saved[0]["path"] == "接口文档/登录接口.md"
    assert saved[0]["extension"] == "md"

    root_listing = list_dir(client, auth_headers, project["id"]).json()["data"]
    assert [item["name"] for item in root_listing["folders"]] == ["接口文档"]
    assert root_listing["files"] == []

    sub_listing = list_dir(client, auth_headers, project["id"], "接口文档").json()["data"]
    assert sub_listing["path"] == "接口文档"
    assert sub_listing["breadcrumbs"] == [
        {"name": "AI-知识库", "path": ""},
        {"name": "接口文档", "path": "接口文档"},
    ]
    assert [item["name"] for item in sub_listing["files"]] == ["登录接口.md"]
    assert (Path(project["workspace_path"]) / "AI-知识库" / "接口文档" / "登录接口.md").is_file()


def test_duplicate_folder_rejected(client, auth_headers):
    """同名文件夹返回 400。"""
    project = create_project(client, auth_headers)
    assert create_folder(client, auth_headers, project["id"], "", "重复目录").status_code == 200
    duplicated = create_folder(client, auth_headers, project["id"], "", "重复目录")
    assert duplicated.status_code == 400
    assert "已存在" in duplicated.json()["message"]


def test_path_traversal_blocked(client, auth_headers):
    """禁止通过 ../ 访问知识库之外的工作空间内容。"""
    project = create_project(client, auth_headers)
    assert list_dir(client, auth_headers, project["id"], "../").status_code == 400
    assert (
        create_folder(client, auth_headers, project["id"], "../", "越界目录").status_code == 400
    )


def test_missing_folder_and_project(client, auth_headers):
    """不存在的文件夹返回 404，不存在的项目返回 404。"""
    project = create_project(client, auth_headers)
    missing = list_dir(client, auth_headers, project["id"], "不存在的目录")
    assert missing.status_code == 404
    assert missing.json()["message"] == "知识库文件夹不存在"

    assert list_dir(client, auth_headers, 999999).status_code == 404


def test_upload_to_file_path_rejected(client, auth_headers):
    """目标路径不是文件夹时拒绝上传/新建。"""
    project = create_project(client, auth_headers)
    client.post(
        "/api/v1/knowledge/upload",
        data={"project_id": str(project["id"]), "parent_path": ""},
        files=[("files", ("说明.md", b"hello", "text/markdown"))],
        headers=auth_headers,
    )

    response = list_dir(client, auth_headers, project["id"], "说明.md")
    assert response.status_code == 400
    assert response.json()["message"] == "目标路径不是文件夹"


def upload_file(client, auth_headers, project_id: int, parent_path: str, name: str, raw: bytes):
    response = client.post(
        "/api/v1/knowledge/upload",
        data={"project_id": str(project_id), "parent_path": parent_path},
        files=[("files", (name, raw, "application/octet-stream"))],
        headers=auth_headers,
    )
    assert response.status_code == 200
    return response.json()["data"][0]


def test_read_text_content(client, auth_headers):
    """文本文件返回正文、编码与 is_binary=False。"""
    project = create_project(client, auth_headers)
    upload_file(client, auth_headers, project["id"], "", "说明.md", "# 知识库说明\n".encode("utf-8"))

    response = client.get(
        "/api/v1/knowledge/content",
        params={"project_id": project["id"], "path": "说明.md"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["name"] == "说明.md"
    assert data["is_binary"] is False
    assert data["content"] == "# 知识库说明\n"
    assert data["encoding"] == "utf-8"


def test_read_binary_content(client, auth_headers):
    """二进制文件不返回正文，is_binary=True。"""
    project = create_project(client, auth_headers)
    upload_file(client, auth_headers, project["id"], "", "logo.png", b"\x89PNG\r\n\x1a\n\x00\x01")

    response = client.get(
        "/api/v1/knowledge/content",
        params={"project_id": project["id"], "path": "logo.png"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["is_binary"] is True
    assert data["content"] is None


def test_search_files_recursively(client, auth_headers):
    """按文件名搜索包含子文件夹，且不区分大小写。"""
    project = create_project(client, auth_headers)
    create_folder(client, auth_headers, project["id"], "", "接口文档")
    upload_file(client, auth_headers, project["id"], "", "登录说明.md", b"root")
    upload_file(client, auth_headers, project["id"], "接口文档", "登录接口.md", b"sub")
    upload_file(client, auth_headers, project["id"], "接口文档", "其他.txt", b"other")
    upload_file(client, auth_headers, project["id"], "", "README.md", b"readme")

    def search(keyword: str):
        return client.get(
            "/api/v1/knowledge/search",
            params={"project_id": project["id"], "keyword": keyword},
            headers=auth_headers,
        )

    result = search("登录")
    assert result.status_code == 200
    paths = {item["path"] for item in result.json()["data"]}
    assert paths == {"登录说明.md", "接口文档/登录接口.md"}

    # 英文名不区分大小写
    assert [item["name"] for item in search("readme").json()["data"]] == ["README.md"]
    assert search("不存在").json()["data"] == []
    assert search("  ").json()["data"] == []


def test_download_file(client, auth_headers):
    """下载文件返回原始内容；文件夹拒绝下载。"""
    project = create_project(client, auth_headers)
    upload_file(client, auth_headers, project["id"], "", "说明.md", b"hello knowledge")
    create_folder(client, auth_headers, project["id"], "", "资料")

    response = client.get(
        "/api/v1/knowledge/download",
        params={"project_id": project["id"], "path": "说明.md"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.content == b"hello knowledge"
    assert "attachment" in response.headers["content-disposition"]

    folder = client.get(
        "/api/v1/knowledge/download",
        params={"project_id": project["id"], "path": "资料"},
        headers=auth_headers,
    )
    assert folder.status_code == 400


def test_delete_file_and_folder(client, auth_headers):
    """删除后列表与磁盘同步消失；根目录与不存在路径被拒绝。"""
    project = create_project(client, auth_headers)
    upload_file(client, auth_headers, project["id"], "", "待删除.md", b"bye")
    create_folder(client, auth_headers, project["id"], "", "待删除目录")

    deleted = client.delete(
        "/api/v1/knowledge",
        params={"project_id": project["id"], "path": "待删除.md"},
        headers=auth_headers,
    )
    assert deleted.status_code == 200
    assert list_dir(client, auth_headers, project["id"]).json()["data"]["files"] == []
    assert not (Path(project["workspace_path"]) / "AI-知识库" / "待删除.md").exists()

    deleted_dir = client.delete(
        "/api/v1/knowledge",
        params={"project_id": project["id"], "path": "待删除目录"},
        headers=auth_headers,
    )
    assert deleted_dir.status_code == 200
    assert list_dir(client, auth_headers, project["id"]).json()["data"]["folders"] == []

    root_delete = client.delete(
        "/api/v1/knowledge",
        params={"project_id": project["id"], "path": ""},
        headers=auth_headers,
    )
    assert root_delete.status_code == 400

    missing = client.delete(
        "/api/v1/knowledge",
        params={"project_id": project["id"], "path": "不存在.md"},
        headers=auth_headers,
    )
    assert missing.status_code == 404
