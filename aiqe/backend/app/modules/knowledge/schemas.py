"""知识库出入参模型（Pydantic v2）。"""

from pydantic import BaseModel, Field


class KnowledgeMkdirIn(BaseModel):
    """新建文件夹入参：parent_path 为空表示知识库根目录。"""

    project_id: int = Field(..., description="项目 ID")
    parent_path: str = Field("", description="父文件夹相对路径")
    name: str = Field(..., description="文件夹名称")
