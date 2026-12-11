"""测试计划立即执行：启动执行器、实时日志、执行记录与状态回写。

执行器用临时 stub 脚本代替，验证命令拼装与子进程管道，不依赖真实 huace-test-runner。
"""

import json
import shutil
import sys
import time
from pathlib import Path

import pytest

from app.core.config import settings
from app.modules.plan import execution

PLAN_DIR = "AI-自动化测试计划"
FLOW_DIR = "AI-自动化测试编排"
RECORD_DIR = "AI-自动化测试记录"
REPORT_DIR = "AI-自动化测试报告"
ENV_DIR_NAME = "AI-环境变量"
VAR_FILE = "env_var.yaml"

STUB = """#!{python}
import os
import sys
import time

exit_code = int(os.environ.get("STUB_RUNNER_EXIT", "0"))
delay = float(os.environ.get("STUB_RUNNER_DELAY", "0"))
word = "PASSED" if exit_code == 0 else "FAILED"
print("runner args: " + " ".join(sys.argv[1:]), flush=True)
print("agent-key: " + os.environ.get("AGENT_AI_API_KEY", "<none>"), flush=True)
print("登录后搜索 " + word, flush=True)
print("生成反馈数据 " + word, flush=True)
time.sleep(delay)
sys.exit(exit_code)
"""


def _clean_dirs(dir_name: str) -> None:
    root = settings.workspace_root_path
    if not root.is_dir():
        return
    for project_dir in root.iterdir():
        if project_dir.is_dir():
            shutil.rmtree(project_dir / dir_name, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_dirs():
    for name in (PLAN_DIR, FLOW_DIR, RECORD_DIR, REPORT_DIR):
        _clean_dirs(name)
    execution._RUNS.clear()
    yield
    for name in (PLAN_DIR, FLOW_DIR, RECORD_DIR, REPORT_DIR):
        _clean_dirs(name)
    execution._RUNS.clear()


@pytest.fixture()
def stub_runner(tmp_path, monkeypatch):
    """临时执行器：按环境变量控制退出码与耗时。"""
    path = tmp_path / "stub-test-runner"
    path.write_text(STUB.format(python=sys.executable), encoding="utf-8")
    path.chmod(0o755)
    monkeypatch.setattr(settings, "test_runner_bin", str(path))
    return path


def default_project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def create_flow(client, auth_headers, project_id: int, name: str) -> dict:
    response = client.post(
        f"/api/v1/projects/{project_id}/automation-flows",
        json={"name": name, "description": ""},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def create_plan(client, auth_headers, project_id: int, name: str = "回归计划") -> dict:
    response = client.post(
        f"/api/v1/projects/{project_id}/automation-plans",
        json={"name": name, "description": ""},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def configure_plan(client, auth_headers, project_id: int, plan_id: str, flow_ids: list[str]):
    response = client.put(
        f"/api/v1/projects/{project_id}/automation-plans/{plan_id}",
        json={
            "name": "回归计划",
            "description": "",
            "priority": "high",
            "flows": flow_ids,
            "environment_key": "default",
            "execution_strategy": "serial",
            "notification": {"channels": ["email"], "recipients": "qa@example.com"},
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def start_run(client, auth_headers, project_id: int, plan_id: str, **payload):
    return client.post(
        f"/api/v1/projects/{project_id}/automation-plans/{plan_id}/run",
        json=payload,
        headers=auth_headers,
    )


def wait_done(client, auth_headers, project_id: int, plan_id: str, run_id: str) -> dict:
    """轮询执行状态，直到不再是 running。"""
    url = (
        f"/api/v1/projects/{project_id}/automation-plans/{plan_id}"
        f"/run/{run_id}"
    )
    deadline = time.time() + 15
    while time.time() < deadline:
        response = client.get(url, headers=auth_headers)
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        if data["status"] != "running":
            return data
        time.sleep(0.1)
    raise AssertionError("执行器未在超时时间内结束")


def test_run_requires_flows(client, auth_headers, stub_runner):
    """未选择编排文件时拒绝执行。"""
    project = default_project(client, auth_headers)
    plan = create_plan(client, auth_headers, project["id"])

    response = start_run(client, auth_headers, project["id"], plan["id"])

    assert response.status_code == 400
    assert "编排" in response.json()["message"]


def test_run_missing_runner(client, auth_headers, monkeypatch):
    """执行器不存在时返回 400 并提示配置 TEST_RUNNER_BIN。"""
    project = default_project(client, auth_headers)
    first = create_flow(client, auth_headers, project["id"], "登录后搜索")
    plan = create_plan(client, auth_headers, project["id"])
    configure_plan(client, auth_headers, project["id"], plan["id"], [first["id"]])
    monkeypatch.setattr(settings, "test_runner_bin", "/nonexistent/huace-test-runner")

    response = start_run(client, auth_headers, project["id"], plan["id"])

    assert response.status_code == 400
    assert "执行器不存在" in response.json()["message"]


def test_run_success_writes_record_and_logs(client, auth_headers, stub_runner):
    """成功执行：命令包含全部参数，记录与日志落盘，列表状态回写。"""
    project = default_project(client, auth_headers)
    first = create_flow(client, auth_headers, project["id"], "登录后搜索")
    second = create_flow(client, auth_headers, project["id"], "生成反馈数据")
    plan = create_plan(client, auth_headers, project["id"])
    configure_plan(
        client, auth_headers, project["id"], plan["id"], [first["id"], second["id"]]
    )

    response = start_run(client, auth_headers, project["id"], plan["id"])
    assert response.status_code == 200, response.text
    info = response.json()["data"]
    assert info["status"] == "running"
    assert "--plan-id" in info["command"]
    assert plan["dir_name"] in info["command"]
    assert "--skills-dir" in info["command"]
    run_id = info["run_id"]

    data = wait_done(client, auth_headers, project["id"], plan["id"], run_id)
    assert data["status"] == "success"
    assert data["exit_code"] == 0
    assert any("runner args" in line for line in data["logs"])

    record_path = (
        Path(project["workspace_path"]) / RECORD_DIR / plan["dir_name"] / run_id / "record.json"
    )
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert record["status"] == "success"
    assert record["strategy"] == "serial"
    assert record["environmentKey"] == "default"
    assert [flow["status"] for flow in record["flows"]] == ["success", "success"]
    log_text = record_path.with_name("run.log").read_text(encoding="utf-8")
    assert "runner args" in log_text

    runs = client.get(
        f"/api/v1/projects/{project['id']}/automation-plans/{plan['id']}/runs",
        headers=auth_headers,
    ).json()["data"]
    assert runs[0]["runId"] == run_id
    assert runs[0]["flows"][0]["status"] == "success"
    assert "runner args" in runs[0]["log"]

    items = client.get(
        f"/api/v1/projects/{project['id']}/automation-plans", headers=auth_headers
    ).json()["data"]
    assert items[0]["run_status"] == "success"
    assert items[0]["last_run_id"] == run_id

    other = create_plan(client, auth_headers, project["id"], "另一计划")
    other_runs = client.get(
        f"/api/v1/projects/{project['id']}/automation-plans/{other['id']}/runs",
        headers=auth_headers,
    ).json()["data"]
    assert other_runs == []


def test_run_failed_marks_flows_failed(client, auth_headers, stub_runner, monkeypatch):
    """执行器非 0 退出：计划与编排状态均为失败，日志保留。"""
    monkeypatch.setenv("STUB_RUNNER_EXIT", "1")
    project = default_project(client, auth_headers)
    first = create_flow(client, auth_headers, project["id"], "登录后搜索")
    second = create_flow(client, auth_headers, project["id"], "生成反馈数据")
    plan = create_plan(client, auth_headers, project["id"])
    configure_plan(
        client, auth_headers, project["id"], plan["id"], [first["id"], second["id"]]
    )

    response = start_run(client, auth_headers, project["id"], plan["id"])
    assert response.status_code == 200, response.text
    run_id = response.json()["data"]["run_id"]

    data = wait_done(client, auth_headers, project["id"], plan["id"], run_id)
    assert data["status"] == "failed"
    assert data["exit_code"] == 1
    statuses = [item["status"] for item in data["record"]["flows"]]
    assert statuses == ["failed", "failed"]


def test_run_rejects_duplicate_start(client, auth_headers, stub_runner, monkeypatch):
    """同一计划运行中再次启动返回 409。"""
    monkeypatch.setenv("STUB_RUNNER_DELAY", "1")
    project = default_project(client, auth_headers)
    flow = create_flow(client, auth_headers, project["id"], "登录后搜索")
    plan = create_plan(client, auth_headers, project["id"])
    configure_plan(client, auth_headers, project["id"], plan["id"], [flow["id"]])

    response = start_run(client, auth_headers, project["id"], plan["id"])
    assert response.status_code == 200, response.text
    run_id = response.json()["data"]["run_id"]

    duplicate = start_run(client, auth_headers, project["id"], plan["id"])
    assert duplicate.status_code == 409
    assert "正在执行" in duplicate.json()["message"]

    wait_done(client, auth_headers, project["id"], plan["id"], run_id)


def test_run_injects_platform_env_vars(client, auth_headers, stub_runner, monkeypatch):
    """平台「环境配置」中的变量注入执行器进程，无需额外 .env。"""
    monkeypatch.delenv("AGENT_AI_API_KEY", raising=False)
    project = default_project(client, auth_headers)
    flow = create_flow(client, auth_headers, project["id"], "登录后搜索")
    plan = create_plan(client, auth_headers, project["id"])
    configure_plan(client, auth_headers, project["id"], plan["id"], [flow["id"]])

    env_dir = Path(project["workspace_path"]) / ENV_DIR_NAME / "default"
    env_dir.mkdir(parents=True, exist_ok=True)
    (env_dir / VAR_FILE).write_text(
        "AGENT_AI_API_KEY:\n"
        "  description: 千问大模型 Key\n"
        "  value: sk-from-platform\n",
        encoding="utf-8",
    )

    response = start_run(client, auth_headers, project["id"], plan["id"])
    assert response.status_code == 200, response.text
    run_id = response.json()["data"]["run_id"]

    try:
        data = wait_done(client, auth_headers, project["id"], plan["id"], run_id)
        assert data["status"] == "success"
        assert "agent-key: sk-from-platform" in data["logs"]
    finally:
        shutil.rmtree(env_dir, ignore_errors=True)


def test_get_unknown_run_returns_404(client, auth_headers):
    """读取不存在的执行记录返回 404。"""
    project = default_project(client, auth_headers)
    plan = create_plan(client, auth_headers, project["id"])

    response = client.get(
        f"/api/v1/projects/{project['id']}/automation-plans/{plan['id']}"
        "/run/20000101-000000-deadbeef",
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_detect_runner_cli_shape(tmp_path):
    """两种执行器 CLI 形态：带 test 子命令与直接传参。"""
    modern = tmp_path / "modern-runner"
    modern.write_text(
        '#!/bin/sh\necho "usage: huace-test-runner test [-h] [--project-dir DIR]"\n',
        encoding="utf-8",
    )
    modern.chmod(0o755)

    legacy = tmp_path / "legacy-runner"
    legacy.write_text(
        '#!/bin/sh\necho "usage: huace-test-runner [-h] --project-dir DIR --plan-id ID"\n',
        encoding="utf-8",
    )
    legacy.chmod(0o755)

    execution._has_test_subcommand.cache_clear()
    assert execution._has_test_subcommand(str(modern)) is True
    assert execution._has_test_subcommand(str(legacy)) is False
