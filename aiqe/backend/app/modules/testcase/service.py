"""自动化测试用例读取与手工用例同步逻辑。

数据来源：``{workspace}/AI-自动化测试用例/{类型}/_index.yaml``。
索引结构：``{case_id: {case_path: 模块/文件名.yaml}}``，
``case_path`` 相对于所属类型目录，用例文件内包含
``case_title``、``case_priority``、``case_content.steps`` 等字段。

``sync_case`` 会把 ``AI-测试用例`` 下的一条手工用例写入对应类型目录，
并按 case_id 覆盖更新索引；其余函数只读。
"""

import hashlib
import re
from datetime import datetime
from pathlib import Path

import yaml

from app.core.exceptions import AppError
from app.modules.project.files import resolve_safe_path
from app.modules.project.models import Project

# 用例根目录固定为：工作空间 / AI-自动化测试用例
CASE_DIR_NAME = "AI-自动化测试用例"
# 手工用例根目录：工作空间 / AI-测试用例
MANUAL_DIR_NAME = "AI-测试用例"
INDEX_FILE_NAME = "_index.yaml"
# 用例步骤中的变量引用，例如 {{手机号}}
VAR_PATTERN = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
# 手工用例编号为 32 位十六进制；缺失或格式不符时按来源生成稳定 ID
CASE_ID_PATTERN = re.compile(r"^[0-9a-fA-F]{32}$")
# 同步时允许的用例类型及其落盘目录
CASE_TYPE_MAP = {"apitest": "api", "uitest": "ui"}


def _root(project: Project) -> Path:
    return Path(project.workspace_path) / CASE_DIR_NAME


def _check_type(case_type: str) -> str:
    value = (case_type or "").strip()
    if not value or value in {".", ".."} or "/" in value or "\\" in value:
        raise AppError(400, "用例类型不合法，请从列表中选择")
    return value


def _load_index(root: Path, case_type: str) -> dict:
    index_path = root / case_type / INDEX_FILE_NAME
    if not index_path.is_file():
        raise AppError(404, f"未找到用例索引文件：{case_type}/{INDEX_FILE_NAME}")
    try:
        data = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        raise AppError(400, f"用例索引格式不正确：{case_type}/{INDEX_FILE_NAME}")
    except OSError:
        raise AppError(500, f"用例索引读取失败：{case_type}/{INDEX_FILE_NAME}")
    if not isinstance(data, dict):
        raise AppError(400, f"用例索引格式不正确：{case_type}/{INDEX_FILE_NAME}")
    return data


def _resolve_case_path(root: Path, case_type: str, case_path: str) -> Path:
    """校验 case_path 必须位于类型目录内，防止路径越界。"""
    type_dir = (root / case_type).resolve()
    target = (type_dir / case_path).resolve()
    if type_dir != target and type_dir not in target.parents:
        raise AppError(400, "用例路径不合法，请检查用例索引文件")
    return target


def _read_case(path: Path) -> dict:
    """读取单个用例 YAML，失败时返回空字典交由调用方降级展示。"""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def _extract_inputs(case_data: dict) -> list[str]:
    """从用例步骤中提取 {{变量}}，按出现顺序去重。"""
    content = case_data.get("case_content") or {}
    steps = content.get("steps") if isinstance(content, dict) else None
    if not isinstance(steps, list):
        return []
    names: list[str] = []
    for step in steps:
        if not isinstance(step, str):
            continue
        for name in VAR_PATTERN.findall(step):
            name = name.strip()
            if name and name not in names:
                names.append(name)
    return names


def list_types(project: Project) -> list[dict]:
    """列出用例类型及索引数量；目录不存在时返回空列表。"""
    root = _root(project)
    if not root.is_dir():
        return []
    items: list[dict] = []
    for child in sorted(root.iterdir(), key=lambda item: item.name):
        index_path = child / INDEX_FILE_NAME
        if not child.is_dir() or not index_path.is_file():
            continue
        try:
            data = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            raise AppError(400, f"用例索引格式不正确：{child.name}/{INDEX_FILE_NAME}")
        except OSError:
            raise AppError(500, f"用例索引读取失败：{child.name}/{INDEX_FILE_NAME}")
        if not isinstance(data, dict):
            raise AppError(400, f"用例索引格式不正确：{child.name}/{INDEX_FILE_NAME}")
        # 索引可能残留已删除的用例，计数只统计文件仍存在的条目
        count = 0
        for meta in data.values():
            case_path = str(meta.get("case_path") or "").strip() if isinstance(meta, dict) else ""
            if case_path and _resolve_case_path(root, child.name, case_path).is_file():
                count += 1
        items.append({"name": child.name, "count": count})
    return items


def list_cases(project: Project, case_type: str) -> list[dict]:
    """列出指定类型下的全部用例，标题等信息来自用例 YAML。"""
    root = _root(project)
    if not root.is_dir():
        raise AppError(404, "未找到 AI-自动化测试用例 目录，请先在项目工作空间创建")
    case_type = _check_type(case_type)
    index = _load_index(root, case_type)

    items: list[dict] = []
    for case_id, meta in index.items():
        case_path = ""
        if isinstance(meta, dict):
            case_path = str(meta.get("case_path") or "").strip()
        if not case_id or not case_path:
            continue
        path = _resolve_case_path(root, case_type, case_path)
        # 索引可能残留已被删除的用例，文件不存在时直接跳过，避免返回占位标题
        if not path.is_file():
            continue
        data = _read_case(path)
        title = str(data.get("case_title") or "").strip()
        if not title:
            title = f"{case_id}（用例文件缺失或解析失败）"
        items.append(
            {
                "id": str(case_id),
                "title": title,
                "priority": str(data.get("case_priority") or ""),
                "module": str(Path(case_path).parent),
                "case_type": case_type,
                "case_path": case_path,
                "inputs": _extract_inputs(data),
                "updated_at": str(data.get("updated_at") or ""),
            }
        )
    items.sort(key=lambda item: (item["module"], item["title"]))
    return items


def read_case_yaml(project: Project, case_type: str, case_id: str) -> dict:
    """读取用例 YAML 原文。"""
    root = _root(project)
    if not root.is_dir():
        raise AppError(404, "未找到 AI-自动化测试用例 目录，请先在项目工作空间创建")
    case_type = _check_type(case_type)
    index = _load_index(root, case_type)
    meta = index.get(case_id)
    case_path = ""
    if isinstance(meta, dict):
        case_path = str(meta.get("case_path") or "").strip()
    if not case_path:
        raise AppError(404, f"未在用例索引中找到用例：{case_id}")
    path = _resolve_case_path(root, case_type, case_path)
    if not path.is_file():
        raise AppError(404, f"用例文件不存在：{case_type}/{case_path}")
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        raise AppError(500, f"用例文件读取失败：{case_type}/{case_path}")
    return {
        "case_id": case_id,
        "case_type": case_type,
        "case_path": case_path,
        "content": content,
    }


def _resolve_target_type(manual_type: str, platform: str) -> str:
    """手工用例类型 + 平台 → 自动化用例类型目录（api / app / web / ui）。"""
    value = (manual_type or "").strip().lower()
    if value == "apitest":
        return "api"
    if value == "uitest":
        text = (platform or "").strip().lower()
        if "安卓" in text or "android" in text:
            return "app"
        if "浏览器" in text or "web" in text:
            return "web"
        return "ui"
    raise AppError(400, "仅支持同步 apitest / uitest 类型的手工用例")


def _resolve_case_id(case_id: str, source_path: str, title: str) -> str:
    """优先使用用例编号；缺失或非 32 位十六进制时按来源生成稳定 ID。"""
    value = (case_id or "").strip()
    if CASE_ID_PATTERN.match(value):
        return value.lower()
    raw = f"{source_path}::{title}".encode("utf-8")
    return hashlib.md5(raw).hexdigest()


def _write_yaml(path: Path, data: dict) -> None:
    """统一以 UTF-8 + 保留键顺序写入 YAML。"""
    try:
        path.write_text(
            yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
    except OSError as exc:
        raise AppError(500, f"用例文件写入失败：{path.name}") from exc


def sync_case(project: Project, payload) -> dict:
    """把手工作例同步到 AI-自动化测试用例，并覆盖更新索引。

    - 目录路由：api / app / web / ui 由用例类型与平台决定
    - 模块名取手工用例文件所在目录名
    - 索引按 case_id 覆盖，重复同步不会追加重复项
    """
    workspace = Path(project.workspace_path).resolve()
    source = resolve_safe_path(workspace, payload.source_path)
    if not source.is_file():
        raise AppError(404, f"手工用例文件不存在：{payload.source_path}")

    parts = source.relative_to(workspace).parts
    if len(parts) < 2 or parts[0] != MANUAL_DIR_NAME:
        raise AppError(400, f"仅支持同步 {MANUAL_DIR_NAME} 目录下的手工用例")
    module = source.parent.name if len(parts) > 2 else "默认"

    title = (payload.case_title or "").strip()
    if not title:
        raise AppError(400, "用例标题不能为空")

    target_type = _resolve_target_type(payload.case_type, payload.platform)
    case_id = _resolve_case_id(payload.case_id, payload.source_path, title)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    case_path = f"{module}/{case_id}.yaml"

    type_dir = workspace / CASE_DIR_NAME / target_type
    module_dir = type_dir / module
    try:
        module_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise AppError(500, f"用例目录创建失败：{module}") from exc

    # 接口用例按 request 结构落库，UI 用例仍使用步骤 / 预期列表
    if target_type == "api" and payload.request is not None:
        case_content = {
            "request": payload.request.model_dump(),
            "expected": list(payload.expected or []),
        }
    else:
        case_content = {
            "steps": list(payload.steps or []),
            "expected": list(payload.expected or []),
        }

    case_data = {
        "case_id": case_id,
        "case_type": target_type,
        "case_priority": (payload.case_priority or "").strip(),
        "case_title": title,
        "case_precondition": (payload.case_precondition or "").strip(),
        "case_content": case_content,
        "updated_at": now,
    }
    _write_yaml(module_dir / f"{case_id}.yaml", case_data)

    index_path = type_dir / INDEX_FILE_NAME
    index: dict = {}
    if index_path.is_file():
        try:
            loaded = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            raise AppError(400, f"用例索引格式不正确：{target_type}/{INDEX_FILE_NAME}") from exc
        except OSError as exc:
            raise AppError(500, f"用例索引读取失败：{target_type}/{INDEX_FILE_NAME}") from exc
        if not isinstance(loaded, dict):
            raise AppError(400, f"用例索引格式不正确：{target_type}/{INDEX_FILE_NAME}")
        index = loaded

    updated = case_id in index
    index[case_id] = {
        "case_id": case_id,
        "case_title": title,
        "case_path": case_path,
        "case_type": target_type,
        "case_priority": case_data["case_priority"],
        "updated_at": now,
    }
    _write_yaml(index_path, index)

    return {
        "case_id": case_id,
        "case_type": target_type,
        "case_path": case_path,
        "target_dir": f"{CASE_DIR_NAME}/{target_type}/{module}",
        "updated": updated,
    }
