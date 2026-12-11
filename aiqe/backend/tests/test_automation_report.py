"""AI 自动化测试报告接口测试：扫描、汇总、HTML 渲染、zip 下载与删除。"""

import io
import json
import shutil
import zipfile
from pathlib import Path

import pytest

from app.core.config import settings

REPORT_DIR = "AI-自动化测试报告"
RESULT_DIR = "allure-results"
PLAN_ID = "测试计划A"
RUN_ID = "20261014-213334"


def _clean_report_dirs() -> None:
    """清理所有项目工作空间下的报告目录（数据库重置不删磁盘文件）。"""
    root = settings.workspace_root_path
    if not root.is_dir():
        return
    for project_dir in root.iterdir():
        if project_dir.is_dir():
            shutil.rmtree(project_dir / REPORT_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_reports():
    _clean_report_dirs()
    yield
    _clean_report_dirs()


@pytest.fixture()
def project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def _result(
    name: str,
    status: str,
    start: int,
    stop: int,
    suite: str = "回归",
    message: str = "",
    steps: list | None = None,
) -> dict:
    data = {
        "name": name,
        "status": status,
        "start": start,
        "stop": stop,
        "labels": [{"name": "suite", "value": suite}],
        "steps": steps or [],
    }
    if message:
        data["statusDetails"] = {"message": message, "trace": "Traceback: demo"}
    return data


def _write_run(project: dict, plan_id: str, run_id: str, results: list[dict]) -> Path:
    results_dir = Path(project["workspace_path"]) / REPORT_DIR / plan_id / run_id / RESULT_DIR
    results_dir.mkdir(parents=True, exist_ok=True)
    for index, item in enumerate(results):
        (results_dir / f"{index}-result.json").write_text(
            json.dumps(item, ensure_ascii=False), encoding="utf-8"
        )
    return results_dir


def _base_results() -> list[dict]:
    return [
        _result(
            "登录成功",
            "passed",
            1_700_000_000_000,
            1_700_000_001_500,
            steps=[
                {
                    "name": "输入账号密码",
                    "status": "passed",
                    "start": 1_700_000_000_000,
                    "stop": 1_700_000_000_500,
                    "attachments": [
                        {"name": "Detail", "source": "detail.txt", "type": "text/plain"},
                        {"name": "Output", "source": "output.json", "type": "application/json"},
                    ],
                }
            ],
        ),
        _result("生成反馈数据", "passed", 1_700_000_002_000, 1_700_000_003_000),
        _result(
            "发布反馈成功",
            "failed",
            1_700_000_004_000,
            1_700_000_005_000,
            message="元素未找到：提交按钮",
        ),
    ]


def _endpoint(project_id: int, suffix: str = "") -> str:
    return f"/api/v1/projects/{project_id}/automation-reports{suffix}"


def test_list_plan_summary(client, auth_headers, project):
    """两个时间戳目录 → 执行次数、通过率、失败率按用例汇总。"""
    _write_run(project, PLAN_ID, RUN_ID, _base_results())
    _write_run(
        project,
        PLAN_ID,
        "20261015-101010",
        [_result("冒烟", "passed", 1_700_100_000_000, 1_700_100_001_000)],
    )

    response = client.get(_endpoint(project["id"]), headers=auth_headers)
    assert response.status_code == 200
    items = response.json()["data"]
    assert [item["plan_id"] for item in items] == [PLAN_ID]

    summary = items[0]
    assert summary["run_count"] == 2
    assert summary["total_cases"] == 4
    assert summary["passed_cases"] == 3
    assert summary["failed_cases"] == 1
    assert summary["pass_rate"] == 0.75
    assert summary["fail_rate"] == 0.25


def test_plan_report_runs(client, auth_headers, project):
    """单次执行统计：用例数、耗时与执行时间，按时间戳倒序。"""
    _write_run(project, PLAN_ID, RUN_ID, _base_results())
    _write_run(
        project,
        PLAN_ID,
        "20261015-101010",
        [_result("冒烟", "passed", 1_700_100_000_000, 1_700_100_001_000)],
    )

    data = client.get(_endpoint(project["id"], f"/{PLAN_ID}"), headers=auth_headers).json()["data"]
    runs = data["runs"]
    assert [item["report_id"] for item in runs] == ["20261015-101010", RUN_ID]

    latest = runs[0]
    assert latest["executed_at"] == "2026-10-15 10:10:10"
    assert latest["total"] == 1
    assert latest["passed"] == 1
    assert latest["duration_text"] == "1.0s"

    earliest = runs[1]
    assert earliest["executed_at"] == "2026-10-14 21:33:34"
    assert earliest["total"] == 3
    assert earliest["failed"] == 1
    assert earliest["duration_ms"] == 5000


def test_report_detail(client, auth_headers, project):
    """报告详情返回用例、步骤耗时、Markdown 附件与环境信息。"""
    results_dir = _write_run(project, PLAN_ID, RUN_ID, _base_results())
    (results_dir / "detail.txt").write_text(
        "# 执行日志\n\n- 点击登录按钮成功\n\n```json\n{\"ok\": true}\n```", encoding="utf-8"
    )
    (results_dir / "environment.properties").write_text(
        "BASE_URL=https://demo.example.com\nMODEL=qwen-plus\n", encoding="utf-8"
    )
    # allure 步骤状态为 passed，但任务结果 FAIL，步骤应判定为失败
    (results_dir / "output.json").write_text(
        json.dumps({"status": "FAIL", "reason": "账号不存在", "outputs": {}}, ensure_ascii=False),
        encoding="utf-8",
    )

    response = client.get(
        _endpoint(project["id"], f"/{PLAN_ID}/{RUN_ID}/detail"), headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["stats"] == {"total": 3, "passed": 2, "failed": 1, "skipped": 0}
    assert data["duration_text"] == "5.0s"
    assert {"key": "BASE_URL", "value": "https://demo.example.com"} in data["environment"]

    cases = {item["name"]: item for item in data["cases"]}
    assert cases["发布反馈成功"]["status_class"] == "fail"
    assert cases["发布反馈成功"]["message"] == "元素未找到：提交按钮"

    login_step = cases["登录成功"]["steps"][0]
    assert login_step["duration_text"] == "0.500s"
    assert login_step["status_class"] == "fail"
    assert login_step["status_label"] == "失败"
    attachment = login_step["attachments"][0]
    assert attachment["kind"] == "markdown"
    assert "<h3>执行日志</h3>" in attachment["html"]
    assert "<li>点击登录按钮成功</li>" in attachment["html"]
    assert "md-code" in attachment["html"]


def test_download_and_delete(client, auth_headers, project):
    """下载为 zip，删除后目录真实移除。"""
    results_dir = _write_run(project, PLAN_ID, RUN_ID, _base_results())

    response = client.get(
        _endpoint(project["id"], f"/{PLAN_ID}/{RUN_ID}/download"), headers=auth_headers
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = archive.namelist()
    assert any(name.endswith("-result.json") for name in names)

    deleted = client.delete(
        _endpoint(project["id"], f"/{PLAN_ID}/{RUN_ID}"), headers=auth_headers
    )
    assert deleted.status_code == 200
    assert not results_dir.parent.exists()

    data = client.get(_endpoint(project["id"], f"/{PLAN_ID}"), headers=auth_headers).json()["data"]
    assert data["runs"] == []
    assert data["run_count"] == 0


def test_missing_and_illegal_id(client, auth_headers, project):
    """不存在的计划/报告返回 404，路径穿越返回 400。"""
    missing_plan = client.get(_endpoint(project["id"], "/不存在的计划"), headers=auth_headers)
    assert missing_plan.status_code == 404

    path = _endpoint(project["id"], "/%2E%2E")
    traversal = client.get(path, headers=auth_headers)
    assert traversal.status_code == 400
