"""文件常用操作接口测试：新建、保存、重命名、移动、删除、上传、下载与原始读取。"""

from pathlib import Path

from app.core.config import settings


def create_project(client, auth_headers, name: str = "文件操作项目") -> dict:
    response = client.post(
        "/api/v1/projects",
        json={"name": name, "workspace_path": "", "description": "文件操作测试"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    return response.json()["data"]


def post(client, auth_headers, project_id: int, action: str, payload: dict):
    return client.post(
        f"/api/v1/projects/{project_id}/files/{action}",
        json=payload,
        headers=auth_headers,
    )


def test_create_directory(client, auth_headers):
    """根目录与子目录下均可新建文件夹，重名报 400。"""
    project = create_project(client, auth_headers, "新建文件夹项目")
    pid = project["id"]
    root = Path(project["workspace_path"])

    response = post(client, auth_headers, pid, "mkdir", {"parent_path": "", "name": "新目录"})
    assert response.status_code == 200
    node = response.json()["data"]
    assert node["name"] == "新目录"
    assert node["type"] == "directory"
    assert node["rel_path"] == "新目录"
    assert (root / "新目录").is_dir()

    nested = post(
        client, auth_headers, pid, "mkdir", {"parent_path": "新目录", "name": "子目录"}
    )
    assert nested.status_code == 200
    assert nested.json()["data"]["rel_path"] == "新目录/子目录"

    conflict = post(client, auth_headers, pid, "mkdir", {"parent_path": "", "name": "新目录"})
    assert conflict.status_code == 400
    assert "已存在" in conflict.json()["message"]

    for bad in ("", "a/b", "..", ".hidden"):
        assert post(client, auth_headers, pid, "mkdir", {"parent_path": "", "name": bad}).status_code == 400


def test_create_file_auto_extension(client, auth_headers):
    """无扩展名自动补 .md；空内容生成默认标题。"""
    project = create_project(client, auth_headers, "新建文件项目")
    pid = project["id"]
    root = Path(project["workspace_path"])

    response = post(
        client, auth_headers, pid, "create", {"parent_path": "", "name": "测试点"}
    )
    assert response.status_code == 200
    node = response.json()["data"]
    assert node["name"] == "测试点.md"
    assert node["extension"] == "md"
    assert (root / "测试点.md").read_text(encoding="utf-8") == "# 测试点\n"

    with_content = post(
        client,
        auth_headers,
        pid,
        "create",
        {"parent_path": "", "name": "说明.txt", "content": "自定义内容"},
    )
    assert with_content.status_code == 200
    assert with_content.json()["data"]["name"] == "说明.txt"
    assert (root / "说明.txt").read_text(encoding="utf-8") == "自定义内容"

    conflict = post(
        client, auth_headers, pid, "create", {"parent_path": "", "name": "说明.txt"}
    )
    assert conflict.status_code == 400


def test_save_file_content(client, auth_headers):
    """保存成功写盘；目录 400；超过 512KB 返回 413。"""
    project = create_project(client, auth_headers, "保存文件项目")
    pid = project["id"]
    root = Path(project["workspace_path"])
    target = root / "AI-测试用例" / "保存.md"
    target.write_text("旧内容", encoding="utf-8")

    response = client.put(
        f"/api/v1/projects/{pid}/files/content",
        json={"path": "AI-测试用例/保存.md", "content": "# 新内容\n"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "文件已保存"
    assert target.read_text(encoding="utf-8") == "# 新内容\n"

    directory = client.put(
        f"/api/v1/projects/{pid}/files/content",
        json={"path": "AI-测试用例", "content": "x"},
        headers=auth_headers,
    )
    assert directory.status_code == 400

    oversize = client.put(
        f"/api/v1/projects/{pid}/files/content",
        json={"path": "AI-测试用例/保存.md", "content": "a" * (512 * 1024 + 1)},
        headers=auth_headers,
    )
    assert oversize.status_code == 413


def test_rename_entry(client, auth_headers):
    """重命名文件与文件夹，重名 400，根目录 400。"""
    project = create_project(client, auth_headers, "重命名项目")
    pid = project["id"]
    root = Path(project["workspace_path"])
    (root / "旧名.md").write_text("x", encoding="utf-8")
    (root / "旧目录").mkdir()
    (root / "占用.md").write_text("y", encoding="utf-8")

    response = post(
        client, auth_headers, pid, "rename", {"path": "旧名.md", "new_name": "新名.md"}
    )
    assert response.status_code == 200
    assert response.json()["data"]["rel_path"] == "新名.md"
    assert (root / "新名.md").is_file()

    renamed_dir = post(
        client, auth_headers, pid, "rename", {"path": "旧目录", "new_name": "新目录"}
    )
    assert renamed_dir.status_code == 200
    assert (root / "新目录").is_dir()

    conflict = post(
        client, auth_headers, pid, "rename", {"path": "新名.md", "new_name": "占用.md"}
    )
    assert conflict.status_code == 400

    assert (
        post(client, auth_headers, pid, "rename", {"path": "", "new_name": "根"}).status_code
        == 400
    )


def test_move_entry(client, auth_headers):
    """移动到目标目录后路径 = 目标目录/原名；自成子孙与同目录均报 400。"""
    project = create_project(client, auth_headers, "移动项目")
    pid = project["id"]
    root = Path(project["workspace_path"])
    (root / "移动.md").write_text("x", encoding="utf-8")
    (root / "移动目录" / "内部").mkdir(parents=True)
    (root / "移动目录" / "内部" / "a.md").write_text("a", encoding="utf-8")

    response = post(
        client,
        auth_headers,
        pid,
        "move",
        {"path": "移动.md", "target_dir": "AI-测试用例"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["rel_path"] == "AI-测试用例/移动.md"
    assert (root / "AI-测试用例" / "移动.md").is_file()

    into_child = post(
        client,
        auth_headers,
        pid,
        "move",
        {"path": "移动目录", "target_dir": "移动目录/内部"},
    )
    assert into_child.status_code == 400
    assert "子目录" in into_child.json()["message"]

    same_dir = post(
        client,
        auth_headers,
        pid,
        "move",
        {"path": "移动目录/内部/a.md", "target_dir": "移动目录/内部"},
    )
    assert same_dir.status_code == 400


def test_delete_entry(client, auth_headers):
    """删除文件与文件夹；预置一级目录 403；根目录 400。"""
    project = create_project(client, auth_headers, "删除项目")
    pid = project["id"]
    root = Path(project["workspace_path"])
    (root / "待删.md").write_text("x", encoding="utf-8")
    (root / "待删目录" / "子").mkdir(parents=True)

    response = client.delete(
        f"/api/v1/projects/{pid}/files",
        params={"path": "待删.md"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert not (root / "待删.md").exists()

    removed_dir = client.delete(
        f"/api/v1/projects/{pid}/files",
        params={"path": "待删目录"},
        headers=auth_headers,
    )
    assert removed_dir.status_code == 200
    assert not (root / "待删目录").exists()

    preset = settings.workspace_default_dirs[0]
    preset_response = client.delete(
        f"/api/v1/projects/{pid}/files",
        params={"path": preset},
        headers=auth_headers,
    )
    assert preset_response.status_code == 403
    assert "预置" in preset_response.json()["message"]
    assert (root / preset).is_dir()

    root_response = client.delete(
        f"/api/v1/projects/{pid}/files", params={"path": ""}, headers=auth_headers
    )
    assert root_response.status_code == 400


def test_upload_files(client, auth_headers):
    """多文件上传；同名自动改名为 (1)。"""
    project = create_project(client, auth_headers, "上传项目")
    pid = project["id"]
    root = Path(project["workspace_path"])
    (root / "AI-信息采集" / "同名.txt").write_text("旧", encoding="utf-8")

    response = client.post(
        f"/api/v1/projects/{pid}/files/upload",
        data={"parent_path": "AI-信息采集"},
        files=[
            ("files", ("同名.txt", b"new", "text/plain")),
            ("files", ("第二个.md", b"# two", "text/markdown")),
        ],
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert [item["name"] for item in data] == ["同名 (1).txt", "第二个.md"]
    assert (root / "AI-信息采集" / "同名 (1).txt").read_text(encoding="utf-8") == "new"
    assert (root / "AI-信息采集" / "第二个.md").read_text(encoding="utf-8") == "# two"


def test_download_file_and_directory(client, auth_headers):
    """单文件直接下载；目录打包 zip 且响应头为 attachment。"""
    project = create_project(client, auth_headers, "下载项目")
    pid = project["id"]
    root = Path(project["workspace_path"])
    (root / "下载.txt").write_text("下载内容", encoding="utf-8")
    (root / "下载目录").mkdir()
    (root / "下载目录" / "a.md").write_text("# a", encoding="utf-8")

    file_response = client.get(
        f"/api/v1/projects/{pid}/files/download",
        params={"path": "下载.txt"},
        headers=auth_headers,
    )
    assert file_response.status_code == 200
    assert file_response.content == "下载内容".encode("utf-8")
    assert "attachment" in file_response.headers["content-disposition"]

    zip_response = client.get(
        f"/api/v1/projects/{pid}/files/download",
        params={"path": "下载目录"},
        headers=auth_headers,
    )
    assert zip_response.status_code == 200
    assert zip_response.headers["content-type"] == "application/zip"
    assert zip_response.content[:2] == b"PK"

    missing = client.get(
        f"/api/v1/projects/{pid}/files/download",
        params={"path": "不存在"},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_read_raw_file(client, auth_headers):
    """图片原始字节返回 image/png，可被 <img> 直接使用。"""
    project = create_project(client, auth_headers, "原始读取项目")
    pid = project["id"]
    payload = b"\x89PNG\r\n\x1a\n" + b"0" * 16
    (Path(project["workspace_path"]) / "图片.png").write_bytes(payload)

    response = client.get(
        f"/api/v1/projects/{pid}/files/raw/图片.png",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == payload


def test_file_ops_require_token(client):
    """未登录时写操作与原始读取均 401。"""
    assert client.post("/api/v1/projects/1/files/mkdir", json={"name": "a"}).status_code == 401
    assert client.delete("/api/v1/projects/1/files", params={"path": "a"}).status_code == 401
    assert client.get("/api/v1/projects/1/files/raw/a.png").status_code == 401


def test_cookie_auth_for_inline_requests(client, login_user):
    """登录后下发的 Cookie 可用于图片 / iframe 等无法带 Header 的内嵌请求。"""
    assert login_user().status_code == 200
    assert client.cookies.get("aiqe_token")
    assert client.get("/api/v1/auth/me").status_code == 200


def test_session_sync_sets_cookie(client, auth_headers):
    """升级前已登录的会话可调用 /auth/session 补齐 Cookie。"""
    client.cookies.clear()
    response = client.post("/api/v1/auth/session", headers=auth_headers)
    assert response.status_code == 200
    assert client.cookies.get("aiqe_token")
    assert client.get("/api/v1/auth/me").status_code == 200
