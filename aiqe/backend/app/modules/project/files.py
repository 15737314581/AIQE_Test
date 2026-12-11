"""工作空间文件树与文件内容读取：包含路径安全校验。"""

import logging
import mimetypes
from pathlib import Path

from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

# 文件内容预览上限：512KB
MAX_PREVIEW_SIZE = 512 * 1024
# 原始文件（图片 / HTML 预览）读取上限：20MB
MAX_RAW_SIZE = 20 * 1024 * 1024
_BINARY_PROBE_SIZE = 8192


def resolve_safe_path(root: Path, rel_path: str | None) -> Path:
    """把工作空间内的相对路径解析为绝对路径，拦截目录穿越与绝对路径。"""
    base = Path(root).resolve()
    raw = (rel_path or "").strip().replace("\\", "/")
    if not raw or raw == ".":
        return base

    candidate = Path(raw)
    if candidate.is_absolute():
        raise AppError(400, "路径必须为工作空间内的相对路径")

    try:
        target = (base / candidate).resolve()
    except OSError as exc:
        raise AppError(400, "路径不合法") from exc

    if target != base and not target.is_relative_to(base):
        raise AppError(400, "路径越界：禁止访问工作空间之外的内容")
    return target


def _file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError as exc:
        logger.warning("文件信息读取失败，大小记为 0：%s（%s）", path, exc)
        return 0


def _modified_at(path: Path) -> int:
    """最后修改时间（毫秒时间戳），供前端展示；读取失败记 0。"""
    try:
        return int(path.stat().st_mtime * 1000)
    except OSError as exc:
        logger.warning("文件信息读取失败，修改时间记为 0：%s（%s）", path, exc)
        return 0


def _sort_key(entry: Path) -> tuple[int, str]:
    """文件夹在前、文件在后，同类型按名称排序。"""
    return (0 if entry.is_dir() else 1, entry.name)


def _node(path: Path, root: Path) -> dict:
    is_dir = path.is_dir()
    return {
        "name": path.name,
        "type": "directory" if is_dir else "file",
        "extension": "" if is_dir else path.suffix.lower().lstrip("."),
        "path": str(path),
        "rel_path": "" if path == root else path.relative_to(root).as_posix(),
        "parent_path": str(path.parent),
        "size": 0 if is_dir else _file_size(path),
        "modified_at": _modified_at(path),
        "children": _children(path, root) if is_dir else [],
    }


def _children(path: Path, root: Path) -> list[dict]:
    """读取子节点：跳过隐藏项与符号链接，避免软链逃逸工作空间。"""
    try:
        entries = sorted(path.iterdir(), key=_sort_key)
    except OSError as exc:
        logger.warning("目录读取失败，已跳过：%s（%s）", path, exc)
        return []

    nodes = []
    for entry in entries:
        if entry.name.startswith(".") or entry.is_symlink():
            continue
        nodes.append(_node(entry, root))
    return nodes


def build_file_tree(root: Path, start: Path | None = None) -> dict:
    """构建文件树；start 为空时从工作空间根开始。"""
    base = Path(root).resolve()
    target = Path(start).resolve() if start else base

    if not target.exists():
        raise AppError(404, f"路径不存在：{target}")
    if not target.is_dir():
        raise AppError(400, "目标路径不是目录")
    return _node(target, base)


def _decode(raw: bytes) -> tuple[str, str]:
    """按 utf-8 → gbk 尝试解码，返回 (内容, 实际编码)。"""
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8"


def read_file_content(root: Path, rel_path: str | None) -> dict:
    """读取文本文件内容；二进制或超限文件不返回内容。"""
    target = resolve_safe_path(root, rel_path)
    if not target.exists():
        raise AppError(404, f"文件不存在：{target}")
    if not target.is_file():
        raise AppError(400, "目标路径不是文件")

    try:
        size = target.stat().st_size
    except OSError as exc:
        raise AppError(500, f"文件信息读取失败：{exc}") from exc

    if size > MAX_PREVIEW_SIZE:
        raise AppError(413, f"文件超过 {MAX_PREVIEW_SIZE // 1024}KB，无法预览")

    try:
        raw = target.read_bytes()
    except OSError as exc:
        raise AppError(500, f"文件读取失败：{exc}") from exc

    is_binary = b"\x00" in raw[:_BINARY_PROBE_SIZE]
    text, encoding = (None, "") if is_binary else _decode(raw)
    return {
        "name": target.name,
        "path": str(target),
        "rel_path": target.relative_to(Path(root).resolve()).as_posix(),
        "extension": target.suffix.lower().lstrip("."),
        "size": size,
        "modified_at": _modified_at(target),
        "encoding": encoding,
        "is_binary": is_binary,
        "content": text,
    }


def read_raw_file(root: Path, rel_path: str | None) -> tuple[Path, str]:
    """返回原始文件路径与 MIME 类型，供图片预览与 HTML iframe 内嵌加载。"""
    target = resolve_safe_path(root, rel_path)
    if not target.exists():
        raise AppError(404, f"文件不存在：{target.name}")
    if not target.is_file():
        raise AppError(400, "目标路径不是文件")

    try:
        size = target.stat().st_size
    except OSError as exc:
        raise AppError(500, f"文件信息读取失败：{exc}") from exc
    if size > MAX_RAW_SIZE:
        raise AppError(413, f"文件超过 {MAX_RAW_SIZE // 1024 // 1024}MB，无法预览")

    media_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    return target, media_type
