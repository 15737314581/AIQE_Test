"""测试环境与环境变量业务逻辑。

存储约定：每个项目在工作空间下维护独立的一套环境，
路径为 ``{workspace}/AI-环境变量/{环境key}/``，
其中 ``meta.yaml`` 保存环境信息，``env_var.yaml`` 保存该环境的变量。
"""

import os
import re
import shutil
from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.env.schemas import EnvCreate, EnvUpdate, VariableCreate, VariableUpdate
from app.modules.project.models import Project
from app.modules.project.service import get_project
from app.modules.project.workspace import ensure_dir

# 环境目录固定为：工作空间 / AI-环境变量 / {环境key}
ENV_PARENT_NAME = "AI-环境变量"
LEGACY_GROUP_NAME = "AI-自动化测试"
META_FILE = "meta.yaml"
VAR_FILE = "env_var.yaml"

# 默认环境：Key 固定为 default，由系统自动保障存在
DEFAULT_ENV_KEY = "default"
DEFAULT_ENV_NAME = "默认环境"
DEFAULT_ENV_DESC = "系统自动创建的默认环境"

ENV_KEY_PATTERN = re.compile(r"^[A-Za-z]+$")


def _root(project: Project) -> Path:
    """环境根目录，不存在时自动创建，并迁移旧版本嵌套目录。"""
    root = Path(project.workspace_path) / ENV_PARENT_NAME
    ensure_dir(root)
    _migrate_legacy(project, root)
    return root


def _migrate_legacy(project: Project, root: Path) -> None:
    """兼容旧路径：把 AI-自动化测试/AI-环境变量 下的环境迁移到工作空间根目录。"""
    legacy = Path(project.workspace_path) / LEGACY_GROUP_NAME / ENV_PARENT_NAME
    if not legacy.is_dir():
        return

    try:
        for src in [item for item in legacy.iterdir() if item.is_dir()]:
            target = root / src.name
            if not target.exists():
                shutil.move(str(src), str(target))
                continue

            # 目标已存在（通常是模板预置的 default）：合并 meta 与变量，保留目标已有值
            for filename in (META_FILE, VAR_FILE):
                source_file = src / filename
                target_file = target / filename
                if not source_file.is_file():
                    continue
                if not target_file.is_file():
                    shutil.move(str(source_file), str(target_file))
                    continue
                if filename == VAR_FILE:
                    target_vars = _read_vars(target)
                    for key, item in _read_vars(src).items():
                        target_vars.setdefault(key, item)
                    _write_vars(target, target_vars)
            shutil.rmtree(src)

        shutil.rmtree(legacy)
    except OSError as exc:
        raise AppError(500, f"历史环境目录迁移失败：{exc}") from exc

    try:
        legacy.parent.rmdir()
    except OSError:
        # AI-自动化测试 下还有其他目录时保留父目录
        pass


def _env_dirs(root: Path) -> list[Path]:
    """列出环境目录（跳过隐藏目录），按名称排序。"""
    try:
        return sorted(
            (item for item in root.iterdir() if item.is_dir() and not item.name.startswith(".")),
            key=lambda item: item.name.lower(),
        )
    except OSError as exc:
        raise AppError(500, f"环境目录读取失败：{exc}") from exc


def _read_yaml(path: Path) -> dict:
    """读取 YAML 文件，空文件视为空字典，格式错误抛 500。"""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise AppError(500, f"环境配置文件读取失败：{path.name}（{exc}）") from exc

    if not raw.strip():
        return {}
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise AppError(500, f"环境配置文件格式错误：{path.name}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise AppError(500, f"环境配置文件格式错误：{path.name}")
    return data


def _write_yaml(path: Path, data: dict) -> None:
    """写入 YAML：先写临时文件再替换，避免中途异常留下半截文件。"""
    ensure_dir(path.parent)
    text = yaml.safe_dump(
        data,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    )
    tmp = path.with_name(f"{path.name}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        raise AppError(500, f"环境配置文件写入失败：{path.name}（{exc}）") from exc


def _as_bool(value, default: bool) -> bool:
    """兼容手写 YAML 中 true/"true"/yes 等写法。"""
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1", "on"}
    return bool(value)


def _meta_path(env_dir: Path) -> Path:
    return env_dir / META_FILE


def _var_path(env_dir: Path) -> Path:
    return env_dir / VAR_FILE


def _normalize_meta(key: str, data: dict) -> dict:
    """把 meta.yaml 内容规范为固定字段。"""
    return {
        "name": str(data.get("name") or key).strip() or key,
        "description": str(data.get("description") or "").strip(),
        "enabled": _as_bool(data.get("enabled"), True),
        "is_default": _as_bool(data.get("is_default"), False),
    }


def _read_meta(env_dir: Path) -> dict:
    """读取环境 meta；文件缺失时按目录名补一份默认配置。"""
    path = _meta_path(env_dir)
    if not path.is_file():
        # 模板预置的 default 目录没有 meta.yaml，按默认环境补齐
        is_default_env = env_dir.name == DEFAULT_ENV_KEY
        meta = {
            "name": DEFAULT_ENV_NAME if is_default_env else env_dir.name,
            "description": DEFAULT_ENV_DESC if is_default_env else "",
            "enabled": True,
            "is_default": is_default_env,
        }
        _write_meta(env_dir, meta)
        if not _var_path(env_dir).is_file():
            _write_vars(env_dir, {})
        return meta
    return _normalize_meta(env_dir.name, _read_yaml(path))


def _write_meta(env_dir: Path, meta: dict) -> None:
    _write_yaml(
        _meta_path(env_dir),
        {
            "name": meta["name"],
            "description": meta["description"],
            "enabled": meta["enabled"],
            "is_default": meta["is_default"],
        },
    )


def _read_vars(env_dir: Path) -> dict[str, dict[str, str]]:
    """读取变量文件，统一为 {key: {description, value}}。"""
    path = _var_path(env_dir)
    if not path.is_file():
        return {}

    data = _read_yaml(path)
    result: dict[str, dict[str, str]] = {}
    for key, item in data.items():
        name = str(key)
        if isinstance(item, dict):
            value = item.get("value")
            result[name] = {
                "description": str(item.get("description") or ""),
                "value": "" if value is None else str(value),
            }
        else:
            # 兼容直接写成 key: value 的简写
            result[name] = {
                "description": "",
                "value": "" if item is None else str(item),
            }
    return result


def _write_vars(env_dir: Path, variables: dict[str, dict[str, str]]) -> None:
    _write_yaml(_var_path(env_dir), variables)


def _ensure_default(root: Path) -> None:
    """保障 default 默认环境存在，并把默认标记收敛为唯一。"""
    default_dir = root / DEFAULT_ENV_KEY
    if not default_dir.is_dir():
        ensure_dir(default_dir)
        _write_meta(
            default_dir,
            {
                "name": DEFAULT_ENV_NAME,
                "description": DEFAULT_ENV_DESC,
                "enabled": True,
                "is_default": True,
            },
        )
        # 新建的默认环境变量文件保持为空，不复制其他环境变量
        _write_vars(default_dir, {})

    # 读取全部环境，顺带补齐缺失的 meta.yaml / env_var.yaml
    metas = {item.name: _read_meta(item) for item in _env_dirs(root)}
    defaults = [name for name, meta in metas.items() if meta["is_default"]]

    if not defaults:
        meta = metas.get(DEFAULT_ENV_KEY)
        if meta is not None:
            meta["is_default"] = True
            meta["enabled"] = True
            _write_meta(default_dir, meta)
        return

    if len(defaults) > 1:
        keep = DEFAULT_ENV_KEY if DEFAULT_ENV_KEY in defaults else defaults[0]
        for name in defaults:
            if name == keep:
                continue
            meta = metas[name]
            meta["is_default"] = False
            _write_meta(root / name, meta)


def _get_env_dir(project: Project, env_key: str) -> Path:
    """校验环境 Key 并返回其目录，不存在时 404。"""
    key = (env_key or "").strip()
    if not ENV_KEY_PATTERN.match(key):
        raise AppError(400, "环境标识仅允许英文字母")

    root = _root(project)
    _ensure_default(root)
    env_dir = root / key
    if not env_dir.is_dir():
        raise AppError(404, f"测试环境不存在：{key}")
    return env_dir


def _to_env_out(key: str, meta: dict, env_dir: Path) -> dict:
    return {
        "key": key,
        "name": meta["name"],
        "description": meta["description"],
        "enabled": meta["enabled"],
        "is_default": meta["is_default"],
        "variable_count": len(_read_vars(env_dir)),
    }


def list_envs(db: Session, project_id: int) -> list[dict]:
    """环境列表：自动保障 default 默认环境存在。"""
    project = get_project(db, project_id)
    root = _root(project)
    _ensure_default(root)

    items = [_to_env_out(item.name, _read_meta(item), item) for item in _env_dirs(root)]
    # 默认环境置顶，其余按 Key 排序
    items.sort(key=lambda item: (not item["is_default"], item["key"].lower()))
    return items


def create_env(db: Session, project_id: int, payload: EnvCreate) -> dict:
    """新增环境，变量文件初始为空，不继承其他环境的变量。"""
    project = get_project(db, project_id)
    root = _root(project)
    _ensure_default(root)

    key = payload.key
    # macOS 默认文件系统大小写不敏感，统一按小写判重
    existing = {item.name.lower() for item in _env_dirs(root)}
    if key.lower() in existing:
        raise AppError(409, f"环境标识已存在：{key}")

    env_dir = root / key
    ensure_dir(env_dir)
    _write_meta(
        env_dir,
        {
            "name": payload.name,
            "description": payload.description,
            "enabled": True,
            "is_default": False,
        },
    )
    # 新增环境的变量文件保持为空，变量由用户按需配置
    _write_vars(env_dir, {})
    return _to_env_out(key, _read_meta(env_dir), env_dir)


def update_env(db: Session, project_id: int, env_key: str, payload: EnvUpdate) -> dict:
    """更新环境名称、用途说明与启用状态；默认环境不能被禁用。"""
    project = get_project(db, project_id)
    env_dir = _get_env_dir(project, env_key)
    meta = _read_meta(env_dir)

    if payload.enabled is False and meta["is_default"]:
        raise AppError(403, "默认环境不能禁用")

    meta["name"] = payload.name
    meta["description"] = payload.description
    if payload.enabled is not None:
        meta["enabled"] = payload.enabled
    _write_meta(env_dir, meta)
    return _to_env_out(env_dir.name, meta, env_dir)


def delete_env(db: Session, project_id: int, env_key: str) -> None:
    """删除环境目录（默认环境不可删除）。"""
    project = get_project(db, project_id)
    env_dir = _get_env_dir(project, env_key)
    if _read_meta(env_dir)["is_default"]:
        raise AppError(403, "默认环境不允许删除")

    try:
        shutil.rmtree(env_dir)
    except OSError as exc:
        raise AppError(500, f"环境目录删除失败：{exc}") from exc


def set_default_env(db: Session, project_id: int, env_key: str) -> dict:
    """设为默认：目标环境置为默认并启用，其他环境取消默认标记。"""
    project = get_project(db, project_id)
    root = _root(project)
    _ensure_default(root)

    env_dir = _get_env_dir(project, env_key)
    for item in _env_dirs(root):
        meta = _read_meta(item)
        if item.name == env_dir.name:
            meta["is_default"] = True
            # 默认环境不允许禁用，设为默认时一并启用
            meta["enabled"] = True
            _write_meta(item, meta)
        elif meta["is_default"]:
            meta["is_default"] = False
            _write_meta(item, meta)

    return _to_env_out(env_dir.name, _read_meta(env_dir), env_dir)


def toggle_env(db: Session, project_id: int, env_key: str) -> dict:
    """切换启用/禁用；默认环境不能被禁用。"""
    project = get_project(db, project_id)
    env_dir = _get_env_dir(project, env_key)
    meta = _read_meta(env_dir)

    if meta["enabled"] and meta["is_default"]:
        raise AppError(403, "默认环境不能禁用")

    meta["enabled"] = not meta["enabled"]
    _write_meta(env_dir, meta)
    return _to_env_out(env_dir.name, meta, env_dir)


def list_variables(db: Session, project_id: int, env_key: str) -> list[dict]:
    """获取指定环境的变量列表（保持 YAML 中的顺序）。"""
    project = get_project(db, project_id)
    env_dir = _get_env_dir(project, env_key)
    return [
        {"key": key, "description": item["description"], "value": item["value"]}
        for key, item in _read_vars(env_dir).items()
    ]


def reload_variables(db: Session, project_id: int, env_key: str) -> list[dict]:
    """重新从磁盘读取变量（用于外部编辑文件后刷新）。"""
    return list_variables(db, project_id, env_key)


def _sync_keys_to_others(
    root: Path,
    exclude: Path,
    entries: dict[str, dict[str, str]],
) -> None:
    """把变量 Key 补到其他环境，缺少的变量值留空。"""
    for env_dir in _env_dirs(root):
        if env_dir == exclude:
            continue
        variables = _read_vars(env_dir)
        changed = False
        for key, item in entries.items():
            if key in variables:
                continue
            variables[key] = {"description": item["description"], "value": ""}
            changed = True
        if changed:
            _write_vars(env_dir, variables)


def create_variable(
    db: Session, project_id: int, env_key: str, payload: VariableCreate
) -> dict:
    """新增变量：当前环境写入值，其他环境同步 Key 且值留空。"""
    project = get_project(db, project_id)
    root = _root(project)
    env_dir = _get_env_dir(project, env_key)

    variables = _read_vars(env_dir)
    if payload.key in variables:
        raise AppError(409, f"变量已存在：{payload.key}")

    variables[payload.key] = {"description": payload.description, "value": payload.value}
    _write_vars(env_dir, variables)
    _sync_keys_to_others(root, env_dir, {payload.key: variables[payload.key]})
    return {"key": payload.key, **variables[payload.key]}


def batch_create_variables(
    db: Session, project_id: int, env_key: str, variables_in: list[VariableCreate]
) -> list[dict]:
    """批量新增变量：整批校验后一次写入，并同步 Key 到其他环境。"""
    project = get_project(db, project_id)
    root = _root(project)
    env_dir = _get_env_dir(project, env_key)

    variables = _read_vars(env_dir)
    duplicated = [item.key for item in variables_in if item.key in variables]
    if duplicated:
        raise AppError(409, f"变量已存在：{', '.join(duplicated)}")

    added: dict[str, dict[str, str]] = {}
    for item in variables_in:
        added[item.key] = {"description": item.description, "value": item.value}
    variables.update(added)
    _write_vars(env_dir, variables)
    _sync_keys_to_others(root, env_dir, added)
    return [{"key": key, **value} for key, value in added.items()]


def update_variable(
    db: Session, project_id: int, env_key: str, var_key: str, payload: VariableUpdate
) -> dict:
    """更新变量：值只改当前环境，说明同步到其他环境，保证结构一致。"""
    project = get_project(db, project_id)
    root = _root(project)
    env_dir = _get_env_dir(project, env_key)

    variables = _read_vars(env_dir)
    if var_key not in variables:
        raise AppError(404, f"变量不存在：{var_key}")

    variables[var_key] = {"description": payload.description, "value": payload.value}
    _write_vars(env_dir, variables)

    for other in _env_dirs(root):
        if other == env_dir:
            continue
        other_vars = _read_vars(other)
        if var_key in other_vars:
            other_vars[var_key]["description"] = payload.description
            _write_vars(other, other_vars)

    return {"key": var_key, **variables[var_key]}


def delete_variable(db: Session, project_id: int, env_key: str, var_key: str) -> None:
    """删除变量：从当前项目所有环境中移除该 Key。"""
    project = get_project(db, project_id)
    root = _root(project)
    env_dir = _get_env_dir(project, env_key)

    variables = _read_vars(env_dir)
    if var_key not in variables:
        raise AppError(404, f"变量不存在：{var_key}")

    for item in _env_dirs(root):
        item_vars = _read_vars(item)
        if var_key in item_vars:
            del item_vars[var_key]
            _write_vars(item, item_vars)


def load_context(db: Session, project_id: int, env_key: str) -> dict:
    """构建用例执行上下文：变量 Key → 值，供后续步骤注入。"""
    variables = list_variables(db, project_id, env_key)
    return {"env_key": env_key, "context": {item["key"]: item["value"] for item in variables}}
