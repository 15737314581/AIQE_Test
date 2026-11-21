"""自动化流程编排业务逻辑。

存储约定：一个编排对应工作空间下的一个 YAML 文件，
路径为 ``{workspace}/AI-自动化测试编排/{编排ID}.yaml``，
编排 ID 为 UUID v4，文件名即 ID。

文件字段与参考系统保持一致：
``name``（编排名称）、``priority``（优先级）、``tags``（标签）、
``description``（说明）、``case_flows``（编排节点列表，下一步实现节点编辑）。
更新时间不落盘，列表展示文件修改时间。
"""

import copy
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

import yaml

from app.core.exceptions import AppError
from app.modules.flow.schemas import FlowCreate, FlowUpdate
from app.modules.project.models import Project
from app.modules.project.workspace import ensure_dir

# 编排目录固定为：工作空间 / AI-自动化测试编排
FLOW_DIR_NAME = "AI-自动化测试编排"
FLOW_SUFFIXES = {".yaml", ".yml"}
# 编排 ID 直接作为文件名，禁止路径分隔符与越界写法
FLOW_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def _root(project: Project) -> Path:
    """编排根目录，不存在时自动创建。"""
    root = Path(project.workspace_path) / FLOW_DIR_NAME
    ensure_dir(root)
    return root


def _flow_path(root: Path, flow_id: str) -> Path:
    """校验编排 ID 并返回对应文件路径，不存在时 404。"""
    value = (flow_id or "").strip()
    if not FLOW_ID_PATTERN.match(value):
        raise AppError(400, "编排 ID 不合法")

    for suffix in FLOW_SUFFIXES:
        path = root / f"{value}{suffix}"
        if path.is_file():
            return path
    raise AppError(404, f"编排不存在：{value}")


def _mtime_text(path: Path) -> str:
    """文件修改时间，YAML 未记录更新时间时兜底。"""
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).strftime(TIME_FORMAT)
    except OSError:
        return ""


def _load(path: Path) -> dict:
    """读取编排文件并规范化字段。

    文件内容异常时按「只有文件名」兜底，避免单个坏文件导致整个列表不可用。
    """
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise AppError(500, f"编排文件读取失败：{path.name}，请检查文件是否存在且可读") from exc

    data: dict = {}
    if raw.strip():
        try:
            loaded = yaml.safe_load(raw)
        except yaml.YAMLError:
            loaded = None
        if isinstance(loaded, dict):
            data = loaded

    # 参考系统使用 case_flows，兼容早期生成的 nodes 字段
    flows = data.get("case_flows")
    if not isinstance(flows, list):
        flows = data.get("nodes")
    if not isinstance(flows, list):
        flows = []

    # 参考系统结构：case_flows 为分组列表，节点在分组 tasks 中；
    # 对外统一展开为扁平节点列表，分组 ID 单独保留用于回写。
    group_id = ""
    if any(isinstance(item, dict) and isinstance(item.get("tasks"), list) for item in flows):
        tasks: list = []
        for group in flows:
            if isinstance(group, dict) and isinstance(group.get("tasks"), list):
                tasks.extend(group["tasks"])
                if not group_id and group.get("id"):
                    group_id = str(group["id"])
            else:
                tasks.append(group)
        flows = tasks

    tags = data.get("tags")
    if not isinstance(tags, list):
        tags = []

    priority = str(data.get("priority") or "medium").strip() or "medium"

    meta = {
        "id": path.stem,
        "name": str(data.get("name") or path.stem).strip() or path.stem,
        "description": str(data.get("description") or "").strip(),
        "priority": priority,
        "tags": tags,
        "case_flows": flows,
        "group_id": group_id,
        "file_name": path.name,
        # 参考系统不落盘更新时间，统一用文件修改时间
        "updated_at": _mtime_text(path),
    }
    return meta


def _write(path: Path, data: dict) -> None:
    """原子写入 YAML，避免中途异常留下半截文件。"""
    ensure_dir(path.parent)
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
            f"编排文件写入失败：{path.name}，请检查项目工作空间目录是否可写",
        ) from exc


def _normalize_task(node: dict) -> dict:
    """按参考系统字段顺序整理节点，测试用例的 type 与 case_type 均为用例类型。"""
    if not isinstance(node, dict):
        return node

    node_type = str(node.get("type") or "").strip()
    inputs = node.get("input_datas")
    outputs = node.get("output_datas")
    base = {
        "title": str(node.get("title") or "").strip(),
        "type": node_type,
        "source_id": str(node.get("source_id") or "").strip(),
        "input_datas": inputs if isinstance(inputs, list) else [],
        "output_datas": outputs if isinstance(outputs, list) else [],
    }
    if node_type == "dynamic-function":
        return base

    case_type = str(
        node.get("case_type") or ("" if node_type == "test-case" else node_type)
    ).strip()
    return {
        "title": base["title"],
        "type": case_type or node_type,
        "case_type": case_type or node_type,
        "source_id": base["source_id"],
        "input_datas": base["input_datas"],
        "output_datas": base["output_datas"],
    }


def _payload(
    name: str,
    description: str,
    priority: str = "medium",
    tags: list | None = None,
    case_flows: list | None = None,
    group_id: str | None = None,
) -> dict:
    """组装落盘字段：case_flows 固定为一个分组，节点放在 tasks 中。"""
    flow_tags = list(tags or [])
    return {
        "name": name,
        "priority": priority,
        "tags": flow_tags,
        "description": description,
        "case_flows": [
            {
                "id": group_id or str(uuid.uuid4()),
                "title": name,
                "priority": priority,
                # 复制一份，避免 PyYAML 对相同列表输出锚点/别名
                "tags": list(flow_tags),
                "tasks": [_normalize_task(node) for node in (case_flows or [])],
            }
        ],
    }


def _to_list_item(meta: dict) -> dict:
    return {
        "id": meta["id"],
        "name": meta["name"],
        "description": meta["description"],
        "priority": meta["priority"],
        "tags": meta["tags"],
        "node_count": len(meta["case_flows"]),
        "updated_at": meta["updated_at"],
        "file_name": meta["file_name"],
    }


def _flow_files(root: Path) -> list[Path]:
    """列出编排文件（跳过隐藏文件），按文件名排序。"""
    try:
        return sorted(
            (
                item
                for item in root.iterdir()
                if item.is_file() and item.suffix.lower() in FLOW_SUFFIXES
            ),
            key=lambda item: item.name.lower(),
        )
    except OSError as exc:
        raise AppError(500, "编排目录读取失败，请检查项目工作空间目录权限") from exc


def list_flows(project: Project) -> list[dict]:
    """编排列表：最近更新的排在前面。"""
    root = _root(project)
    items = [_to_list_item(_load(path)) for path in _flow_files(root)]
    items.sort(key=lambda item: (item["updated_at"], item["name"]), reverse=True)
    return items


def get_flow(project: Project, flow_id: str) -> dict:
    """编排详情：返回节点列表。"""
    root = _root(project)
    path = _flow_path(root, flow_id)
    meta = _load(path)
    item = _to_list_item(meta)
    item.update({"case_flows": meta["case_flows"]})
    return item


def create_flow(project: Project, payload: FlowCreate) -> dict:
    """新增编排：生成 UUID v4 作为文件名，节点列表初始为空。"""
    root = _root(project)
    flow_id = str(uuid.uuid4())
    path = root / f"{flow_id}.yaml"
    _write(path, _payload(payload.name, payload.description, payload.priority))
    return get_flow(project, flow_id)


def update_flow(project: Project, flow_id: str, payload: FlowUpdate) -> dict:
    """编辑编排：写回名称、说明、用例等级与节点列表，文件修改时间即更新时间。"""
    root = _root(project)
    path = _flow_path(root, flow_id)
    meta = _load(path)

    case_flows = meta["case_flows"] if payload.case_flows is None else payload.case_flows
    priority = payload.priority or meta["priority"]
    _write(
        path,
        _payload(
            payload.name,
            payload.description,
            priority,
            meta["tags"],
            case_flows,
            group_id=meta["group_id"] or None,
        ),
    )
    return get_flow(project, flow_id)


def copy_flow(project: Project, flow_id: str) -> dict:
    """复制编排：新的 UUID + 名称追加「-副本」，节点内容一并带过去。"""
    root = _root(project)
    source = _flow_path(root, flow_id)
    meta = _load(source)

    new_id = str(uuid.uuid4())
    data = _payload(
        f"{meta['name']}-副本",
        meta["description"],
        meta["priority"],
        copy.deepcopy(meta["tags"]),
        copy.deepcopy(meta["case_flows"]),
    )
    _write(root / f"{new_id}.yaml", data)
    return get_flow(project, new_id)


def delete_flow(project: Project, flow_id: str) -> None:
    """删除编排对应的 YAML 文件。"""
    root = _root(project)
    path = _flow_path(root, flow_id)
    try:
        path.unlink()
    except OSError as exc:
        raise AppError(500, f"编排文件删除失败：{path.name}，请检查文件权限") from exc
