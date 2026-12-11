"""工作空间文件操作：新建、保存、重命名、移动、删除、上传与打包下载。

所有入口统一接收工作空间根目录与相对路径，先经 resolve_safe_path 做越界校验，
失败时统一抛 AppError。
"""

import logging
import shutil
import tempfile
import zipfile
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import AppError
from app.modules.project.files import MAX_PREVIEW_SIZE, _node, resolve_safe_path

logger = logging.getLogger(__name__)

# 名称长度上限
NAME_MAX = 100
# 单文件上传上限：20MB
MAX_UPLOAD_SIZE = 20 * 1024 * 1024
# 保存内容上限与预览保持一致：512KB
MAX_SAVE_SIZE = MAX_PREVIEW_SIZE


def _validate_name(name: str) -> str:
    """校验文件/文件夹名称：必填、长度、非法字符与隐藏前缀。"""
    value = (name or "").strip()
    if not value:
        raise AppError(400, "名称不能为空")
    if len(value) > NAME_MAX:
        raise AppError(400, f"名称长度不能超过 {NAME_MAX} 个字符")
    if any(char in value for char in ("/", "\\", "\0")):
        raise AppError(400, "名称不能包含 / 或 \\ 等非法字符")
    if value in (".", ".."):
        raise AppError(400, "名称不能为 . 或 ..")
    if value.startswith("."):
        raise AppError(400, "平台不展示以 . 开头的隐藏文件，请更换名称")
    return value


def _rel(target: Path, root: Path) -> str:
    return target.relative_to(root).as_posix()


def _ensure_parent(root: Path, parent_rel: str | None) -> Path:
    """解析父目录：必须存在且为目录。"""
    parent = resolve_safe_path(root, parent_rel)
    if not parent.exists():
        raise AppError(404, f"父目录不存在：{_rel(parent, root) or '根目录'}")
    if not parent.is_dir():
        raise AppError(400, "父路径不是目录")
    return parent


def _ensure_no_conflict(target: Path) -> None:
    if target.exists():
        raise AppError(400, f"同名文件或文件夹已存在：{target.name}")


def _is_preset_dir(root: Path, target: Path) -> bool:
    """是否为平台预置的一级目录。"""
    return target.parent == root and target.name in settings.workspace_default_dirs


def _unique_name(parent: Path, name: str) -> str:
    """同名时自动追加 (1)、(2)…，避免覆盖已有文件。"""
    candidate = parent / name
    if not candidate.exists():
        return name

    suffix = Path(name).suffix
    stem = name[: -len(suffix)] if suffix else name
    index = 1
    while True:
        candidate = parent / f"{stem} ({index}){suffix}"
        if not candidate.exists():
            return candidate.name
        index += 1


def create_directory(root: Path, parent_rel: str | None, name: str) -> dict:
    """新建文件夹。"""
    base = Path(root).resolve()
    parent = _ensure_parent(base, parent_rel)
    target = parent / _validate_name(name)
    _ensure_no_conflict(target)

    try:
        target.mkdir()
    except OSError as exc:
        raise AppError(500, f"文件夹创建失败：{exc}") from exc
    return _node(target, base)


def create_file(root: Path, parent_rel: str | None, name: str, content: str = "") -> dict:
    """新建文件：无扩展名自动补 .md，内容为空时生成默认标题。"""
    base = Path(root).resolve()
    parent = _ensure_parent(base, parent_rel)

    value = _validate_name(name)
    if not Path(value).suffix:
        value = f"{value}.md"

    target = parent / value
    _ensure_no_conflict(target)

    text = content if content.strip() else f"# {Path(value).stem}\n"
    raw = text.encode("utf-8")
    if len(raw) > MAX_SAVE_SIZE:
        raise AppError(413, f"内容超过 {MAX_SAVE_SIZE // 1024}KB，请缩减后重试")

    try:
        target.write_bytes(raw)
    except OSError as exc:
        raise AppError(500, f"文件创建失败：{exc}") from exc
    return _node(target, base)


def save_file(root: Path, rel_path: str | None, content: str) -> dict:
    """保存文本内容到磁盘；目标必须为已存在的普通文件。"""
    base = Path(root).resolve()
    target = resolve_safe_path(base, rel_path)
    if not target.exists():
        raise AppError(404, f"文件不存在：{target.name}")
    if not target.is_file():
        raise AppError(400, "目标路径不是文件")

    raw = (content or "").encode("utf-8")
    if len(raw) > MAX_SAVE_SIZE:
        raise AppError(413, f"内容超过 {MAX_SAVE_SIZE // 1024}KB，无法在线保存")

    try:
        target.write_bytes(raw)
    except OSError as exc:
        raise AppError(500, f"文件保存失败：{exc}") from exc
    return _node(target, base)


def rename_entry(root: Path, rel_path: str | None, new_name: str) -> dict:
    """重命名文件或文件夹。"""
    base = Path(root).resolve()
    source = resolve_safe_path(base, rel_path)
    if source == base:
        raise AppError(400, "不能重命名工作空间根目录")
    if not source.exists():
        raise AppError(404, "目标文件或文件夹不存在")

    target = source.parent / _validate_name(new_name)
    if target == source:
        return _node(source, base)
    _ensure_no_conflict(target)

    try:
        source.rename(target)
    except OSError as exc:
        raise AppError(500, f"重命名失败：{exc}") from exc
    return _node(target, base)


def move_entry(root: Path, rel_path: str | None, target_dir_rel: str | None) -> dict:
    """移动文件/文件夹到目标目录，移动后路径 = 目标目录/原名。"""
    base = Path(root).resolve()
    source = resolve_safe_path(base, rel_path)
    if source == base:
        raise AppError(400, "不能移动工作空间根目录")
    if not source.exists():
        raise AppError(404, "目标文件或文件夹不存在")

    target_dir = resolve_safe_path(base, target_dir_rel)
    if not target_dir.exists() or not target_dir.is_dir():
        raise AppError(400, "目标目录不存在")

    if target_dir == source.parent:
        raise AppError(400, "目标目录与当前目录相同")
    if source.is_dir() and target_dir.is_relative_to(source):
        raise AppError(400, "不能把文件夹移动到自身或其子目录中")

    target = target_dir / source.name
    _ensure_no_conflict(target)

    try:
        shutil.move(str(source), str(target))
    except OSError as exc:
        raise AppError(500, f"移动失败：{exc}") from exc
    return _node(target, base)


def delete_entry(root: Path, rel_path: str | None) -> None:
    """删除文件或文件夹；平台预置一级目录禁止删除。"""
    base = Path(root).resolve()
    target = resolve_safe_path(base, rel_path)
    if target == base:
        raise AppError(400, "不能删除工作空间根目录")
    if not target.exists():
        raise AppError(404, "目标文件或文件夹不存在")
    if _is_preset_dir(base, target):
        raise AppError(403, "平台预置文件夹不允许删除")

    try:
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    except OSError as exc:
        raise AppError(500, f"删除失败：{exc}") from exc


def save_uploads(
    root: Path, parent_rel: str | None, uploads: list[tuple[str, bytes]]
) -> list[dict]:
    """保存上传文件：同名自动改名，单文件超限报 413。"""
    base = Path(root).resolve()
    parent = _ensure_parent(base, parent_rel)

    saved = []
    for raw_name, payload in uploads:
        name = _validate_name(Path(raw_name or "").name)
        if len(payload) > MAX_UPLOAD_SIZE:
            raise AppError(
                413, f"文件 {name} 超过 {MAX_UPLOAD_SIZE // 1024 // 1024}MB，无法上传"
            )

        target = parent / _unique_name(parent, name)
        try:
            target.write_bytes(payload)
        except OSError as exc:
            raise AppError(500, f"文件上传失败：{exc}") from exc
        saved.append(_node(target, base))
    return saved


def resolve_download(root: Path, rel_path: str | None) -> tuple[Path, str, bool]:
    """解析下载目标，返回 (绝对路径, 下载文件名, 是否为目录)。"""
    base = Path(root).resolve()
    target = resolve_safe_path(base, rel_path)
    if not target.exists():
        raise AppError(404, "目标文件或文件夹不存在")
    return target, target.name or base.name, target.is_dir()


def build_zip(target_dir: Path) -> Path:
    """把目录打包为 zip，放到临时目录，由路由层下载后删除。"""
    temp_dir = Path(tempfile.mkdtemp(prefix="aiqe-zip-"))
    zip_path = temp_dir / f"{target_dir.name or 'workspace'}.zip"

    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
            entries = sorted(target_dir.rglob("*"))
            if not entries:
                archive.writestr(f"{target_dir.name}/", "")
            for item in entries:
                if item.is_symlink():
                    continue
                arcname = item.relative_to(target_dir).as_posix()
                if item.is_dir():
                    archive.writestr(f"{arcname}/", "")
                else:
                    archive.write(item, arcname)
    except OSError as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise AppError(500, f"打包下载失败：{exc}") from exc
    return zip_path


def cleanup_temp_dir(temp_dir: Path) -> None:
    """下载完成后清理临时目录（由 BackgroundTask 调用）。"""
    shutil.rmtree(temp_dir, ignore_errors=True)
