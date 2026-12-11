"""项目模块出入参模型（Pydantic v2）。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

NAME_MAX = 50
PATH_MAX = 200
DESC_MAX = 500


def _check_name(value: str) -> str:
    """项目名称必填，去除首尾空白后校验长度。"""
    value = value.strip()
    if not 1 <= len(value) <= NAME_MAX:
        raise ValueError(f"项目名称长度需为 1-{NAME_MAX} 位")
    return value


def _check_workspace_path(value: str | None) -> str:
    """工作空间目录选填，允许为空字符串。"""
    value = (value or "").strip()
    if len(value) > PATH_MAX:
        raise ValueError(f"工作空间目录长度不能超过 {PATH_MAX} 位")
    return value


def _check_description(value: str | None) -> str:
    value = (value or "").strip()
    if len(value) > DESC_MAX:
        raise ValueError(f"项目描述长度不能超过 {DESC_MAX} 位")
    return value


class ProjectCreate(BaseModel):
    """新建项目入参：工作空间目录与描述均为选填。"""

    name: str = Field(..., description="项目名称")
    workspace_path: str = Field("", description="工作空间目录")
    description: str = Field("", description="项目描述")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("workspace_path")
    @classmethod
    def validate_workspace_path(cls, value: str | None) -> str:
        return _check_workspace_path(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)


class ProjectUpdate(BaseModel):
    """编辑项目入参；is_active 为空表示不调整启用状态。"""

    name: str = Field(..., description="项目名称")
    workspace_path: str = Field("", description="工作空间目录")
    description: str = Field("", description="项目描述")
    is_active: bool | None = Field(None, description="是否启用")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _check_name(value)

    @field_validator("workspace_path")
    @classmethod
    def validate_workspace_path(cls, value: str | None) -> str:
        return _check_workspace_path(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        return _check_description(value)


class ProjectOut(BaseModel):
    """项目出参。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    workspace_path: str
    is_active: bool
    is_default: bool
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def serialize_datetime(self, value: datetime) -> str:
        return value.strftime("%Y-%m-%d %H:%M")


class WorkspaceDirNode(BaseModel):
    """工作空间目录节点：只展开到二级。"""

    name: str
    path: str
    children: list["WorkspaceDirNode"] = []


class WorkspaceScanOut(BaseModel):
    """工作空间扫描结果。"""

    project_id: int
    workspace_path: str
    workspace_root: str
    directories: list[WorkspaceDirNode]


class FileTreeNode(BaseModel):
    """文件树节点：目录递归包含 children。"""

    name: str
    type: str
    extension: str
    path: str
    rel_path: str
    parent_path: str
    size: int
    modified_at: int = 0
    children: list["FileTreeNode"] = []


class FileTreeOut(BaseModel):
    """文件树出参。"""

    project_id: int
    workspace_path: str
    workspace_root: str
    preset_dirs: list[str] = []
    tree: FileTreeNode


class FileContentOut(BaseModel):
    """文件内容出参；二进制文件 content 为 None。"""

    name: str
    path: str
    rel_path: str
    extension: str
    size: int
    modified_at: int = 0
    encoding: str = ""
    is_binary: bool
    content: str | None


class FileMkdirIn(BaseModel):
    """新建文件夹入参：parent_path 为空表示工作空间根目录。"""

    parent_path: str = Field("", description="父目录相对路径")
    name: str = Field(..., description="文件夹名称")


class FileCreateIn(BaseModel):
    """新建文件入参：无扩展名时自动补 .md。"""

    parent_path: str = Field("", description="父目录相对路径")
    name: str = Field(..., description="文件名称")
    content: str = Field("", description="初始内容")


class FileSaveIn(BaseModel):
    """保存文本内容入参。"""

    path: str = Field(..., description="文件相对路径")
    content: str = Field("", description="完整文本内容")


class FileRenameIn(BaseModel):
    """重命名入参。"""

    path: str = Field(..., description="文件或文件夹相对路径")
    new_name: str = Field(..., description="新名称")


class FileMoveIn(BaseModel):
    """移动入参：移动后路径 = 目标目录/原名。"""

    path: str = Field(..., description="文件或文件夹相对路径")
    target_dir: str = Field("", description="目标目录相对路径")


class HttpTestIn(BaseModel):
    """接口在线测试入参。"""

    method: str = Field("GET", description="请求方法")
    url: str = Field(..., description="完整请求 URL")
    headers: dict[str, str] = Field(default_factory=dict, description="请求头")
    params: dict[str, str] = Field(default_factory=dict, description="URL 参数")
    body: str = Field("", description="请求体（JSON / 表单原文）")
    timeout: int = Field(15, description="超时时间（秒）")


class HttpTestOut(BaseModel):
    """接口在线测试出参。"""

    status: int
    ok: bool
    elapsed_ms: int
    headers: dict[str, str] = {}
    content_type: str = ""
    body: str = ""
    size: int = 0
    truncated: bool = False
    request_url: str = ""
