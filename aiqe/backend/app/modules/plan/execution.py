"""测试计划执行：调用 huace-test-runner，实时收集日志并写入执行记录。"""

import json
import os
import re
import shlex
import shutil
import subprocess
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import yaml

from app.core.config import settings
from app.core.exceptions import AppError
from app.modules.plan import service as plan_service
from app.modules.project.models import Project
from app.modules.project.workspace import ensure_dir

# 执行记录目录：工作空间 / AI-自动化测试记录 / 计划ID / 运行ID
RECORD_DIR_NAME = "AI-自动化测试记录"
# 执行器默认报告目录，用于解析每个编排的执行结果
REPORT_DIR_NAME = "AI-自动化测试报告"
# 环境变量目录，与平台「环境配置」共用
ENV_DIR_NAME = "AI-环境变量"
VAR_FILE = "env_var.yaml"
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
LOG_TAIL_LIMIT = 128 * 1024
FLOW_LOG_LIMIT = 8000
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
PASS_WORDS = ("PASSED", "PASS", "SUCCESS", "成功", "✅")
FAIL_WORDS = ("FAILED", "FAIL", "ERROR", "失败", "❌")
SKIP_WORDS = ("SKIPPED", "SKIP", "跳过", "⏭")


def _now_text() -> str:
    return datetime.now().strftime(TIME_FORMAT)


def _key(project: Project, plan_id: str) -> str:
    return f"{project.id}:{plan_id}"


def _record_root(project: Project, plan_id: str) -> Path:
    return Path(project.workspace_path) / RECORD_DIR_NAME / plan_id


def _record_dir(project: Project, plan_id: str, run_id: str) -> Path:
    return _record_root(project, plan_id) / run_id


def _runner_command() -> str:
    """解析执行器命令：支持 PATH 中的命令与绝对路径。"""
    value = (settings.test_runner_bin or "").strip() or "huace-test-runner"
    separators = [os.path.sep] + ([os.path.altsep] if os.path.altsep else [])
    if any(sep and sep in value for sep in separators):
        path = Path(os.path.expanduser(value))
        if not path.is_file():
            raise AppError(400, f"执行器不存在：{value}")
        return str(path)

    resolved = shutil.which(value)
    if not resolved:
        raise AppError(
            400,
            f"未找到执行器 {value}，请先安装并加入 PATH，"
            "或在 aiqe/backend/.env 配置 TEST_RUNNER_BIN",
        )
    return resolved


def _resolve_skills(project_dir: Path, value: str) -> str:
    """skills 目录允许相对路径，统一按项目工作空间解析。"""
    text = (value or "").strip().replace("\\", "/")
    path = Path(text).expanduser()
    if not path.is_absolute():
        path = project_dir / path
    return str(path)


@lru_cache(maxsize=8)
def _has_test_subcommand(runner: str) -> bool:
    """判断执行器是否提供 test 子命令。

    执行器存在两种形态：Phase5+ 的 pytest 集成版使用 ``test`` 子命令；
    agent 调度版直接接收 ``--project-dir/--plan-id``。按 ``test --help``
    的退出码自动选择，避免两种版本各写一套配置。
    """
    try:
        result = subprocess.run(
            [runner, "test", "--help"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if result.returncode != 0:
        return False
    # 顶层 --help 也会返回 0，需看 usage 行是否真的是 test 子命令
    output = f"{result.stdout}\n{result.stderr}"
    usage = next(
        (line for line in output.splitlines() if line.strip().lower().startswith("usage:")),
        "",
    )
    # usage: <prog> [test] ...，跳过程序名（其本身含 test 字样）
    tokens = usage.split()
    return "test" in tokens[2:]


def _flow_items(meta: dict) -> list[dict]:
    items: list[dict] = []
    flows = meta["flows"] if isinstance(meta["flows"], list) else []
    for item in flows:
        if isinstance(item, str):
            flow_id, name = item, item
        elif isinstance(item, dict):
            flow_id = str(item.get("sourceFlowId") or item.get("id") or "")
            # 平台写入 name，执行器参考样例使用 sourceFlowName，两者都兼容
            name = str(item.get("name") or item.get("sourceFlowName") or flow_id)
        else:
            continue
        if not flow_id:
            continue
        items.append(
            {
                "flowId": flow_id,
                "name": name,
                "status": "pending",
                "startedAt": "",
                "finishedAt": "",
                "durationMs": 0,
                "log": "",
            }
        )
    return items


def _save_record(directory: Path, record: dict) -> None:
    """原子写入 record.json，避免读取方拿到半截内容。"""
    ensure_dir(directory)
    path = directory / "record.json"
    text = json.dumps(record, ensure_ascii=False, indent=2)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        raise AppError(500, f"执行记录写入失败：{path}") from exc


def _append_log(directory: Path, line: str) -> None:
    try:
        with (directory / "run.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{line}\n")
    except OSError:
        # 日志文件写失败不阻断执行器运行
        pass


def _match_flow_progress(record: dict, line: str) -> bool:
    """根据执行器输出更新编排状态，返回是否有状态变化。"""
    upper = line.upper()
    changed = False
    now = _now_text()
    for flow in record["flows"]:
        name = flow["name"]
        if not name or name not in line:
            continue
        flow["log"] = (flow["log"] + f"{line}\n")[-FLOW_LOG_LIMIT:]
        status = ""
        if any(word in upper or word in line for word in PASS_WORDS):
            status = "success"
        elif any(word in upper or word in line for word in FAIL_WORDS):
            status = "failed"
        elif any(word in upper or word in line for word in SKIP_WORDS):
            status = "skipped"

        if status and flow["status"] != status:
            flow["status"] = status
            flow["startedAt"] = flow["startedAt"] or now
            flow["finishedAt"] = now
            changed = True
        elif not status and flow["status"] == "pending":
            flow["status"] = "running"
            flow["startedAt"] = now
            changed = True
    return changed


def _ms_text(value) -> str:
    try:
        if not value:
            return ""
        return datetime.fromtimestamp(float(value) / 1000).strftime(TIME_FORMAT)
    except (TypeError, ValueError, OSError):
        return ""


def _apply_allure(report_dir: Path, flows: list[dict]) -> None:
    """从 allure-results 中解析每个编排的最终状态。"""
    results = report_dir / "allure-results"
    if not results.is_dir():
        return
    for path in results.glob("*-result.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        name = str(data.get("name") or "")
        status = str(data.get("status") or "").lower()
        flow = next(
            (item for item in flows if item["name"] and item["name"] in name),
            None,
        )
        if not flow:
            continue
        if status == "passed":
            flow["status"] = "success"
        elif status in ("failed", "broken"):
            flow["status"] = "failed"
        elif status in ("skipped", "unknown"):
            flow["status"] = "skipped"
        flow["startedAt"] = _ms_text(data.get("start")) or flow["startedAt"]
        flow["finishedAt"] = _ms_text(data.get("stop")) or flow["finishedAt"]


def _find_report_dir(workspace: Path, plan_id: str, before: set[str]) -> Path | None:
    base = workspace / REPORT_DIR_NAME / plan_id
    if not base.is_dir():
        return None
    candidates = [item for item in base.iterdir() if item.is_dir() and item.name not in before]
    if not candidates:
        candidates = [item for item in base.iterdir() if item.is_dir()]
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.stat().st_mtime)


def _report_snapshot(workspace: Path, plan_id: str) -> set[str]:
    base = workspace / REPORT_DIR_NAME / plan_id
    if not base.is_dir():
        return set()
    return {item.name for item in base.iterdir() if item.is_dir()}


def _environment_vars(workspace: Path, meta: dict) -> dict[str, str]:
    """读取计划所选环境在平台「环境配置」中的变量，注入执行器进程。

    执行器要求 AGENT_AI_API_KEY 等变量存在于进程环境，而平台把它们保存在
    ``AI-环境变量/{环境key}/env_var.yaml``，这里统一注入，避免再维护一份 .env。
    """
    env_key = str(meta.get("environment_key") or "").strip()
    if not env_key:
        return {}
    path = workspace / ENV_DIR_NAME / env_key / VAR_FILE
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return {}
    if not isinstance(raw, dict):
        return {}

    values: dict[str, str] = {}
    for key, item in raw.items():
        value = item.get("value") if isinstance(item, dict) else item
        text = "" if value is None else str(value).strip()
        if text:
            values[str(key)] = text
    return values


def _log_notification(meta: dict) -> None:
    """通知占位：先打印到后台控制台，后续接入真实渠道。"""
    raw = meta["raw"].get("notification") if isinstance(meta["raw"], dict) else {}
    payload = raw if isinstance(raw, dict) else {}
    recipients = str(payload.get("recipients") or "").strip()
    channels = payload.get("channels") if isinstance(payload.get("channels"), list) else []
    print(
        f"将通知 {recipients or '（未配置接收人）'}"
        f"（渠道：{'、'.join(str(item) for item in channels) or '无'}）",
        flush=True,
    )


@dataclass
class RunState:
    run_id: str
    plan_id: str
    status: str = "running"
    logs: list[str] = field(default_factory=list)
    exit_code: int | None = None
    started_at: str = ""
    finished_at: str = ""
    record: dict = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)


_RUNS: dict[str, RunState] = {}
_REGISTRY_LOCK = threading.Lock()


def _append_line(state: RunState, directory: Path, line: str) -> None:
    with state.lock:
        state.logs.append(line)
    _append_log(directory, line)


def _pump(
    state: RunState,
    proc: subprocess.Popen,
    directory: Path,
    meta: dict,
    workspace: Path,
    plan_id: str,
    before_reports: set[str],
) -> None:
    try:
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = ANSI_RE.sub("", raw.rstrip("\n"))
            _append_line(state, directory, line)
            if _match_flow_progress(state.record, line):
                _save_record(directory, state.record)
    finally:
        code = proc.wait()
        finished = _now_text()
        report_dir = _find_report_dir(workspace, plan_id, before_reports)
        if report_dir:
            _apply_allure(report_dir, state.record["flows"])

        has_failed = any(item["status"] == "failed" for item in state.record["flows"])
        for flow in state.record["flows"]:
            if flow["status"] in ("pending", "running"):
                if code == 0:
                    flow["status"] = "success"
                elif has_failed:
                    flow["status"] = "skipped"
                else:
                    flow["status"] = "failed"
            flow["startedAt"] = flow["startedAt"] or state.started_at
            flow["finishedAt"] = flow["finishedAt"] or finished
            try:
                start = datetime.strptime(flow["startedAt"], TIME_FORMAT)
                end = datetime.strptime(flow["finishedAt"], TIME_FORMAT)
                flow["durationMs"] = max(int((end - start).total_seconds() * 1000), 0)
            except ValueError:
                flow["durationMs"] = 0

        state.exit_code = code
        state.finished_at = finished
        state.status = "success" if code == 0 else "failed"
        state.record["status"] = state.status
        state.record["exitCode"] = code
        state.record["finishedAt"] = finished
        _save_record(directory, state.record)
        _log_notification(meta)


def start_run(project: Project, plan_key: str, payload) -> dict:
    """启动执行器：一个计划同时只允许一个执行中的任务。"""
    directory, meta = plan_service.load_plan(project, plan_key)
    plan_id = directory.name
    if not meta["flows"]:
        raise AppError(400, "计划尚未选择编排文件，无法执行")

    key = _key(project, plan_id)
    with _REGISTRY_LOCK:
        current = _RUNS.get(key)
        if current and current.status == "running":
            raise AppError(409, "该计划正在执行中，请稍后再试")

    workspace = Path(project.workspace_path)
    project_dir = workspace
    runner = _runner_command()
    command = [runner]
    if _has_test_subcommand(runner):
        command.append("test")
    command.extend(
        [
            "--project-dir",
            str(project_dir),
            "--plan-id",
            plan_id,
            "--skills-dir",
            _resolve_skills(project_dir, payload.skills_dir),
            "--system-prompt",
            payload.system_prompt,
        ]
    )

    run_id = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"
    run_dir = _record_dir(project, plan_id, run_id)
    ensure_dir(run_dir)
    started_at = _now_text()
    record = {
        "runId": run_id,
        "planId": plan_id,
        "planName": meta["name"],
        "status": "running",
        "strategy": meta["execution_strategy"] or "serial",
        "environmentKey": meta["environment_key"],
        "command": shlex.join(command),
        "startedAt": started_at,
        "finishedAt": "",
        "exitCode": None,
        "flows": _flow_items(meta),
    }
    _save_record(run_dir, record)

    try:
        # 平台环境配置中的变量优先于后端进程环境，保证界面配置直接生效
        run_env = {**os.environ, "PYTHONUNBUFFERED": "1"}
        run_env.update(_environment_vars(workspace, meta))
        proc = subprocess.Popen(
            command,
            cwd=str(project_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=run_env,
        )
    except OSError as exc:
        record["status"] = "failed"
        record["finishedAt"] = _now_text()
        record["exitCode"] = -1
        _save_record(run_dir, record)
        raise AppError(500, f"执行器启动失败：{exc}") from exc

    state = RunState(
        run_id=run_id,
        plan_id=plan_id,
        started_at=started_at,
        record=record,
    )
    with _REGISTRY_LOCK:
        _RUNS[key] = state

    thread = threading.Thread(
        target=_pump,
        args=(
            state,
            proc,
            run_dir,
            meta,
            workspace,
            plan_id,
            _report_snapshot(workspace, plan_id),
        ),
        daemon=True,
    )
    thread.start()
    return {
        "run_id": run_id,
        "status": "running",
        "started_at": started_at,
        "command": shlex.join(command),
    }


def get_run(project: Project, plan_key: str, run_id: str, offset: int = 0) -> dict:
    """读取执行状态与增量日志。"""
    directory, _ = plan_service.load_plan(project, plan_key)
    plan_id = directory.name
    key = _key(project, plan_id)
    with _REGISTRY_LOCK:
        state = _RUNS.get(key)

    if state and state.run_id == run_id:
        with state.lock:
            start = max(offset, 0)
            logs = state.logs[start:]
            next_offset = len(state.logs)
            return {
                "run_id": run_id,
                "status": state.status,
                "exit_code": state.exit_code,
                "started_at": state.started_at,
                "finished_at": state.finished_at,
                "logs": logs,
                "next_offset": next_offset,
                "record": state.record,
            }

    record = _read_record(project, plan_id, run_id)
    if not record:
        raise AppError(404, f"执行记录不存在：{run_id}")
    lines = _read_log(project, plan_id, run_id)
    start = max(offset, 0)
    return {
        "run_id": run_id,
        "status": str(record.get("status") or ""),
        "exit_code": record.get("exitCode"),
        "started_at": str(record.get("startedAt") or ""),
        "finished_at": str(record.get("finishedAt") or ""),
        "logs": lines[start:],
        "next_offset": len(lines),
        "record": record,
    }


def _read_record(project: Project, plan_id: str, run_id: str) -> dict | None:
    path = _record_dir(project, plan_id, run_id) / "record.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_log(project: Project, plan_id: str, run_id: str) -> list[str]:
    path = _record_dir(project, plan_id, run_id) / "run.log"
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []


def _tail(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    return text[-LOG_TAIL_LIMIT:]


def list_runs(project: Project, plan_key: str) -> list[dict]:
    """读取当前计划的执行记录，最新的排在前面。"""
    directory, _ = plan_service.load_plan(project, plan_key)
    root = _record_root(project, directory.name)
    if not root.is_dir():
        return []
    items: list[dict] = []
    for path in sorted(root.iterdir(), reverse=True):
        if not path.is_dir() or path.name.startswith("."):
            continue
        record = _read_record(project, directory.name, path.name)
        if not record:
            continue
        record["log"] = _tail(path / "run.log")
        items.append(record)
        if len(items) >= 50:
            break
    return items


def latest_run(project: Project, plan_id: str) -> tuple[str, str]:
    """返回计划的最近执行状态与运行 ID，供列表卡片展示。"""
    key = _key(project, plan_id)
    with _REGISTRY_LOCK:
        state = _RUNS.get(key)
    if state:
        return state.status, state.run_id

    root = _record_root(project, plan_id)
    if not root.is_dir():
        return "", ""
    for path in sorted(root.iterdir(), reverse=True):
        if not path.is_dir() or path.name.startswith("."):
            continue
        record = _read_record(project, plan_id, path.name)
        if record:
            return str(record.get("status") or ""), str(record.get("runId") or path.name)
    return "", ""
