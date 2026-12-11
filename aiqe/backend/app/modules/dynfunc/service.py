"""AI-动态函数管理业务逻辑。

存储约定：每个项目在工作空间下维护独立的函数目录，
路径为 ``{workspace}/AI-动态函数管理/{类型}/{函数代码}.py``，
旧数据位于 ``{workspace}/AI-自动化测试/AI-动态函数管理``，读取时自动兼容。
函数元数据以 ``# AIQE-META`` 注释保存在 .py 文件首部，代码体使用标记包裹。
"""

import contextlib
import io
import json
import os
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.dynfunc import codegen
from app.modules.dynfunc.schemas import FunctionCreate, FunctionRunIn, FunctionUpdate
from app.modules.env import service as env_service
from app.modules.project.models import Project
from app.modules.project.service import get_project
from app.modules.project.workspace import ensure_dir

# 函数目录固定为：工作空间 / AI-自动化测试 / AI-动态函数管理
FUNC_GROUP_NAME = "AI-自动化测试"
FUNC_DIR_NAME = "AI-动态函数管理"

# 首次初始化时预置的类型目录
PRESET_TYPES = ("数据生成", "时间处理", "通用工具")


def _root(project: Project) -> Path:
    """函数根目录：优先工作空间根目录，兼容旧的 AI-自动化测试 子目录。"""
    workspace = Path(project.workspace_path)
    root = workspace / FUNC_DIR_NAME
    legacy = workspace / FUNC_GROUP_NAME / FUNC_DIR_NAME
    if not root.exists() and legacy.exists():
        root = legacy
    ensure_dir(root)
    # 目录可能已被工作空间初始化创建为空目录，此时补建预置类型
    if not any(item.is_dir() for item in root.iterdir()):
        for name in PRESET_TYPES:
            ensure_dir(root / name)
    return root


def _type_dirs(root: Path) -> list[Path]:
    """列出类型目录（跳过隐藏目录），按名称排序。"""
    try:
        return sorted(
            (item for item in root.iterdir() if item.is_dir() and not item.name.startswith(".")),
            key=lambda item: item.name.lower(),
        )
    except OSError as exc:
        raise AppError(500, f"函数类型目录读取失败：{exc}") from exc


def _get_type_dir(root: Path, type_name: str) -> Path:
    name = (type_name or "").strip()
    type_dir = root / name
    if not name or not type_dir.is_dir():
        raise AppError(404, f"函数类型不存在：{name}")
    return type_dir


def _function_files(type_dir: Path) -> list[Path]:
    try:
        return sorted(
            (item for item in type_dir.iterdir() if item.is_file() and item.suffix == ".py"),
            key=lambda item: item.name.lower(),
        )
    except OSError as exc:
        raise AppError(500, f"函数目录读取失败：{exc}") from exc


def _find_function(root: Path, code: str) -> tuple[Path, Path] | tuple[None, None]:
    """按函数代码查找文件，大小写不敏感。"""
    target = (code or "").strip().lower()
    if not target:
        return None, None
    for type_dir in _type_dirs(root):
        for path in _function_files(type_dir):
            if path.stem.lower() == target:
                return type_dir, path
    return None, None


def _ensure_code_available(root: Path, code: str) -> None:
    """函数代码在项目内唯一（大小写不敏感）。"""
    for type_dir in _type_dirs(root):
        for path in _function_files(type_dir):
            if path.stem.lower() == code.lower():
                raise AppError(409, f"函数代码已存在：{path.stem}")


def _write_text(path: Path, text: str) -> None:
    """原子写入，避免异常时留下半截文件。"""
    ensure_dir(path.parent)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise AppError(500, f"函数文件写入失败：{path.name}（{exc}）") from exc


def _load(path: Path) -> tuple[dict, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise AppError(500, f"函数文件读取失败：{path.name}（{exc}）") from exc
    except UnicodeDecodeError as exc:
        raise AppError(500, f"函数文件编码错误，仅支持 UTF-8：{path.name}") from exc

    meta, body = codegen.parse_file(text, path.stem)
    # 文件名是函数代码的唯一来源，避免元数据与磁盘不一致
    meta["code"] = path.stem
    return meta, body


def _item(path: Path, type_name: str, meta: dict) -> dict:
    try:
        updated_at = int(path.stat().st_mtime * 1000)
    except OSError:
        updated_at = 0
    return {
        "code": path.stem,
        "type": type_name,
        "name": meta["name"],
        "description": meta["description"],
        "enabled": meta["enabled"],
        "param_count": len(meta["params"]),
        "output_count": len(meta["outputs"]),
        "updated_at": updated_at,
    }


def _meta_from_payload(code: str, payload: FunctionUpdate | FunctionCreate) -> dict:
    params = []
    for item in payload.params:
        data = item.model_dump()
        data["name"] = data["name"] or data["code"]
        params.append(data)

    outputs = []
    for item in payload.outputs:
        data = item.model_dump()
        data["name"] = data["name"] or data["key"]
        outputs.append(data)

    return {
        "code": code,
        "name": payload.name,
        "description": payload.description,
        "enabled": payload.enabled,
        "params": params,
        "outputs": outputs,
    }


def list_types(project: Project) -> list[dict]:
    root = _root(project)
    return [
        {"name": type_dir.name, "count": len(_function_files(type_dir))}
        for type_dir in _type_dirs(root)
    ]


def create_type(project: Project, name: str) -> dict:
    root = _root(project)
    target = root / name
    if target.exists():
        raise AppError(409, f"函数类型已存在：{name}")
    ensure_dir(target)
    return {"name": name, "count": 0}


def rename_type(project: Project, old_name: str, new_name: str) -> dict:
    root = _root(project)
    source = _get_type_dir(root, old_name)
    if old_name == new_name:
        return {"name": new_name, "count": len(_function_files(source))}

    target = root / new_name
    if target.exists():
        raise AppError(409, f"函数类型已存在：{new_name}")

    try:
        source.rename(target)
    except OSError as exc:
        raise AppError(500, f"函数类型重命名失败：{exc}") from exc
    return {"name": new_name, "count": len(_function_files(target))}


def delete_type(project: Project, name: str) -> None:
    root = _root(project)
    type_dir = _get_type_dir(root, name)
    try:
        entries = list(type_dir.iterdir())
    except OSError as exc:
        raise AppError(500, f"函数类型目录读取失败：{exc}") from exc
    if entries:
        raise AppError(400, f"函数类型「{name}」下存在函数，请先删除函数")
    try:
        type_dir.rmdir()
    except OSError as exc:
        raise AppError(500, f"函数类型删除失败：{exc}") from exc


def list_functions(
    project: Project,
    keyword: str = "",
    type_name: str = "",
    include_disabled: bool = True,
) -> list[dict]:
    root = _root(project)
    dirs = _type_dirs(root)
    if type_name:
        dirs = [item for item in dirs if item.name == type_name]
        if not dirs:
            raise AppError(404, f"函数类型不存在：{type_name}")

    query = (keyword or "").strip().lower()
    items = []
    for type_dir in dirs:
        for path in _function_files(type_dir):
            meta, _ = _load(path)
            if not include_disabled and not meta["enabled"]:
                continue
            if query:
                haystack = f"{meta['code']} {meta['name']} {meta['description']}".lower()
                if query not in haystack:
                    continue
            items.append(_item(path, type_dir.name, meta))

    # 最近更新的函数排在前面
    items.sort(key=lambda item: (-item["updated_at"], item["type"], item["code"]))
    return items


def get_function(project: Project, code: str) -> dict:
    root = _root(project)
    type_dir, path = _find_function(root, code)
    if path is None:
        raise AppError(404, f"函数不存在：{code}")

    meta, body = _load(path)
    item = _item(path, type_dir.name, meta)
    item.update(
        {
            "params": meta["params"],
            "outputs": meta["outputs"],
            "body": body,
        }
    )
    return item


def create_function(project: Project, payload: FunctionCreate) -> dict:
    root = _root(project)
    type_dir = _get_type_dir(root, payload.type)
    _ensure_code_available(root, payload.code)
    codegen.validate_body(payload.body)

    path = type_dir / f"{payload.code}.py"
    meta = _meta_from_payload(payload.code, payload)
    _write_text(path, codegen.build_file(meta, payload.body))
    return get_function(project, payload.code)


def update_function(project: Project, code: str, payload: FunctionUpdate) -> dict:
    root = _root(project)
    current_type_dir, path = _find_function(root, code)
    if path is None:
        raise AppError(404, f"函数不存在：{code}")

    target_type_dir = _get_type_dir(root, payload.type)
    codegen.validate_body(payload.body)

    meta = _meta_from_payload(path.stem, payload)
    content = codegen.build_file(meta, payload.body)

    if target_type_dir.name != current_type_dir.name:
        target_path = target_type_dir / path.name
        if target_path.exists():
            raise AppError(409, f"目标类型下已存在同名函数：{path.stem}")
        _write_text(target_path, content)
        try:
            path.unlink()
        except OSError as exc:
            raise AppError(500, f"原函数文件删除失败：{path.name}（{exc}）") from exc
        path = target_path
    else:
        _write_text(path, content)

    return get_function(project, path.stem)


def toggle_function(project: Project, code: str) -> dict:
    root = _root(project)
    type_dir, path = _find_function(root, code)
    if path is None:
        raise AppError(404, f"函数不存在：{code}")

    meta, body = _load(path)
    meta["enabled"] = not meta["enabled"]
    _write_text(path, codegen.build_file(meta, body))
    item = _item(path, type_dir.name, meta)
    item.update({"params": meta["params"], "outputs": meta["outputs"], "body": body})
    return item


def delete_function(project: Project, code: str) -> None:
    root = _root(project)
    _, path = _find_function(root, code)
    if path is None:
        raise AppError(404, f"函数不存在：{code}")
    try:
        path.unlink()
    except OSError as exc:
        raise AppError(500, f"函数文件删除失败：{path.name}（{exc}）") from exc


def _jsonable(value):
    """把执行结果转换为可 JSON 序列化的结构。"""
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, default=str))
    except (TypeError, ValueError):
        return str(value)


def run_function(db: Session, project_id: int, code: str, payload: FunctionRunIn) -> dict:
    """执行已保存的函数，并把环境变量上下文注入执行入口。"""
    project = get_project(db, project_id)
    root = _root(project)
    _, path = _find_function(root, code)
    if path is None:
        raise AppError(404, f"函数不存在：{code}")

    meta, body = _load(path)
    if not meta["enabled"]:
        raise AppError(403, f"函数「{meta['name']}」已禁用，无法执行")

    codegen.validate_body(body)

    context = {}
    if payload.env_key:
        context = env_service.load_context(db, project_id, payload.env_key)["context"]

    source = codegen.build_file(meta, body)
    namespace = {"__name__": f"aiqe_dynamic_function_{path.stem}"}
    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()

    def stamp() -> str:
        """控制台日志时间戳，精确到毫秒。"""
        return datetime.now().strftime("%H:%M:%S.%f")[:-3]

    env_label = payload.env_key or "none"
    logs = [
        f"[{stamp()}] INFO  开始执行函数 {meta['code']}（{meta['name']}）",
        f"[{stamp()}] INFO  环境上下文：{env_label}（{len(context)} 个变量）",
        f"[{stamp()}] INFO  输入参数：{json.dumps(payload.params or {}, ensure_ascii=False)}",
    ]

    started = time.perf_counter()
    try:
        with contextlib.redirect_stdout(stdout_buffer), contextlib.redirect_stderr(stderr_buffer):
            exec(compile(source, str(path), "exec"), namespace)
            execute = namespace.get("execute")
            if not callable(execute):
                raise RuntimeError("函数缺少标准执行入口 execute")
            result = execute(json.dumps(context, ensure_ascii=False), payload.params or {})
    except KeyError as exc:
        missing = exc.args[0] if exc.args else "未知参数"
        raise AppError(400, f"缺少必填参数：{missing}") from exc
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - 用户代码异常需要原样反馈
        raise AppError(400, f"函数执行失败：{type(exc).__name__}: {exc}") from exc

    duration_ms = int((time.perf_counter() - started) * 1000)
    result_data = _jsonable(result)

    printed = stdout_buffer.getvalue().strip("\n")
    if printed:
        logs.append(printed)
    logs.append(f"[{stamp()}] INFO  执行完成，耗时 {duration_ms} ms")
    summary = json.dumps(result_data, ensure_ascii=False)
    logs.append(f"[{stamp()}] INFO  返回结果：{summary[:800]}{'...' if len(summary) > 800 else ''}")

    stderr_text = stderr_buffer.getvalue().strip("\n")
    return {
        "result": result_data,
        "env_context": context,
        "duration_ms": duration_ms,
        "stdout": "\n".join(logs)[-10000:],
        "stderr": stderr_text[-10000:],
    }
