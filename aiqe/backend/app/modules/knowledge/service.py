"""知识库业务逻辑：目录树、文件列表、新建文件夹与上传。

所有路径均相对于知识库根目录（工作空间下的 AI-知识库），复用工作空间文件工具做安全校验。
"""

from pathlib import Path

from app.core.exceptions import AppError
from app.modules.project.files import _node, build_file_tree, read_file_content, resolve_safe_path
from app.modules.project.operations import create_directory, delete_entry, save_uploads
from app.modules.project.workspace import ensure_dir

# 知识库根目录名称：固定放在项目工作空间下
KNOWLEDGE_DIR_NAME = "AI-知识库"


def _normalize_rel(path: str | None) -> str:
    """统一相对路径分隔符并去掉首尾斜杠。"""
    return (path or "").strip().replace("\\", "/").strip("/")


def knowledge_root(workspace_path: str) -> Path:
    """返回知识库根目录（不存在时自动创建）。"""
    root = Path(workspace_path) / KNOWLEDGE_DIR_NAME
    ensure_dir(root)
    return root.resolve()


def _file_entry(node: dict) -> dict:
    """文件节点出参：只暴露知识库内相对路径。"""
    return {
        "name": node["name"],
        "path": node["rel_path"],
        "extension": node["extension"],
        "size": node["size"],
        "modified_at": node["modified_at"],
    }


def _folder_entry(node: dict) -> dict:
    return {"name": node["name"], "path": node["rel_path"]}


def _folder_tree(node: dict) -> dict:
    """只保留文件夹的递归树。"""
    return {
        "name": node["name"],
        "path": node["rel_path"],
        "children": [
            _folder_tree(child) for child in node["children"] if child["type"] == "directory"
        ],
    }


def _breadcrumbs(rel_path: str) -> list[dict]:
    """面包屑：首项为知识库根目录（path 为空字符串）。"""
    crumbs = [{"name": KNOWLEDGE_DIR_NAME, "path": ""}]
    current = ""
    for part in _normalize_rel(rel_path).split("/"):
        if not part:
            continue
        current = f"{current}/{part}" if current else part
        crumbs.append({"name": part, "path": current})
    return crumbs


def get_folder_tree(workspace_path: str) -> dict:
    """知识库文件夹树（含根节点，不含文件）。"""
    root = knowledge_root(workspace_path)
    return _folder_tree(build_file_tree(root))


def list_directory(workspace_path: str, rel_path: str | None = "") -> dict:
    """列出当前文件夹下的子文件夹与文件。"""
    root = knowledge_root(workspace_path)
    target = resolve_safe_path(root, _normalize_rel(rel_path))
    if not target.exists():
        raise AppError(404, "知识库文件夹不存在")
    if not target.is_dir():
        raise AppError(400, "目标路径不是文件夹")

    node = build_file_tree(root, target)
    children = node["children"]
    return {
        "path": node["rel_path"],
        "breadcrumbs": _breadcrumbs(node["rel_path"]),
        "folders": [_folder_entry(item) for item in children if item["type"] == "directory"],
        "files": [_file_entry(item) for item in children if item["type"] == "file"],
    }


def create_folder(workspace_path: str, parent_path: str | None, name: str) -> dict:
    """在指定文件夹下新建子文件夹。"""
    root = knowledge_root(workspace_path)
    node = create_directory(root, _normalize_rel(parent_path), name)
    return _folder_entry(node)


def upload_files(
    workspace_path: str, parent_path: str | None, uploads: list[tuple[str, bytes]]
) -> list[dict]:
    """上传文件到指定文件夹；同名文件自动追加序号。"""
    root = knowledge_root(workspace_path)
    nodes = save_uploads(root, _normalize_rel(parent_path), uploads)
    return [_file_entry(node) for node in nodes]


def read_content(workspace_path: str, rel_path: str | None) -> dict:
    """读取文件内容：文本返回正文，二进制返回 is_binary=True。"""
    root = knowledge_root(workspace_path)
    return read_file_content(root, _normalize_rel(rel_path))


def resolve_download(workspace_path: str, rel_path: str | None) -> Path:
    """解析下载目标：仅允许知识库内的普通文件。"""
    root = knowledge_root(workspace_path)
    target = resolve_safe_path(root, _normalize_rel(rel_path))
    if not target.exists():
        raise AppError(404, "文件不存在")
    if not target.is_file():
        raise AppError(400, "文件夹不支持下载")
    return target


def delete_knowledge_entry(workspace_path: str, rel_path: str | None) -> None:
    """删除文件或文件夹；禁止删除知识库根目录。"""
    root = knowledge_root(workspace_path)
    rel = _normalize_rel(rel_path)
    if not rel:
        raise AppError(400, "不能删除知识库根目录")
    delete_entry(root, rel)


def search_files(workspace_path: str, keyword: str | None, limit: int = 200) -> list[dict]:
    """按文件名递归搜索知识库（含子文件夹），不区分大小写。"""
    text = (keyword or "").strip().lower()
    if not text:
        return []

    root = knowledge_root(workspace_path)
    results = []
    try:
        for entry in root.rglob("*"):
            if entry.is_symlink() or not entry.is_file():
                continue
            parts = entry.relative_to(root).parts
            if any(part.startswith(".") for part in parts):
                continue
            if text not in entry.name.lower():
                continue
            results.append(_file_entry(_node(entry, root)))
    except OSError as exc:
        raise AppError(500, f"知识库搜索失败：{exc}") from exc

    results.sort(key=lambda item: item["modified_at"], reverse=True)
    return results[:limit]
