"""AI 自动化测试报告接口。

路径前缀：``/api/v1/projects/{project_id}/automation-reports``
数据来自工作空间 ``AI-自动化测试报告/<计划ID>/<时间戳>/allure-results``。
"""

from urllib.parse import quote

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.project.service import get_project
from app.modules.report import service
from app.modules.user.models import User

router = APIRouter(tags=["AI 自动化测试报告"])

BASE = "/projects/{project_id}/automation-reports"


@router.get(BASE, summary="报告计划汇总")
def list_reports(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """列出报告目录下所有测试计划 ID 及执行次数、通过率、失败率。"""
    return ok(service.list_plans(get_project(db, project_id)))


@router.get(f"{BASE}/{{plan_id}}", summary="计划报告明细")
def get_plan_report(
    project_id: int,
    plan_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """单个计划的汇总指标与每次执行（时间戳）统计。"""
    return ok(service.plan_report(get_project(db, project_id), plan_id))


@router.get(f"{BASE}/{{plan_id}}/{{report_id}}/detail", summary="报告详情")
def get_report_detail(
    project_id: int,
    plan_id: str,
    report_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """单次执行的完整详情（用例、步骤、附件内容、环境），供系统内弹窗渲染。"""
    return ok(service.report_detail(get_project(db, project_id), plan_id, report_id))


@router.get(f"{BASE}/{{plan_id}}/{{report_id}}/download", summary="下载报告 zip")
def download_report(
    project_id: int,
    plan_id: str,
    report_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """把单次执行目录打包为 zip 返回。"""
    content, filename = service.zip_run(get_project(db, project_id), plan_id, report_id)
    disposition = (
        f"attachment; filename=\"{filename}\"; "
        f"filename*=UTF-8''{quote(filename)}"
    )
    return Response(
        content=content,
        media_type="application/zip",
        headers={"Content-Disposition": disposition},
    )


@router.delete(f"{BASE}/{{plan_id}}/{{report_id}}", summary="删除报告")
def delete_report(
    project_id: int,
    plan_id: str,
    report_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """删除单次执行对应的时间戳目录。"""
    service.delete_run(get_project(db, project_id), plan_id, report_id)
    return ok(None, "报告已删除")
