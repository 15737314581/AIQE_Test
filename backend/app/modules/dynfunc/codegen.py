"""动态函数代码生成、解析与安全校验。

函数文件格式：

````python
# -*- coding: utf-8 -*-
# AIQE-META: {"code": "...", "name": "...", ...}

import json


def execute(env_context="{}", params=None):
    ...
    # >>> AIQE-PARAMS-BEGIN
    # 按输入参数配置自动注入同名变量
    # <<< AIQE-PARAMS-END

    # >>> AIQE-BODY-BEGIN
    # 用户在编辑器中维护的业务代码
    # <<< AIQE-BODY-END
````

元数据以注释形式保存在文件首部，保证「一个函数一个 .py 文件」，
既能在工作空间中直接查看，也能被平台重新解析。
"""

import ast
import json
import textwrap

from app.core.exceptions import AppError

META_PREFIX = "# AIQE-META:"
# 旧版/外部生成器使用的元数据标记，读取时兼容
LEGACY_META_PREFIX = "# AIQE_DYNAMIC_FUNCTION_META"
BODY_BEGIN = "# >>> AIQE-BODY-BEGIN"
BODY_END = "# <<< AIQE-BODY-END"

# 基础安全校验：禁止访问系统/网络/进程等高风险能力
FORBIDDEN_MODULES = {
    "os",
    "sys",
    "subprocess",
    "shutil",
    "socket",
    "socketserver",
    "http",
    "importlib",
    "ctypes",
    "builtins",
    "pickle",
    "marshal",
    "multiprocessing",
    "threading",
    "pty",
    "fcntl",
    "resource",
    "signal",
}
FORBIDDEN_CALLS = {
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "input",
    "breakpoint",
    "globals",
    "locals",
}
FORBIDDEN_NAMES = {"__builtins__", "__loader__", "__spec__", "__import__"}


def normalize_param(item: dict) -> dict:
    """把参数规范为固定字段，兼容手动编辑的元数据。"""
    value = item.get("default")
    return {
        "code": str(item.get("code") or "").strip(),
        "name": str(item.get("name") or "").strip(),
        "type": str(item.get("type") or "string").strip() or "string",
        "required": bool(item.get("required")),
        "default": "" if value is None else str(value),
        "description": str(item.get("description") or "").strip(),
        "test_value": "" if item.get("test_value") is None else str(item.get("test_value")),
    }


def normalize_output(item: dict) -> dict:
    """把输出声明规范为固定字段。"""
    return {
        "key": str(item.get("key") or "").strip(),
        "name": str(item.get("name") or "").strip(),
        "type": str(item.get("type") or "any").strip() or "any",
        "description": str(item.get("description") or "").strip(),
    }


def _normalize_params(items) -> list[dict]:
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        if not isinstance(item, dict):
            continue
        param = normalize_param(item)
        if param["code"]:
            param["name"] = param["name"] or param["code"]
            result.append(param)
    return result


def _normalize_outputs(items) -> list[dict]:
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        if not isinstance(item, dict):
            continue
        output = normalize_output(item)
        if output["key"]:
            output["name"] = output["name"] or output["key"]
            result.append(output)
    return result


def parse_file(text: str, fallback_code: str) -> tuple[dict, str]:
    """解析函数文件，返回 (元数据, 代码体)。

    没有 AIQE-META 的手动文件按文件名补默认元数据，代码体取整段源码。
    """
    meta = {
        "code": fallback_code,
        "name": fallback_code,
        "description": "",
        "enabled": True,
        "params": [],
        "outputs": [],
    }

    lines = text.splitlines()
    parsed = False
    for line in lines:
        if not line.startswith(META_PREFIX):
            continue
        raw = line[len(META_PREFIX) :].strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            break
        if not isinstance(data, dict):
            break
        meta["code"] = str(data.get("code") or fallback_code)
        meta["name"] = str(data.get("name") or fallback_code)
        meta["description"] = str(data.get("description") or "")
        meta["enabled"] = bool(data.get("enabled", True))
        meta["params"] = _normalize_params(data.get("params"))
        meta["outputs"] = _normalize_outputs(data.get("outputs"))
        parsed = True
        break

    if not parsed:
        meta = _parse_legacy_meta(lines, meta, fallback_code)

    begin = end = None
    for index, line in enumerate(lines):
        if BODY_BEGIN in line:
            begin = index
        elif BODY_END in line and begin is not None:
            end = index
            break

    if begin is not None and end is not None:
        body = textwrap.dedent("\n".join(lines[begin + 1 : end])).strip("\n")
    else:
        # 兼容手工放入的函数文件：除元数据与编码声明外整体作为代码体
        body = "\n".join(
            line
            for line in lines
            if not line.startswith(META_PREFIX)
            and not line.startswith(LEGACY_META_PREFIX)
            and not line.startswith("# -*- coding")
        ).strip("\n")

    return meta, body


def _parse_legacy_meta(lines: list[str], meta: dict, fallback_code: str) -> dict:
    """解析旧版元数据标记，字段名映射到当前结构。"""
    for line in lines:
        if not line.startswith(LEGACY_META_PREFIX):
            continue
        raw = line[len(LEGACY_META_PREFIX) :].lstrip(": ").strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            break
        if not isinstance(data, dict):
            break
        meta["code"] = str(data.get("function_code") or fallback_code)
        meta["name"] = str(data.get("function_name") or meta["code"])
        meta["description"] = str(data.get("description") or "")
        meta["enabled"] = bool(data.get("enabled", True))
        meta["params"] = _normalize_params(
            [_map_value_type(item, param=True) for item in data.get("params") or []]
        )
        meta["outputs"] = _normalize_outputs(
            [_map_value_type(item) for item in data.get("outputs") or []]
        )
        break
    return meta


def _map_value_type(item, param: bool = False) -> dict:
    """旧字段 value_type/key 映射为当前 type/code。"""
    if not isinstance(item, dict):
        return {}
    mapped = dict(item)
    if "type" not in mapped and "value_type" in mapped:
        mapped["type"] = mapped["value_type"]
    if param and "code" not in mapped and "key" in mapped:
        mapped["code"] = mapped["key"]
    return mapped


def _default_literal(param: dict) -> str:
    """按参数类型生成默认值字面量，非法默认值退回类型零值。"""
    kind = param.get("type") or "string"
    raw = (param.get("default") or "").strip()

    if kind == "integer":
        try:
            return str(int(raw)) if raw else "0"
        except ValueError:
            return "0"
    if kind == "number":
        try:
            return repr(float(raw)) if raw else "0.0"
        except ValueError:
            return "0.0"
    if kind == "boolean":
        return "True" if raw.lower() in {"true", "1", "yes", "on"} else "False"
    if kind in {"array", "object"}:
        empty = "[]" if kind == "array" else "{}"
        expected = list if kind == "array" else dict
        if raw:
            try:
                value = json.loads(raw)
                if isinstance(value, expected):
                    # 先序列化为 JSON 字符串，再作为 Python 字面量嵌入
                    return f"json.loads({json.dumps(json.dumps(value, ensure_ascii=False), ensure_ascii=False)})"
            except json.JSONDecodeError:
                pass
        return empty
    return json.dumps(raw, ensure_ascii=False)


def _value_expression(param: dict) -> str:
    """生成从 params 读取参数并做类型转换的表达式。"""
    code = param["code"]
    kind = param.get("type") or "string"
    required = bool(param.get("required"))

    if required:
        raw = f'params["{code}"]'
        if kind == "string":
            return f"str({raw})"
        if kind == "integer":
            return f"int({raw})"
        if kind == "number":
            return f"float({raw})"
        if kind == "boolean":
            return f"bool({raw})"
        return raw

    default = _default_literal(param)
    raw = f'params.get("{code}")'
    if kind == "string":
        return f"str({raw} if {raw} is not None else {default})"
    if kind in {"integer", "number"}:
        cast = "int" if kind == "integer" else "float"
        return f'{cast}({raw} if {raw} not in (None, "") else {default})'
    if kind == "boolean":
        return f"bool({raw}) if {raw} is not None else {default}"
    return f"{raw} if {raw} is not None else {default}"


def _build_assignments(params: list[dict]) -> str:
    """按参数配置生成执行入口中的参数注入代码。"""
    if not params:
        return ""

    lines = []
    for param in params:
        description = (param.get("description") or "").replace("\n", " ").strip()
        if description:
            lines.append(f"    # {description[:80]}")
        lines.append(f"    {param['code']} = {_value_expression(param)}")
    return "\n".join(lines)


def build_file(meta: dict, body: str) -> str:
    """把元数据与业务代码组装成完整的函数文件。"""
    body_text = textwrap.indent(body.rstrip("\n"), "    ")
    assignments = _build_assignments(meta.get("params") or [])

    lines = [
        "# -*- coding: utf-8 -*-",
        f"{META_PREFIX} {json.dumps(meta, ensure_ascii=False)}",
        "",
        "import json",
        "",
        "",
        'def execute(env_context="{}", params=None):',
        '    """AIQE 标准执行入口。',
        "",
        "    :param env_context: 环境变量上下文（JSON 字符串）",
        "    :param params: 输入参数（dict）",
        '    """',
        '    context = json.loads(env_context or "{}")',
        "    params = params or {}",
        "",
    ]

    if assignments:
        lines += [
            "    # >>> AIQE-PARAMS-BEGIN",
            assignments,
            "    # <<< AIQE-PARAMS-END",
            "",
        ]

    lines += [
        "    # >>> AIQE-BODY-BEGIN",
        body_text,
        "    # <<< AIQE-BODY-END",
    ]
    return "\n".join(lines) + "\n"


def _forbidden_message(node, detail: str) -> AppError:
    line = max(1, getattr(node, "lineno", 1) - 1)
    return AppError(422, f"代码包含不允许的内容：{detail}（第 {line} 行）")


def validate_body(body: str) -> None:
    """保存前做语法与基础安全校验，非法内容抛 422。"""
    if not (body or "").strip():
        raise AppError(422, "代码体不能为空")

    wrapped = 'def execute(env_context="{}", params=None):\n' + textwrap.indent(
        body, "    "
    )
    try:
        tree = ast.parse(wrapped)
    except SyntaxError as exc:
        line = max(1, (exc.lineno or 1) - 1)
        raise AppError(422, f"代码语法错误：第 {line} 行，{exc.msg}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_module = alias.name.split(".")[0]
                if root_module in FORBIDDEN_MODULES:
                    raise _forbidden_message(node, f"导入模块 {root_module}")
        elif isinstance(node, ast.ImportFrom):
            root_module = (node.module or "").split(".")[0]
            if root_module in FORBIDDEN_MODULES:
                raise _forbidden_message(node, f"导入模块 {root_module}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in FORBIDDEN_CALLS:
                raise _forbidden_message(node, f"调用 {node.func.id}()")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            raise _forbidden_message(node, f"访问 {node.id}")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr.endswith("__"):
            raise _forbidden_message(node, f"访问魔术属性 {node.attr}")
