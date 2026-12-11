"""AI 自动化测试报告：扫描工作空间报告目录并解析 allure-results。

目录约定：``AI-自动化测试报告/<测试计划ID>/<时间戳>/allure-results/*-result.json``
统计与 HTML 渲染全部基于 allure 结果 JSON，不依赖 allure 命令行。
"""

import base64
import html
import io
import json
import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from app.core.exceptions import AppError
from app.modules.project.models import Project

REPORT_DIR_NAME = "AI-自动化测试报告"
RESULT_DIR_NAME = "allure-results"
DIR_TIME_FORMAT = "%Y%m%d-%H%M%S"
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
PASSED_STATUS = "passed"
FAILED_STATUSES = ("failed", "broken")
STEP_DEPTH_LIMIT = 12
ATTACHMENT_TEXT_LIMIT = 120_000


def report_root(project: Project) -> Path:
    """报告根目录：工作空间 / AI-自动化测试报告。"""
    return Path(project.workspace_path) / REPORT_DIR_NAME


def _safe_child(root: Path, name: str) -> Path:
    """校验目录名合法且确实位于 root 下，避免路径穿越。"""
    text = (name or "").strip()
    if not text or text in (".", "..") or "/" in text or "\\" in text:
        raise AppError(400, "非法的报告标识")
    target = (root / text).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError as exc:
        raise AppError(400, "非法的报告标识") from exc
    return target


def _sub_dirs(path: Path) -> list[Path]:
    if not path.is_dir():
        return []
    try:
        return sorted(
            (item for item in path.iterdir() if item.is_dir()),
            key=lambda item: item.name,
            reverse=True,
        )
    except OSError as exc:
        raise AppError(500, f"报告目录读取失败：{exc}") from exc


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _dir_time(name: str, fallback: Path) -> str:
    """时间戳目录名转成可读时间，解析失败时退回目录修改时间。

    目录名可能带随机后缀（如 ``20261120-151604-234ab30c``），只取前 15 位解析。
    """
    try:
        return datetime.strptime(name[:15], DIR_TIME_FORMAT).strftime(TIME_FORMAT)
    except ValueError:
        try:
            return datetime.fromtimestamp(fallback.stat().st_mtime).strftime(TIME_FORMAT)
        except OSError:
            return ""


def _duration_text(duration_ms: int) -> str:
    if duration_ms <= 0:
        return "—"
    seconds = duration_ms / 1000
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, rest = divmod(seconds, 60)
    if minutes < 60:
        return f"{int(minutes)}m {rest:.0f}s"
    hours, minutes = divmod(int(minutes), 60)
    return f"{hours}h {minutes}m"


def _run_stats(run_dir: Path) -> dict:
    """统计单个执行目录下的用例数与耗时。"""
    results_dir = run_dir / RESULT_DIR_NAME
    total = passed = failed = skipped = 0
    starts: list[float] = []
    stops: list[float] = []
    fallback_ms = 0.0

    if results_dir.is_dir():
        for path in sorted(results_dir.glob("*-result.json")):
            data = _read_json(path)
            if data is None:
                continue
            total += 1
            status = str(data.get("status") or "").lower()
            if status == PASSED_STATUS:
                passed += 1
            elif status in FAILED_STATUSES:
                failed += 1
            else:
                skipped += 1

            start = _number(data.get("start"))
            stop = _number(data.get("stop"))
            if start > 0:
                starts.append(start)
            if stop > 0:
                stops.append(stop)
            if start > 0 and stop >= start:
                fallback_ms += stop - start

    if starts and stops and max(stops) >= min(starts):
        duration_ms = int(max(stops) - min(starts))
    else:
        duration_ms = int(fallback_ms)

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "duration_ms": duration_ms,
        "duration_text": _duration_text(duration_ms),
    }


def _run_item(run_dir: Path) -> dict:
    stats = _run_stats(run_dir)
    return {
        "report_id": run_dir.name,
        "executed_at": _dir_time(run_dir.name, run_dir),
        **stats,
    }


def _plan_dir(project: Project, plan_id: str) -> Path:
    return _safe_child(report_root(project), plan_id)


def _run_dir(project: Project, plan_id: str, report_id: str) -> Path:
    return _safe_child(_plan_dir(project, plan_id), report_id)


def list_runs(project: Project, plan_id: str) -> list[dict]:
    """某个计划下的全部执行，按时间戳倒序。"""
    plan_dir = _plan_dir(project, plan_id)
    if not plan_dir.is_dir():
        raise AppError(404, f"测试计划报告不存在：{plan_id}")
    return [_run_item(item) for item in _sub_dirs(plan_dir)]


def _summary(plan_id: str, runs: list[dict]) -> dict:
    total = sum(item["total"] for item in runs)
    passed = sum(item["passed"] for item in runs)
    failed = sum(item["failed"] for item in runs)
    skipped = sum(item["skipped"] for item in runs)
    return {
        "plan_id": plan_id,
        "run_count": len(runs),
        "total_cases": total,
        "passed_cases": passed,
        "failed_cases": failed,
        "skipped_cases": skipped,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "fail_rate": round(failed / total, 4) if total else 0.0,
    }


def list_plans(project: Project) -> list[dict]:
    """报告目录第一层子目录即测试计划 ID，返回每个计划的汇总。"""
    root = report_root(project)
    items: list[dict] = []
    for plan_dir in _sub_dirs(root):
        runs = [_run_item(item) for item in _sub_dirs(plan_dir)]
        items.append(_summary(plan_dir.name, runs))
    return sorted(items, key=lambda item: item["plan_id"])


def all_runs(project: Project) -> list[dict]:
    """所有计划下的全部执行记录，按执行时间倒序，附带所属计划 ID。"""
    items: list[dict] = []
    for plan_dir in _sub_dirs(report_root(project)):
        for run_dir in _sub_dirs(plan_dir):
            items.append({**_run_item(run_dir), "plan_id": plan_dir.name})
    return sorted(
        items,
        key=lambda item: (item["executed_at"], item["report_id"]),
        reverse=True,
    )


def plan_report(project: Project, plan_id: str) -> dict:
    """单个计划的汇总 + 每次执行明细。"""
    runs = list_runs(project, plan_id)
    return {**_summary(plan_id, runs), "runs": runs}


# ---------- 报告详情（系统内弹窗使用） ----------

_STATUS_META = {
    "passed": ("通过", "pass"),
    "failed": ("失败", "fail"),
    "broken": ("异常", "fail"),
    "skipped": ("跳过", "skip"),
    "unknown": ("未知", "skip"),
}

_MD_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_MD_UL = re.compile(r"^[-*]\s+(.*)$")
_MD_OL = re.compile(r"^\d+\.\s+(.*)$")
_MD_INLINE_CODE = re.compile(r"`([^`]+)`")
_MD_BOLD = re.compile(r"\*\*([^*]+)\*\*")
_MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def _status_meta(status: str) -> tuple[str, str]:
    return _STATUS_META.get(status, ("未知", "skip"))


def _escape(value) -> str:
    return html.escape("" if value is None else str(value))


def _duration_of(start: float, stop: float) -> str:
    """时间戳毫秒差转成耗时文本，缺失时用占位符。"""
    if start > 0 and stop >= start:
        return f"{(stop - start) / 1000:.3f}s"
    return "—"


def _inline_markdown(text: str) -> str:
    """行内 Markdown：先转义再处理行内代码、加粗与链接。"""
    text = _escape(text)
    text = _MD_INLINE_CODE.sub(r"<code>\1</code>", text)
    text = _MD_BOLD.sub(r"<strong>\1</strong>", text)
    text = _MD_LINK.sub(r"<a href='\2' target='_blank' rel='noopener'>\1</a>", text)
    return text


def markdown_to_html(source: str) -> str:
    """轻量 Markdown 渲染：标题、列表、代码块、段落与行内样式。

    仅覆盖测试日志常见的 Markdown 子集，不引入第三方依赖。
    """
    lines = source.replace("\r\n", "\n").split("\n")
    blocks: list[str] = []
    paragraph: list[str] = []
    list_tag: str | None = None

    def flush_paragraph() -> None:
        if paragraph:
            text = "<br />".join(_inline_markdown(item) for item in paragraph)
            blocks.append(f"<p>{text}</p>")
            paragraph.clear()

    def close_list() -> None:
        nonlocal list_tag
        if list_tag:
            blocks.append(f"</{list_tag}>")
            list_tag = None

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith("```"):
            flush_paragraph()
            close_list()
            lang = stripped[3:].strip()
            code: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index])
                index += 1
            label = f"<span class='md-code__lang'>{_escape(lang)}</span>" if lang else ""
            blocks.append(f"<div class='md-code'>{label}<pre>{_escape(chr(10).join(code))}</pre></div>")
            index += 1
            continue

        if not stripped:
            flush_paragraph()
            close_list()
            index += 1
            continue

        heading = _MD_HEADING.match(stripped)
        if heading:
            flush_paragraph()
            close_list()
            level = min(len(heading.group(1)) + 2, 6)
            blocks.append(f"<h{level}>{_inline_markdown(heading.group(2))}</h{level}>")
            index += 1
            continue

        unordered = _MD_UL.match(stripped)
        ordered = _MD_OL.match(stripped)
        if unordered or ordered:
            flush_paragraph()
            tag = "ul" if unordered else "ol"
            if list_tag != tag:
                close_list()
                blocks.append(f"<{tag}>")
                list_tag = tag
            item = unordered.group(1) if unordered else ordered.group(1)
            blocks.append(f"<li>{_inline_markdown(item)}</li>")
            index += 1
            continue

        paragraph.append(stripped)
        index += 1

    flush_paragraph()
    close_list()
    return "".join(blocks)


def _attachment_payload(item: dict, results_dir: Path) -> dict:
    """附件转成前端可渲染结构：图片给 data URI，文本给 Markdown HTML，JSON 给代码。"""
    name = str(item.get("name") or "附件")
    source = str(item.get("source") or "")
    mime = str(item.get("type") or "")
    payload = {"name": name, "type": mime, "kind": "empty", "html": "", "code": "", "data_uri": ""}

    path = results_dir / source if source else None
    if path is None or not path.is_file():
        return payload

    if mime.startswith("image/"):
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        payload.update(kind="image", data_uri=f"data:{mime};base64,{encoded}")
        return payload

    text = path.read_text(encoding="utf-8", errors="replace")
    if "json" in mime:
        try:
            text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            pass
        payload.update(kind="code", code=text[:ATTACHMENT_TEXT_LIMIT])
        return payload

    if len(text) > ATTACHMENT_TEXT_LIMIT:
        text = text[:ATTACHMENT_TEXT_LIMIT] + "\n\n_……（内容过长，已截断）_"
    payload.update(kind="markdown", html=markdown_to_html(text))
    return payload


TASK_FAIL_STATUSES = ("FAIL", "FAILED", "ERROR", "BROKEN")


def _task_failed(attachments: list[dict]) -> bool:
    """编排任务结果写在 Output JSON 里，status 为 FAIL 说明该步骤实际失败。

    allure 步骤状态只反映「执行时是否抛异常」，任务失败但流程继续执行时仍是 passed，
    因此需要以 Output 附件中的任务结果为准。
    """
    for attachment in attachments:
        if str(attachment.get("name") or "").lower() != "output":
            continue
        if attachment.get("kind") != "code" or "json" not in str(attachment.get("type") or ""):
            continue
        try:
            data = json.loads(attachment.get("code") or "")
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and str(data.get("status") or "").upper() in TASK_FAIL_STATUSES:
            return True
    return False


def _steps_payload(steps, results_dir: Path, depth: int = 1) -> list[dict]:
    """步骤树转成前端可渲染结构，状态优先取任务结果。"""
    if not isinstance(steps, list) or depth > STEP_DEPTH_LIMIT:
        return []
    items: list[dict] = []
    for step in steps:
        if not isinstance(step, dict):
            continue
        raw_status = str(step.get("status") or "").lower()
        # allure 未记录状态的步骤（如前置/后置）不展示状态文案
        label, css = _status_meta(raw_status) if raw_status else ("", "skip")
        attachments = [
            _attachment_payload(item, results_dir)
            for item in step.get("attachments") or []
            if isinstance(item, dict)
        ]
        if css != "fail" and _task_failed(attachments):
            label, css = _STATUS_META["failed"]
        items.append(
            {
                "name": step.get("name") or "未命名步骤",
                "status_label": label,
                "status_class": css,
                "duration_text": _duration_of(_number(step.get("start")), _number(step.get("stop"))),
                "attachments": attachments,
                "steps": _steps_payload(step.get("steps"), results_dir, depth + 1),
            }
        )
    return items


def _case_payload(path: Path, data: dict, results_dir: Path) -> tuple[dict, str]:
    status = str(data.get("status") or "").lower()
    label, css = _status_meta(status)
    labels = {
        str(item.get("name")): item.get("value")
        for item in data.get("labels") or []
        if isinstance(item, dict)
    }

    details = data.get("statusDetails") if isinstance(data.get("statusDetails"), dict) else {}
    description = str(data.get("description") or "")
    if not description and data.get("descriptionHtml"):
        description = re.sub(r"<[^>]+>", " ", str(data["descriptionHtml"]))

    payload = {
        "name": data.get("name") or path.stem,
        "status": status,
        "status_label": label,
        "status_class": css,
        "suite": labels.get("suite") or labels.get("parentSuite") or "",
        "duration_text": _duration_of(_number(data.get("start")), _number(data.get("stop"))),
        "description_html": markdown_to_html(description.strip()) if description.strip() else "",
        "message": details.get("message") or "",
        "trace": details.get("trace") or "",
        "steps": _steps_payload(data.get("steps"), results_dir),
        "attachments": [
            _attachment_payload(item, results_dir)
            for item in data.get("attachments") or []
            if isinstance(item, dict)
        ],
    }
    return payload, status


def _environment_payload(results_dir: Path) -> list[dict]:
    path = results_dir / "environment.properties"
    if not path.is_file():
        return []
    items: list[dict] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        items.append({"key": key.strip(), "value": value.strip()})
    return items


def _containers_payload(results_dir: Path) -> list[dict]:
    blocks: list[dict] = []
    for path in sorted(results_dir.glob("*-container.json")):
        data = _read_json(path)
        if not data:
            continue
        for key, title in (("befores", "前置准备"), ("afters", "后置清理")):
            steps = _steps_payload(data.get(key), results_dir)
            if steps:
                blocks.append({"title": title, "steps": steps})
    return blocks


def report_detail(project: Project, plan_id: str, report_id: str) -> dict:
    """单次执行的完整详情，供前端系统内弹窗渲染。"""
    run_dir = _run_dir(project, plan_id, report_id)
    results_dir = run_dir / RESULT_DIR_NAME
    if not results_dir.is_dir():
        raise AppError(404, f"未找到 allure-results 目录：{report_id}")

    cases: list[dict] = []
    stats = {"total": 0, "passed": 0, "failed": 0, "skipped": 0}
    starts: list[float] = []
    stops: list[float] = []

    for path in sorted(results_dir.glob("*-result.json")):
        data = _read_json(path)
        if data is None:
            continue
        case, status = _case_payload(path, data, results_dir)
        cases.append(case)
        stats["total"] += 1
        if status == PASSED_STATUS:
            stats["passed"] += 1
        elif status in FAILED_STATUSES:
            stats["failed"] += 1
        else:
            stats["skipped"] += 1
        start = _number(data.get("start"))
        stop = _number(data.get("stop"))
        if start > 0:
            starts.append(start)
        if stop > 0:
            stops.append(stop)

    duration_ms = int(max(stops) - min(starts)) if starts and stops and max(stops) >= min(starts) else 0
    return {
        "plan_id": plan_id,
        "report_id": report_id,
        "executed_at": _dir_time(report_id, run_dir),
        "duration_text": _duration_text(duration_ms),
        "stats": stats,
        "environment": _environment_payload(results_dir),
        "containers": _containers_payload(results_dir),
        "cases": cases,
    }


def zip_run(project: Project, plan_id: str, report_id: str) -> tuple[bytes, str]:
    """把单次执行目录打包成 zip（内存中生成）。"""
    run_dir = _run_dir(project, plan_id, report_id)
    if not run_dir.is_dir():
        raise AppError(404, f"报告不存在：{report_id}")

    buffer = io.BytesIO()
    try:
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(run_dir.rglob("*")):
                if path.is_file():
                    archive.write(path, arcname=str(path.relative_to(run_dir.parent)))
    except OSError as exc:
        raise AppError(500, f"报告打包失败：{exc}") from exc
    return buffer.getvalue(), f"{report_id}.zip"


def delete_run(project: Project, plan_id: str, report_id: str) -> None:
    """删除单次执行目录（时间戳目录）。"""
    run_dir = _run_dir(project, plan_id, report_id)
    if not run_dir.is_dir():
        raise AppError(404, f"报告不存在：{report_id}")
    try:
        shutil.rmtree(run_dir)
    except OSError as exc:
        raise AppError(500, f"报告删除失败：{exc}") from exc
