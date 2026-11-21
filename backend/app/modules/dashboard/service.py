"""全局数据报表：汇总当前项目工作空间下的手工与自动化测试数据。

手工用例：``AI-测试用例/<模块>/*.md``，每个文件内以二级标题（``## ``）划分用例，
用例信息表格中的「用例名称 / 优先级」用于识别与统计。
自动化数据：``AI-自动化测试编排``、``AI-自动化测试计划``、``AI-自动化测试报告``。
目录缺失时返回零值，保证报表页面始终可用。
"""

import re
from datetime import datetime
from pathlib import Path

from app.core.exceptions import AppError
from app.modules.flow import service as flow_service
from app.modules.plan import service as plan_service
from app.modules.project.models import Project
from app.modules.report import service as report_service

CASE_DIR_NAME = "AI-测试用例"
TREND_LIMIT = 10

# 二级标题即一条用例；用例信息为 Markdown 表格
CASE_HEADING = re.compile(r"(?m)^##\s+(.+?)\s*$")
CASE_NAME_ROW = re.compile(r"(?m)^\|\s*用例名称\s*\|\s*(.+?)\s*\|")
PRIORITY_ROW = re.compile(r"(?m)^\|\s*优先级\s*\|\s*(.+?)\s*\|")
PRIORITY_VALUE = re.compile(r"P\d+", re.IGNORECASE)

ROOT_MODULE_NAME = "根目录"
UNKNOWN_PRIORITY = "未标注"
PRIORITY_ORDER = ["P0", "P1", "P2", "P3"]


def _manual_root(project: Project) -> Path:
    return Path(project.workspace_path) / CASE_DIR_NAME


def _module_name(path: Path, root: Path) -> str:
    """用例所属模块：取 AI-测试用例 下的一级目录，根目录文件单独归组。"""
    try:
        relative = path.parent.relative_to(root)
    except ValueError:
        return ROOT_MODULE_NAME
    parts = relative.parts
    return parts[0] if parts else ROOT_MODULE_NAME


def _case_sections(text: str) -> list[str]:
    """按二级标题切分用例段落，返回标题之后的正文列表。"""
    matches = list(CASE_HEADING.finditer(text))
    sections: list[str] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections.append(text[match.end() : end])
    return sections


def _priority_value(raw: str) -> str:
    matched = PRIORITY_VALUE.search(raw or "")
    return matched.group(0).upper() if matched else UNKNOWN_PRIORITY


def _manual_stats(project: Project) -> dict:
    root = _manual_root(project)
    modules: dict[str, int] = {}
    priorities: dict[str, int] = {}
    file_count = 0

    if root.is_dir():
        paths = sorted(
            path
            for path in root.rglob("*.md")
            if path.is_file()
            and not any(part.startswith(".") for part in path.relative_to(root).parts)
        )
        for path in paths:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue

            count = 0
            for section in _case_sections(text):
                name = CASE_NAME_ROW.search(section)
                priority = PRIORITY_ROW.search(section)
                if not name and not priority:
                    continue
                count += 1
                key = _priority_value(priority.group(1) if priority else "")
                priorities[key] = priorities.get(key, 0) + 1

            # 兼容单用例文件：没有二级标题但包含用例信息表格
            if not count and (CASE_NAME_ROW.search(text) or PRIORITY_ROW.search(text)):
                count = 1
                match = PRIORITY_ROW.search(text)
                key = _priority_value(match.group(1) if match else "")
                priorities[key] = priorities.get(key, 0) + 1

            if count:
                module = _module_name(path, root)
                modules[module] = modules.get(module, 0) + count
                file_count += 1

    total = sum(modules.values())
    module_items = [
        {"name": name, "count": count}
        for name, count in sorted(modules.items(), key=lambda item: (-item[1], item[0]))
    ]

    ordered = [{"name": item, "count": priorities.get(item, 0)} for item in PRIORITY_ORDER]
    ordered = [item for item in ordered if item["count"] or item["name"] in ("P0", "P1", "P2")]
    if priorities.get(UNKNOWN_PRIORITY):
        ordered.append({"name": UNKNOWN_PRIORITY, "count": priorities[UNKNOWN_PRIORITY]})

    return {
        "total": total,
        "file_count": file_count,
        "modules": module_items,
        "priorities": ordered,
    }


def _flow_count(project: Project) -> int:
    try:
        return len(flow_service.list_flows(project))
    except AppError:
        return 0


def _plan_count(project: Project) -> int:
    try:
        return len(plan_service.list_plans(project))
    except AppError:
        return 0


def _run_key(run: dict) -> tuple[str, str]:
    """执行时间排序键：时间戳目录名优先，异常目录名按解析后的展示时间兜底。"""
    return (run.get("executed_at") or "", run.get("report_id") or "")


def _automation_stats(project: Project) -> dict:
    try:
        runs = report_service.all_runs(project)
    except AppError:
        runs = []

    run_count = len(runs)
    total_cases = sum(int(item.get("total") or 0) for item in runs)
    passed_cases = sum(int(item.get("passed") or 0) for item in runs)
    pass_rate = round(passed_cases / total_cases, 4) if total_cases else 0.0

    recent = sorted(runs, key=_run_key)[-TREND_LIMIT:]
    trend = [
        {
            "executed_at": item.get("executed_at") or "",
            "plan_id": item.get("plan_id") or "",
            "total": int(item.get("total") or 0),
            "passed": int(item.get("passed") or 0),
            "pass_rate": round(
                int(item.get("passed") or 0) / int(item.get("total") or 0), 4
            )
            if item.get("total")
            else 0.0,
        }
        for item in recent
    ]

    return {
        "flow_count": _flow_count(project),
        "plan_count": _plan_count(project),
        "run_count": run_count,
        "case_count": total_cases,
        "pass_rate": pass_rate,
        "trend": trend,
    }


def overview(project: Project) -> dict:
    """报表中心总览：手工统计 + 自动化统计。"""
    return {
        "project_id": project.id,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "manual": _manual_stats(project),
        "automation": _automation_stats(project),
    }
