"""工作空间目录管理：预置目录初始化与一级/二级目录扫描。"""

from pathlib import Path

from app.core.config import settings
from app.core.exceptions import AppError


def ensure_dir(path: Path) -> None:
    """创建目录（含父级），失败时返回明确错误。"""
    try:
        path.mkdir(parents=True, exist_ok=True)
    except PermissionError as exc:
        raise AppError(
            500,
            f"工作空间目录没有写入权限：{path}，请更换目录或调整该目录的读写权限",
        ) from exc
    except OSError as exc:
        raise AppError(500, f"工作空间目录创建失败：{exc}") from exc


def ensure_writable(path: Path) -> None:
    """校验目录真实可写：已有目录 mkdir 不会报错，需写入探针文件确认。"""
    ensure_dir(path)
    probe = path / ".aiqe_write_check"
    try:
        probe.write_text("", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        raise AppError(
            400,
            f"工作空间目录不可写：{path}，请更换目录或调整读写权限",
        ) from exc


def init_workspace_tree(root: Path) -> None:
    """初始化项目工作空间：根目录 + 配置文件中的预置一级目录。"""
    ensure_dir(root)
    for name in settings.workspace_default_dirs:
        ensure_dir(root / name)


def _iter_sub_dirs(path: Path) -> list[Path]:
    return sorted(
        (item for item in path.iterdir() if item.is_dir()), key=lambda item: item.name
    )


def _scan_dir(path: Path) -> dict:
    return {
        "name": path.name,
        "path": str(path),
        "children": [
            {"name": child.name, "path": str(child), "children": []}
            for child in _iter_sub_dirs(path)
        ],
    }


def scan_workspace(root: Path) -> list[dict]:
    """扫描工作空间的一级与二级目录，供前端展示/下拉选择。"""
    if not root.is_dir():
        raise AppError(404, f"工作空间目录不存在：{root}")

    try:
        return [_scan_dir(item) for item in _iter_sub_dirs(root)]
    except OSError as exc:
        raise AppError(500, f"工作空间目录扫描失败：{exc}") from exc
