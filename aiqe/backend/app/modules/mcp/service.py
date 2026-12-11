"""MCP 中心业务逻辑：读写项目工作空间下的 .aiqe/mcp/*.json 配置。"""

import json
import re
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.mcp.schemas import McpCreate, McpUpdate
from app.modules.project.service import get_project

MCP_SUBDIR = Path(".aiqe") / "mcp"
NAME_PATTERN = re.compile(r"^[\w\u4e00-\u9fa5][\w\u4e00-\u9fa5 ._-]{0,99}$")


def _validate_name(name: str) -> str:
    name = (name or "").strip()
    if not NAME_PATTERN.match(name) or ".." in name:
        raise AppError(422, "MCP 名称只能包含中文、字母、数字、空格、下划线、点或短横线（1-100 位）")
    return name


def mcp_root(db: Session, project_id: int) -> Path:
    """解析项目工作空间下的 .aiqe/mcp 目录。"""
    project = get_project(db, project_id)
    workspace = Path(project.workspace_path or "")
    if not project.workspace_path or not workspace.is_dir():
        raise AppError(404, "项目工作空间不存在，请先在工作空间页初始化项目目录")
    return workspace / MCP_SUBDIR


def _updated_at(path: Path) -> str:
    stamp = path.stat().st_mtime if path.exists() else 0
    return datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M")


def _detect_type(entry: dict) -> str:
    """按配置内容推断类型：有 command 为命令，有 url 为 HTTP。"""
    if entry.get("command"):
        return "command"
    if entry.get("url") or entry.get("serverUrl"):
        return "http"
    declared = str(entry.get("type") or "").strip().lower()
    if declared in ("command", "stdio"):
        return "command"
    if declared in ("http", "sse", "streamable-http"):
        return "http"
    return "unknown"


def _parse_file(path: Path) -> dict:
    """读取单个 MCP 配置文件，取第一个 server 作为列表项。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        servers = data.get("mcpServers") or {}
        entry = next((value for value in servers.values() if isinstance(value, dict)), {})
    except (json.JSONDecodeError, OSError, AttributeError):
        return {
            "name": path.stem,
            "type": "unknown",
            "description": "JSON 解析失败，请检查配置文件",
            "updated_at": _updated_at(path),
        }
    return {
        "name": path.stem,
        "type": _detect_type(entry),
        "description": str(entry.get("description") or ""),
        "updated_at": _updated_at(path),
    }


def list_mcps(db: Session, project_id: int) -> list[dict]:
    """列出当前项目下所有 MCP 配置，按更新时间倒序。"""
    root = mcp_root(db, project_id)
    if not root.is_dir():
        return []
    items = [_parse_file(path) for path in root.glob("*.json") if path.is_file()]
    items.sort(key=lambda item: item["updated_at"], reverse=True)
    return items


def _server_entry(data: dict, name: str) -> dict:
    """取出 mcpServers 下的目标配置；缺失时回退到第一个对象。"""
    servers = data.get("mcpServers")
    if not isinstance(servers, dict):
        return {}
    entry = servers.get(name)
    if isinstance(entry, dict):
        return entry
    return next((value for value in servers.values() if isinstance(value, dict)), {})


def get_mcp(db: Session, project_id: int, name: str) -> dict:
    """查看 MCP 配置：同时返回结构化字段与格式化 JSON 文本。"""
    root = mcp_root(db, project_id)
    file_path = root / f"{_validate_name(name)}.json"
    if not file_path.is_file():
        raise AppError(404, "MCP 配置不存在")
    try:
        data = json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AppError(400, "配置文件不是有效的 JSON") from exc
    if not isinstance(data, dict):
        raise AppError(400, "配置文件结构不正确")

    entry = _server_entry(data, file_path.stem)
    raw_args = entry.get("args")
    raw_env = entry.get("env")
    return {
        "name": file_path.stem,
        "type": _detect_type(entry),
        "command": str(entry.get("command") or ""),
        "args": [str(item) for item in raw_args] if isinstance(raw_args, list) else [],
        "url": str(entry.get("url") or entry.get("serverUrl") or ""),
        "env": (
            {str(key): "" if value is None else str(value) for key, value in raw_env.items()}
            if isinstance(raw_env, dict)
            else {}
        ),
        "description": str(entry.get("description") or ""),
        "updated_at": _updated_at(file_path),
        "content": json.dumps(data, ensure_ascii=False, indent=2),
    }


def _write_config(root: Path, name: str, entry: dict) -> dict:
    """写入 <name>.json，结构为 {"mcpServers": {name: entry}}。"""
    root.mkdir(parents=True, exist_ok=True)
    file_path = root / f"{name}.json"
    if file_path.exists():
        raise AppError(409, f"MCP「{name}」已存在")
    data = {"mcpServers": {name: {**entry, "description": entry.get("description", "")}}}
    file_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return _parse_file(file_path)


def create_mcp(db: Session, payload: McpCreate) -> dict:
    """表单方式新增 MCP。"""
    root = mcp_root(db, payload.project_id)
    name = _validate_name(payload.name)
    entry: dict = {
        "type": payload.type,
        "description": payload.description.strip(),
        "env": {key: value for key, value in payload.env.items() if key.strip()},
    }
    if payload.type == "command":
        # 与参考系统一致：按空白拆分，第一个为 command，其余作为 args
        parts = payload.target.split()
        entry["command"] = parts[0]
        if parts[1:]:
            entry["args"] = parts[1:]
    else:
        entry["url"] = payload.target.strip()
    return _write_config(root, name, entry)


def create_mcp_from_json(db: Session, project_id: int, content: str) -> dict:
    """JSON 方式新增：校验 mcpServers 结构，文件名取第一个 server 名称。"""
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise AppError(400, f"JSON 解析失败：{exc.msg}（第 {exc.lineno} 行）") from exc
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict) or not servers:
        raise AppError(400, "JSON 需包含非空的 mcpServers 对象")
    if len(servers) > 1:
        raise AppError(400, "一个配置文件请只包含一个 MCP")
    name = _validate_name(next(iter(servers)))
    entry = servers[name]
    if not isinstance(entry, dict):
        raise AppError(400, "mcpServers 下的配置必须是对象")

    root = mcp_root(db, project_id)
    return _write_config(root, name, entry)


def update_mcp(db: Session, project_id: int, name: str, payload: McpUpdate) -> dict:
    """保存详情页的修改：原地回写配置，名称变化时同步重命名文件。"""
    root = mcp_root(db, project_id)
    old_name = _validate_name(name)
    old_path = root / f"{old_name}.json"
    if not old_path.is_file():
        raise AppError(404, "MCP 配置不存在")
    try:
        data = json.loads(old_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise AppError(400, "配置文件不是有效的 JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers"), dict):
        raise AppError(400, "配置文件缺少 mcpServers")

    # 在原配置基础上合并，保留 headers 等未在表单中展示的字段
    entry = dict(_server_entry(data, old_name))
    entry["type"] = payload.type
    if payload.type == "command":
        entry.pop("url", None)
        entry.pop("serverUrl", None)
        entry["command"] = payload.command.strip()
        args = [item.strip() for item in payload.args if item.strip()]
        if args:
            entry["args"] = args
        else:
            entry.pop("args", None)
    else:
        entry.pop("command", None)
        entry.pop("args", None)
        entry["url"] = payload.url.strip()
    env = {key.strip(): value for key, value in payload.env.items() if key.strip()}
    if env:
        entry["env"] = env
    else:
        entry.pop("env", None)
    entry["description"] = payload.description.strip()

    new_name = _validate_name(payload.name)
    new_path = root / f"{new_name}.json"
    if new_name != old_name and new_path.exists():
        raise AppError(409, f"MCP「{new_name}」已存在")
    new_data = {**data, "mcpServers": {new_name: entry}}
    new_path.write_text(
        json.dumps(new_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if new_name != old_name:
        old_path.unlink()
    return get_mcp(db, project_id, new_name)


def update_mcp_from_json(
    db: Session, project_id: int, name: str, content: str
) -> dict:
    """按原始 JSON 保存配置：校验 mcpServers，服务名变化时同步重命名文件。"""
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise AppError(400, f"JSON 解析失败：{exc.msg}（第 {exc.lineno} 行）") from exc
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict) or not servers:
        raise AppError(400, "JSON 需包含非空的 mcpServers 对象")
    if len(servers) > 1:
        raise AppError(400, "一个配置文件请只包含一个 MCP")
    new_name = _validate_name(next(iter(servers)))
    if not isinstance(servers[new_name], dict):
        raise AppError(400, "mcpServers 下的配置必须是对象")

    root = mcp_root(db, project_id)
    old_name = _validate_name(name)
    old_path = root / f"{old_name}.json"
    if not old_path.is_file():
        raise AppError(404, "MCP 配置不存在")
    new_path = root / f"{new_name}.json"
    if new_name != old_name and new_path.exists():
        raise AppError(409, f"MCP「{new_name}」已存在")
    new_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if new_name != old_name:
        old_path.unlink()
    return get_mcp(db, project_id, new_name)


def delete_mcp(db: Session, project_id: int, name: str) -> None:
    """删除对应的 MCP 配置文件（二次确认由前端负责）。"""
    root = mcp_root(db, project_id)
    file_path = root / f"{_validate_name(name)}.json"
    if not file_path.is_file():
        raise AppError(404, "MCP 配置不存在")
    file_path.unlink()
