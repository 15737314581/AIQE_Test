"""Skill 中心业务逻辑：读取/新增/删除项目工作空间下的 .aiqe/skills 目录。"""

import io
import json
import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.project.service import get_project
from app.modules.skill.schemas import SkillCreate

# Skill 根目录相对项目工作空间的位置
SKILLS_SUBDIR = Path(".aiqe") / "skills"
SKILL_FILE = "SKILL.md"
# 目录名允许中文、字母、数字、空格、下划线、点、短横线
NAME_PATTERN = re.compile(r"^[\w\u4e00-\u9fa5][\w\u4e00-\u9fa5 ._-]{0,63}$")
MAX_ZIP_BYTES = 20 * 1024 * 1024


def _validate_name(name: str) -> str:
    name = (name or "").strip()
    if not NAME_PATTERN.match(name) or ".." in name:
        raise AppError(422, "Skill 名称只能包含中文、字母、数字、空格、下划线、点或短横线（1-64 位）")
    return name


def skills_root(db: Session, project_id: int) -> Path:
    """解析项目工作空间下的 Skill 根目录；工作空间不存在时报 404。"""
    project = get_project(db, project_id)
    workspace = Path(project.workspace_path or "")
    if not project.workspace_path or not workspace.is_dir():
        raise AppError(404, "项目工作空间不存在，请先在工作空间页初始化项目目录")
    return workspace / SKILLS_SUBDIR


def _parse_markdown(text: str) -> tuple[str, str, str]:
    """解析 SKILL.md：支持 ``---`` 包围的 name/description 简单 front matter。"""
    name = description = ""
    body = text
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        end = None
        for index in range(1, min(len(lines), 60)):
            if lines[index].strip() == "---":
                end = index
                break
        if end is not None:
            for line in lines[1:end]:
                if ":" not in line:
                    continue
                key, value = line.split(":", 1)
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] == '"':
                    try:
                        value = json.loads(value)
                    except json.JSONDecodeError:
                        value = value.strip('"')
                if key.strip() == "name":
                    name = value
                elif key.strip() == "description":
                    description = value
            body = "\n".join(lines[end + 1 :]).strip("\n")
    return name, description, body


def _updated_at(path: Path) -> str:
    stamp = path.stat().st_mtime if path.exists() else 0
    return datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M")


def _read_skill(skill_dir: Path) -> dict:
    """读取单个 Skill 目录；缺少 SKILL.md 时用目录名兜底。"""
    md_file = skill_dir / SKILL_FILE
    text = md_file.read_text(encoding="utf-8", errors="replace") if md_file.is_file() else ""
    name, description, content = _parse_markdown(text)
    # 未声明 name/description 时，名称用目录名，描述取首个非空正文行
    if not content:
        content = text.strip()
    if not description:
        description = next(
            (line.strip() for line in content.splitlines() if line.strip()), ""
        )[:200]
    return {
        "name": name or skill_dir.name,
        "dir_name": skill_dir.name,
        "description": description,
        "content": content,
        "updated_at": _updated_at(md_file if md_file.is_file() else skill_dir),
    }


def list_skills(db: Session, project_id: int) -> list[dict]:
    """列出当前项目下所有 Skill，按更新时间倒序。"""
    root = skills_root(db, project_id)
    if not root.is_dir():
        return []
    items = [
        _read_skill(item)
        for item in root.iterdir()
        if item.is_dir() and not item.name.startswith(".")
    ]
    items.sort(key=lambda item: item["updated_at"], reverse=True)
    return items


def get_skill(db: Session, project_id: int, name: str) -> dict:
    """Skill 详情：返回说明与 Markdown 正文。"""
    root = skills_root(db, project_id)
    skill_dir = root / _validate_name(name)
    if not skill_dir.is_dir():
        raise AppError(404, "Skill 不存在")
    return _read_skill(skill_dir)


def create_skill(db: Session, payload: SkillCreate) -> dict:
    """新增 Skill：建目录并生成带 front matter 的 SKILL.md。"""
    root = skills_root(db, payload.project_id)
    name = _validate_name(payload.name)
    skill_dir = root / name
    if skill_dir.exists():
        raise AppError(409, f"Skill「{name}」已存在")

    root.mkdir(parents=True, exist_ok=True)
    skill_dir.mkdir()
    front = (
        "---\n"
        f"name: {json.dumps(name, ensure_ascii=False)}\n"
        f"description: {json.dumps(payload.description.strip(), ensure_ascii=False)}\n"
        "---\n\n"
    )
    (skill_dir / SKILL_FILE).write_text(
        front + payload.content.strip() + "\n", encoding="utf-8"
    )
    return _read_skill(skill_dir)


def update_skill(
    db: Session, project_id: int, name: str, content: str, description: str | None = None
) -> dict:
    """保存 SKILL.md：名称沿用 front matter，描述可更新，刷新更新时间。"""
    root = skills_root(db, project_id)
    skill_dir = root / _validate_name(name)
    md_file = skill_dir / SKILL_FILE
    if not skill_dir.is_dir() or not md_file.is_file():
        raise AppError(404, "Skill 不存在")

    current_name, current_description, _ = _parse_markdown(
        md_file.read_text(encoding="utf-8", errors="replace")
    )
    final_description = current_description if description is None else description.strip()
    front = (
        "---\n"
        f"name: {json.dumps(current_name or skill_dir.name, ensure_ascii=False)}\n"
        f"description: {json.dumps(final_description, ensure_ascii=False)}\n"
        "---\n\n"
    )
    md_file.write_text(front + content.strip() + "\n", encoding="utf-8")
    return _read_skill(skill_dir)


def delete_skill(db: Session, project_id: int, name: str) -> None:
    """删除整个 Skill 目录（二次确认由前端负责）。"""
    root = skills_root(db, project_id)
    skill_dir = root / _validate_name(name)
    if not skill_dir.is_dir():
        raise AppError(404, "Skill 不存在")
    shutil.rmtree(skill_dir)


def _safe_members(zf: zipfile.ZipFile) -> tuple[list[zipfile.ZipInfo], set[str]]:
    """校验 zip 成员路径，返回（可写入成员，顶层目录名集合）。"""
    members: list[zipfile.ZipInfo] = []
    top_dirs: set[str] = set()
    for info in zf.infolist():
        raw = info.filename.replace("\\", "/")
        parts = [part for part in raw.split("/") if part]
        if not parts:
            continue
        if parts[0] in ("__MACOSX",) or parts[-1] == ".DS_Store":
            continue
        if raw.startswith("/") or ".." in parts:
            raise AppError(400, "技能包内含非法路径，已拒绝解压")
        if info.is_dir():
            top_dirs.add(parts[0])
            continue
        if len(parts) < 2:
            # 根目录散落文件不入库，只处理目录形式的 Skill
            continue
        top_dirs.add(parts[0])
        members.append(info)
    return members, top_dirs


def upload_skill_pack(db: Session, project_id: int, filename: str, data: bytes) -> list[str]:
    """解压 zip 技能包到 .aiqe/skills，返回新增的 Skill 名称列表。"""
    if not (filename or "").lower().endswith(".zip"):
        raise AppError(400, "仅支持上传 .zip 格式的技能包")
    if len(data) > MAX_ZIP_BYTES:
        raise AppError(413, "技能包不能超过 20MB")

    root = skills_root(db, project_id)
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise AppError(400, "技能包不是有效的 zip 文件") from exc

    with zf:
        members, top_dirs = _safe_members(zf)
        if not top_dirs:
            raise AppError(400, "技能包内未找到 Skill 目录")
        exists = sorted(name for name in top_dirs if (root / name).exists())
        if exists:
            raise AppError(409, f"以下 Skill 已存在：{'、'.join(exists)}")

        root.mkdir(parents=True, exist_ok=True)
        root_resolved = root.resolve()
        for info in members:
            target = (root / info.filename.replace("\\", "/")).resolve()
            if not target.is_relative_to(root_resolved):
                raise AppError(400, "技能包内含非法路径，已拒绝解压")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(info))

    # 每个顶层目录必须带 SKILL.md，否则视为无效目录并清理
    created: list[str] = []
    for name in sorted(top_dirs):
        skill_dir = root / name
        if (skill_dir / SKILL_FILE).is_file():
            created.append(name)
        else:
            shutil.rmtree(skill_dir, ignore_errors=True)
    if not created:
        raise AppError(400, "技能包中未找到 SKILL.md")
    return created
