"""知识库接口：/api/v1/knowledge。"""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import ok
from app.modules.knowledge import service
from app.modules.knowledge.schemas import KnowledgeMkdirIn
from app.modules.project import service as project_service
from app.modules.user.models import User

router = APIRouter(prefix="/knowledge", tags=["知识库"])


@router.get("", summary="知识库目录列表")
def list_knowledge(
    project_id: int,
    path: str = "",
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = project_service.get_project(db, project_id)
    return ok(service.list_directory(project.workspace_path, path))


@router.get("/tree", summary="知识库文件夹树")
def get_knowledge_tree(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = project_service.get_project(db, project_id)
    return ok(service.get_folder_tree(project.workspace_path))


@router.get("/search", summary="按文件名搜索知识库（含子文件夹）")
def search_knowledge(
    project_id: int,
    keyword: str = "",
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = project_service.get_project(db, project_id)
    return ok(service.search_files(project.workspace_path, keyword))


@router.get("/content", summary="读取文件内容")
def get_knowledge_content(
    project_id: int,
    path: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = project_service.get_project(db, project_id)
    return ok(service.read_content(project.workspace_path, path))


@router.get("/download", summary="下载文件")
def download_knowledge_file(
    project_id: int,
    path: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = project_service.get_project(db, project_id)
    target = service.resolve_download(project.workspace_path, path)
    return FileResponse(target, filename=target.name)


@router.delete("", summary="删除文件或文件夹")
def delete_knowledge_entry(
    project_id: int,
    path: str = "",
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = project_service.get_project(db, project_id)
    service.delete_knowledge_entry(project.workspace_path, path)
    return ok(None, "删除成功")


@router.post("/folders", summary="新建文件夹")
def create_knowledge_folder(
    payload: KnowledgeMkdirIn,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = project_service.get_project(db, payload.project_id)
    node = service.create_folder(project.workspace_path, payload.parent_path, payload.name)
    return ok(node, "文件夹已创建")


@router.post("/upload", summary="上传文档（支持多文件）")
async def upload_knowledge_files(
    project_id: int = Form(..., description="项目 ID"),
    parent_path: str = Form("", description="目标文件夹相对路径"),
    files: list[UploadFile] = File(..., description="上传文件列表"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = project_service.get_project(db, project_id)
    uploads = [(item.filename or "", await item.read()) for item in files]
    nodes = service.upload_files(project.workspace_path, parent_path, uploads)
    return ok(nodes, f"已上传 {len(nodes)} 个文件")
