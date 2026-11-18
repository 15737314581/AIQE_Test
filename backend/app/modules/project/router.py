"""项目中心接口：/api/v1/projects。"""

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.project import service
from app.modules.project.files import (
    build_file_tree,
    read_file_content,
    read_raw_file,
    resolve_safe_path,
)
from app.modules.project.httptest import run_http_test
from app.modules.project.operations import (
    build_zip,
    cleanup_temp_dir,
    create_directory,
    create_file,
    delete_entry,
    move_entry,
    rename_entry,
    resolve_download,
    save_file,
    save_uploads,
)
from app.modules.project.schemas import (
    FileContentOut,
    FileCreateIn,
    FileMkdirIn,
    FileMoveIn,
    FileRenameIn,
    FileSaveIn,
    FileTreeOut,
    HttpTestIn,
    HttpTestOut,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    WorkspaceScanOut,
)
from app.modules.project.workspace import init_workspace_tree, scan_workspace
from app.modules.user.models import User

router = APIRouter(prefix="/projects", tags=["项目管理"])


@router.get("", summary="项目列表（仅启用）")
def list_projects(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = service.list_projects(db)
    return ok([ProjectOut.model_validate(item) for item in items])


@router.post("", summary="新建项目")
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.create_project(db, payload)
    return ok(ProjectOut.model_validate(project), "项目已创建")


@router.get("/{project_id}/workspace", summary="扫描工作空间目录（一、二级）")
def scan_project_workspace(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    directories = scan_workspace(Path(project.workspace_path))
    return ok(
        WorkspaceScanOut(
            project_id=project.id,
            workspace_path=project.workspace_path,
            workspace_root=str(settings.workspace_root_path),
            directories=directories,
        )
    )


@router.post("/{project_id}/workspace/init", summary="初始化工作空间预置目录")
def init_project_workspace(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    init_workspace_tree(Path(project.workspace_path))
    return ok(
        {"project_id": project.id, "workspace_path": project.workspace_path},
        "预置目录已初始化",
    )


@router.get("/{project_id}/files", summary="文件树（递归）")
def get_project_files(
    project_id: int,
    path: str = "",
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    root = Path(project.workspace_path)
    start = resolve_safe_path(root, path)
    tree = build_file_tree(root, start)
    return ok(
        FileTreeOut(
            project_id=project.id,
            workspace_path=project.workspace_path,
            workspace_root=str(settings.workspace_root_path),
            preset_dirs=list(settings.workspace_default_dirs),
            tree=tree,
        )
    )


@router.get("/{project_id}/files/content", summary="文件内容预览")
def get_project_file_content(
    project_id: int,
    path: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    return ok(FileContentOut(**read_file_content(Path(project.workspace_path), path)))


@router.post("/{project_id}/files/mkdir", summary="新建文件夹")
def create_project_directory(
    project_id: int,
    payload: FileMkdirIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    node = create_directory(Path(project.workspace_path), payload.parent_path, payload.name)
    return ok(node, "文件夹已创建")


@router.post("/{project_id}/files/create", summary="新建文件")
def create_project_file(
    project_id: int,
    payload: FileCreateIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    node = create_file(
        Path(project.workspace_path), payload.parent_path, payload.name, payload.content
    )
    return ok(node, "文件已创建")


@router.put("/{project_id}/files/content", summary="保存文件内容")
def save_project_file(
    project_id: int,
    payload: FileSaveIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    node = save_file(Path(project.workspace_path), payload.path, payload.content)
    return ok(node, "文件已保存")


@router.post("/{project_id}/http-test", summary="接口文档在线测试（后端代发请求）")
def run_project_http_test(
    project_id: int,
    payload: HttpTestIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.get_project(db, project_id)
    return ok(HttpTestOut(**run_http_test(payload)))


@router.post("/{project_id}/files/rename", summary="重命名文件或文件夹")
def rename_project_entry(
    project_id: int,
    payload: FileRenameIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    node = rename_entry(Path(project.workspace_path), payload.path, payload.new_name)
    return ok(node, "重命名成功")


@router.post("/{project_id}/files/move", summary="移动文件或文件夹")
def move_project_entry(
    project_id: int,
    payload: FileMoveIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    node = move_entry(Path(project.workspace_path), payload.path, payload.target_dir)
    return ok(node, "移动成功")


@router.delete("/{project_id}/files", summary="删除文件或文件夹")
def delete_project_entry(
    project_id: int,
    path: str = "",
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    delete_entry(Path(project.workspace_path), path)
    return ok(None, "删除成功")


@router.post("/{project_id}/files/upload", summary="上传文件（支持多文件）")
async def upload_project_files(
    project_id: int,
    files: list[UploadFile] = File(..., description="上传文件列表"),
    parent_path: str = Form("", description="目标目录相对路径"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    uploads = [(item.filename or "", await item.read()) for item in files]
    nodes = save_uploads(Path(project.workspace_path), parent_path, uploads)
    return ok(nodes, f"已上传 {len(nodes)} 个文件")


@router.get("/{project_id}/files/download", summary="下载文件或文件夹（目录打包 zip）")
def download_project_entry(
    project_id: int,
    path: str = "",
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    target, filename, is_dir = resolve_download(Path(project.workspace_path), path)
    if is_dir:
        zip_path = build_zip(target)
        return FileResponse(
            zip_path,
            filename=f"{filename}.zip",
            media_type="application/zip",
            background=BackgroundTask(cleanup_temp_dir, zip_path.parent),
        )
    return FileResponse(target, filename=filename)


@router.get("/{project_id}/files/raw/{file_path:path}", summary="读取原始文件（图片 / HTML 预览）")
def raw_project_file(
    project_id: int,
    file_path: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.get_project(db, project_id)
    target, media_type = read_raw_file(Path(project.workspace_path), file_path)
    return FileResponse(target, media_type=media_type, content_disposition_type="inline")


@router.get("/{project_id}", summary="项目详情")
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return ok(ProjectOut.model_validate(service.get_project(db, project_id)))


@router.put("/{project_id}", summary="编辑项目")
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = service.update_project(db, project_id, payload)
    return ok(ProjectOut.model_validate(project), "项目信息已更新")


@router.delete("/{project_id}", summary="删除项目（软删除）")
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    service.delete_project(db, project_id)
    return ok(None, "项目已删除")
