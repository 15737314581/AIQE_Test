"""AI 自动化测试计划业务逻辑。

存储约定：一个计划对应工作空间下的一个目录，
路径为 ``{workspace}/AI-自动化测试计划/{目录名}/meta.yaml``。
计划 ID 与目录名一致，目录名由创建时间与计划名称组成，创建后不再随改名变动。

meta.yaml 字段：``id``（目录名）、``name``（计划名称）、``description``（说明）、
``priority``（计划优先级）、``environmentKey``（执行环境）、``executionStrategy``（执行策略）、
``flows``（编排摘要列表）、``notification``（通知配置）、``created_at``（创建时间）。
"""

import copy
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

import yaml

from app.core.exceptions import AppError
from app.modules.flow import service as flow_service
from app.modules.plan.schemas import PlanCreate, PlanUpdate
from app.modules.project.models import Project
from app.modules.project.workspace import ensure_dir

# 计划目录固定为：工作空间 / AI-自动化测试计划
PLAN_DIR_NAME = "AI-自动化测试计划"
META_FILE = "meta.yaml"
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
# 目录名中的时间戳，与参考系统保持一致的「日期-时间」形态
STAMP_FORMAT = "%Y%m%d-%H%M%S"
# 目录名非法字符：路径分隔符与 Windows 保留符号统一替换为短横线
ILLEGAL_NAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
DIR_NAME_MAX = 80


def _root(project: Project) -> Path:
    """计划根目录，不存在时自动创建。"""
    root = Path(project.workspace_path) / PLAN_DIR_NAME
    ensure_dir(root)
    return root


def _now_text() -> str:
    """当前时间，写入 meta.yaml 的 updated_at。"""
    return datetime.now().strftime(TIME_FORMAT)


def _safe_name(name: str) -> str:
    """计划名称转目录名：替换非法字符、压缩空白并限制长度。"""
    value = ILLEGAL_NAME_CHARS.sub("-", name).strip()
    value = re.sub(r"\s+", " ", value).strip(" .")
    if not value:
        value = "未命名计划"
    return value[:DIR_NAME_MAX]


def _new_dir(root: Path, name: str) -> Path:
    """生成不冲突的计划目录（同一秒同名时追加短 ID），并创建目录。"""
    base = f"plan-{datetime.now().strftime(STAMP_FORMAT)}-{_safe_name(name)}"
    candidate = root / base
    if candidate.exists():
        candidate = root / f"{base}-{uuid.uuid4().hex[:6]}"
    ensure_dir(candidate)
    return candidate


def _meta_path(directory: Path) -> Path:
    """计划目录下的 meta.yaml 路径。"""
    return directory / META_FILE


def _read_raw(directory: Path) -> dict:
    """读取 meta.yaml 原始内容；文件缺失或格式异常时返回空字典。"""
    path = _meta_path(directory)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError) as exc:
        raise AppError(
            500, f"计划文件读取失败：{directory.name}，请检查文件是否存在且可读"
        ) from exc

    if not raw.strip():
        return {}
    try:
        loaded = yaml.safe_load(raw)
    except yaml.YAMLError:
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _mtime_text(directory: Path) -> str:
    """目录修改时间，meta.yaml 未记录更新时间时兜底。"""
    try:
        return datetime.fromtimestamp(directory.stat().st_mtime).strftime(TIME_FORMAT)
    except OSError:
        return ""


def _meta(directory: Path) -> dict:
    """规范化计划元数据，字段异常时按目录名兜底，避免坏文件阻塞列表。"""
    data = _read_raw(directory)
    flows = data.get("flows")
    if not isinstance(flows, list):
        flows = []

    created_at = str(data.get("created_at") or data.get("updated_at") or "").strip()
    return {
        # 参考系统：计划 ID 与目录名一致
        "id": directory.name,
        "dir_name": directory.name,
        "name": str(data.get("name") or directory.name).strip() or directory.name,
        "description": str(data.get("description") or "").strip(),
        "priority": str(data.get("priority") or "medium").strip() or "medium",
        "flows": flows,
        "environment_key": str(data.get("environmentKey") or "").strip(),
        "execution_strategy": str(data.get("executionStrategy") or "").strip(),
        "created_at": created_at,
        # 参考系统不落盘更新时间，统一取 meta.yaml 的文件修改时间
        "updated_at": _mtime_text(_meta_path(directory)) or created_at,
        "raw": data,
    }


def _write(directory: Path, data: dict) -> None:
    """原子写入 meta.yaml，避免中途异常留下半截文件。"""
    ensure_dir(directory)
    path = _meta_path(directory)
    text = yaml.safe_dump(
        data,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    )
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise AppError(
            500,
            f"计划文件写入失败：{path.name}，请检查项目工作空间目录是否可写",
        ) from exc


def _payload(
    plan_id: str,
    name: str,
    description: str,
    flows: list | None = None,
    environment_key: str = "",
    execution_strategy: str = "",
    notification: dict | None = None,
    priority: str = "medium",
    created_at: str = "",
) -> dict:
    """按参考系统字段顺序组装 meta.yaml 内容。"""
    return {
        "id": plan_id,
        "name": name,
        "description": description,
        "priority": priority or "medium",
        "environmentKey": environment_key or None,
        "executionStrategy": execution_strategy,
        "flows": list(flows or []),
        "notification": dict(notification or {}),
        "created_at": created_at or _now_text(),
    }


def _flow_ids(flows) -> list[str]:
    """编排列表统一为 UUID 字符串列表，兼容历史 dict 结构并按原顺序去重。"""
    items: list[str] = []
    for item in flows if isinstance(flows, list) else []:
        if isinstance(item, str):
            value = item.strip()
        elif isinstance(item, dict):
            value = str(item.get("sourceFlowId") or item.get("id") or "").strip()
        else:
            value = ""
        if value and value not in items:
            items.append(value)
    return items


def _notification(raw) -> dict:
    """规范化通知配置，字段缺失时返回空渠道与空接收人。"""
    if not isinstance(raw, dict):
        return {"channels": [], "recipients": ""}
    channels = raw.get("channels")
    recipients = raw.get("recipients")
    return {
        "channels": [str(item) for item in channels] if isinstance(channels, list) else [],
        "recipients": str(recipients or "").strip(),
    }


def _flow_ref(project: Project, flow_id: str, raw=None, strict: bool = True) -> dict | None:
    """组装计划中引用的编排摘要；strict 时引用缺失直接报错。"""
    value = str(flow_id or "").strip()
    if not value:
        return None

    meta = None
    try:
        meta = flow_service.get_flow(project, value)
    except AppError as exc:
        if strict:
            if exc.status_code == 400:
                raise
            raise AppError(400, f"编排不存在：{value}") from exc

    if meta:
        return {
            "sourceFlowId": value,
            "sourceFlowFile": meta["file_name"],
            "name": meta["name"],
            "priority": meta["priority"],
            "tags": list(meta["tags"]),
        }

    # 非严格场景（复制/兼容历史文件）：编排文件已删除时保留原有摘要
    fallback = raw if isinstance(raw, dict) else {}
    tags = fallback.get("tags")
    return {
        "sourceFlowId": value,
        "sourceFlowFile": str(fallback.get("sourceFlowFile") or f"{value}.yaml"),
        "name": str(fallback.get("name") or value),
        "priority": str(fallback.get("priority") or "medium"),
        "tags": list(tags) if isinstance(tags, list) else [],
    }


def _flow_refs(project: Project, flow_ids: list[str]) -> list[dict]:
    """按选择顺序生成编排摘要列表，并校验编排仍然存在。"""
    refs: list[dict] = []
    for flow_id in flow_ids:
        ref = _flow_ref(project, flow_id)
        if ref:
            refs.append(ref)
    return refs


def _existing_flow_refs(project: Project, flows) -> list[dict]:
    """把已有编排列表规范化为摘要列表，缺失文件时保留原摘要。"""
    refs: list[dict] = []
    for item in flows if isinstance(flows, list) else []:
        ids = _flow_ids([item])
        if not ids:
            continue
        ref = _flow_ref(project, ids[0], raw=item, strict=False)
        if ref:
            refs.append(ref)
    return refs


def _to_list_item(meta: dict) -> dict:
    return {
        "id": meta["id"],
        "dir_name": meta["dir_name"],
        "name": meta["name"],
        "description": meta["description"],
        "priority": meta["priority"],
        "flow_count": len(meta["flows"]),
        "environment_key": meta["environment_key"],
        "execution_strategy": meta["execution_strategy"],
        "updated_at": meta["updated_at"],
    }


def _plan_dirs(root: Path) -> list[Path]:
    """列出包含 meta.yaml 的计划目录（跳过隐藏目录）。"""
    try:
        return sorted(
            (
                item
                for item in root.iterdir()
                if item.is_dir()
                and not item.name.startswith(".")
                and _meta_path(item).is_file()
            ),
            key=lambda item: item.name.lower(),
        )
    except OSError as exc:
        raise AppError(500, "计划目录读取失败，请检查项目工作空间目录权限") from exc


def _find_dir(root: Path, plan_key: str) -> Path:
    """按目录名或 meta 中的计划 ID 定位计划目录，不存在时 404。"""
    value = (plan_key or "").strip()
    if not value or "/" in value or "\\" in value or value.startswith("."):
        raise AppError(400, "计划 ID 不合法")

    for directory in _plan_dirs(root):
        if directory.name == value:
            return directory
        if str(_read_raw(directory).get("id") or "") == value:
            return directory
    raise AppError(404, f"计划不存在：{value}")


def list_plans(project: Project) -> list[dict]:
    """计划列表：最近更新的排在前面。"""
    root = _root(project)
    items = [_to_list_item(_meta(directory)) for directory in _plan_dirs(root)]
    items.sort(key=lambda item: (item["updated_at"], item["name"]), reverse=True)
    return items


def create_plan(project: Project, payload: PlanCreate) -> dict:
    """新增计划：计划 ID 与目录名一致，默认串行执行，执行环境留空。"""
    root = _root(project)
    directory = _new_dir(root, payload.name)
    _write(
        directory,
        _payload(
            directory.name,
            payload.name,
            payload.description,
            execution_strategy="serial",
        ),
    )
    return _to_list_item(_meta(directory))


def load_plan(project: Project, plan_key: str) -> tuple[Path, dict]:
    """读取计划目录与规范化元数据，供执行模块组装命令与记录使用。"""
    directory = _find_dir(_root(project), plan_key)
    return directory, _meta(directory)


def get_plan(project: Project, plan_key: str) -> dict:
    """计划详情：返回基础信息、编排 ID 列表与通知配置，供编辑页回显。"""
    root = _root(project)
    directory = _find_dir(root, plan_key)
    meta = _meta(directory)

    item = _to_list_item(meta)
    item["flows"] = _flow_ids(meta["flows"])
    item["notification"] = _notification(meta["raw"].get("notification"))
    return item


def update_plan(project: Project, plan_key: str, payload: PlanUpdate) -> dict:
    """编辑计划：整体写回名称、说明、执行范围、执行环境、策略与通知配置。

    未传的字段保留原值，兼容只修改名称与说明的旧调用；
    执行范围中的编排必须仍然存在。
    """
    root = _root(project)
    directory = _find_dir(root, plan_key)
    meta = _meta(directory)

    flows = (
        _existing_flow_refs(project, meta["flows"])
        if payload.flows is None
        else _flow_refs(project, payload.flows)
    )
    notification = (
        _notification(meta["raw"].get("notification"))
        if payload.notification is None
        else payload.notification.model_dump()
    )

    data = _payload(
        directory.name,
        payload.name,
        payload.description,
        flows,
        meta["environment_key"] if payload.environment_key is None else payload.environment_key,
        meta["execution_strategy"]
        if payload.execution_strategy is None
        else payload.execution_strategy,
        notification,
        meta["priority"] if payload.priority is None else payload.priority,
        created_at=meta["created_at"],
    )
    _write(directory, data)
    return get_plan(project, plan_key)


def copy_plan(project: Project, plan_key: str) -> dict:
    """复制计划：新目录名作为 ID + 名称追加「-副本」，其余字段一并带过去。"""
    root = _root(project)
    source = _find_dir(root, plan_key)
    meta = _meta(source)
    raw = meta["raw"]

    name = f"{meta['name']}-副本"
    directory = _new_dir(root, name)
    data = _payload(
        directory.name,
        name,
        meta["description"],
        _existing_flow_refs(project, meta["flows"]),
        meta["environment_key"],
        meta["execution_strategy"],
        copy.deepcopy(_notification(raw.get("notification"))),
        meta["priority"],
    )
    _write(directory, data)
    return _to_list_item(_meta(directory))


def delete_plan(project: Project, plan_key: str) -> None:
    """删除计划对应的目录（含 meta.yaml）。"""
    root = _root(project)
    directory = _find_dir(root, plan_key)
    try:
        shutil.rmtree(directory)
    except OSError as exc:
        raise AppError(500, f"计划目录删除失败：{directory.name}，请检查文件权限") from exc
