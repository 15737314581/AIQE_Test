"""全局数据报表接口测试：手工用例统计与自动化执行汇总。"""

import json
import shutil
from pathlib import Path

import pytest

from app.core.config import settings

CASE_DIR = "AI-测试用例"
FLOW_DIR = "AI-自动化测试编排"
PLAN_DIR = "AI-自动化测试计划"
REPORT_DIR = "AI-自动化测试报告"
RESULT_DIR = "allure-results"


def _clean_dirs() -> None:
    """数据库每个用例重置，工作空间磁盘目录需手动清理避免串数据。"""
    root = settings.workspace_root_path
    if not root.is_dir():
        return
    for project_dir in root.iterdir():
        if not project_dir.is_dir():
            continue
        for name in (CASE_DIR, FLOW_DIR, PLAN_DIR, REPORT_DIR):
            shutil.rmtree(project_dir / name, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_dashboard_dirs():
    _clean_dirs()
    yield
    _clean_dirs()


@pytest.fixture()
def project(client, auth_headers) -> dict:
    items = client.get("/api/v1/projects", headers=auth_headers).json()["data"]
    return next(item for item in items if item["is_default"])


def _endpoint(project_id: int) -> str:
    return f"/api/v1/projects/{project_id}/dashboard"


def _write_case_file(project: dict, module: str, filename: str, cases: list[tuple[str, str]]) -> None:
    blocks = ["# 用例文件\n"]
    for title, priority in cases:
        blocks.append(
            f"## {title}\n\n### 用例信息\n\n"
            "| 字段 | 内容 |\n| ---- | ---- |\n"
            f"| 用例名称 | {title} |\n| 优先级 | {priority} |\n"
        )
    path = Path(project["workspace_path"]) / CASE_DIR / module / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(blocks), encoding="utf-8")


def _write_flow(project: dict, name: str) -> None:
    path = Path(project["workspace_path"]) / FLOW_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("name: 示例编排\ncase_flows: []\n", encoding="utf-8")


def _write_plan(project: dict, name: str) -> None:
    path = Path(project["workspace_path"]) / PLAN_DIR / name / "meta.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"id: {name}\nname: 示例计划\nflows: []\n", encoding="utf-8")


def _write_run(project: dict, plan_id: str, run_id: str, statuses: list[str]) -> None:
    results_dir = Path(project["workspace_path"]) / REPORT_DIR / plan_id / run_id / RESULT_DIR
    results_dir.mkdir(parents=True, exist_ok=True)
    for index, status in enumerate(statuses):
        data = {
            "name": f"用例{index}",
            "status": status,
            "start": 1_700_000_000_000 + index * 1000,
            "stop": 1_700_000_000_500 + index * 1000,
        }
        (results_dir / f"{index}-result.json").write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf-8"
        )


def test_overview_aggregates_manual_and_automation(client, auth_headers, project):
    """手工用例按模块/优先级统计，自动化数据按编排、计划、报告汇总。"""
    _write_case_file(
        project,
        "首页",
        "搜索_测试用例.md",
        [("按书名搜索", "P0"), ("按作者搜索", "P1")],
    )
    _write_case_file(project, "个人中心", "登录_测试用例.md", [("正常登录", "P2")])
    # 没有用例信息表格的段落不计入
    extra = Path(project["workspace_path"]) / CASE_DIR / "个人中心" / "说明.md"
    extra.write_text("# 说明\n\n## 编写规范\n\n仅说明文字\n", encoding="utf-8")

    _write_flow(project, "flow-a.yaml")
    _write_flow(project, "flow-b.yml")
    _write_flow(project, "note.txt")

    _write_plan(project, "plan-a")
    _write_plan(project, "plan-b")

    _write_run(project, "plan-a", "20261014-213334", ["passed", "failed"])
    _write_run(project, "plan-b", "20261015-101010", ["passed", "passed"])

    response = client.get(_endpoint(project["id"]), headers=auth_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    manual = data["manual"]
    assert manual["total"] == 3
    assert manual["file_count"] == 2
    assert manual["modules"] == [
        {"name": "首页", "count": 2},
        {"name": "个人中心", "count": 1},
    ]
    priorities = {item["name"]: item["count"] for item in manual["priorities"]}
    assert priorities == {"P0": 1, "P1": 1, "P2": 1}

    automation = data["automation"]
    assert automation["flow_count"] == 2
    assert automation["plan_count"] == 2
    assert automation["run_count"] == 2
    assert automation["case_count"] == 4
    assert automation["pass_rate"] == pytest.approx(0.75)
    assert [item["executed_at"] for item in automation["trend"]] == [
        "2026-10-14 21:33:34",
        "2026-10-15 10:10:10",
    ]
    assert [item["pass_rate"] for item in automation["trend"]] == pytest.approx([0.5, 1.0])


def test_overview_without_directories_returns_zero(client, auth_headers, project):
    """目录不存在时返回零值，保证报表页面可正常打开。"""
    response = client.get(_endpoint(project["id"]), headers=auth_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["manual"] == {
        "total": 0,
        "file_count": 0,
        "modules": [],
        "priorities": [
            {"name": "P0", "count": 0},
            {"name": "P1", "count": 0},
            {"name": "P2", "count": 0},
        ],
    }
    assert data["automation"] == {
        "flow_count": 0,
        "plan_count": 0,
        "run_count": 0,
        "case_count": 0,
        "pass_rate": 0.0,
        "trend": [],
    }


def test_overview_requires_login(client):
    """未登录访问返回 401。"""
    response = client.get(_endpoint(1))
    assert response.status_code == 401


def test_overview_only_keeps_latest_ten_runs(client, auth_headers, project):
    """趋势最多返回最近 10 次执行，按时间升序。"""
    for day in range(1, 13):
        _write_run(project, "plan-a", f"202610{day:02d}-100000", ["passed"])

    response = client.get(_endpoint(project["id"]), headers=auth_headers)
    assert response.status_code == 200, response.text
    trend = response.json()["data"]["automation"]["trend"]
    assert len(trend) == 10
    assert trend[0]["executed_at"] == "2026-10-03 10:00:00"
    assert trend[-1]["executed_at"] == "2026-10-12 10:00:00"
