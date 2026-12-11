"""自动化测试用例读取的业务模型。"""

from pydantic import BaseModel, Field


class CaseTypeItem(BaseModel):
    """用例类型（AI-自动化测试用例 下的一级目录）。"""

    name: str
    count: int = 0


class CaseItem(BaseModel):
    """用例索引项，标题与参数从用例 YAML 中解析。"""

    id: str
    title: str
    priority: str = ""
    module: str = ""
    case_type: str
    case_path: str
    inputs: list[str] = Field(default_factory=list)
    updated_at: str = ""


class CaseYaml(BaseModel):
    """用例 YAML 原文，供节点编辑的 Yaml 面板回显。"""

    case_id: str
    case_type: str
    case_path: str
    content: str


class CaseRequestParam(BaseModel):
    """接口请求参数行（请求头 / URL 参数 / 请求体参数）。"""

    name: str = ""
    value: str = ""
    desc: str = ""


class CaseRequest(BaseModel):
    """接口用例的请求信息，与自动化用例 YAML 的 case_content.request 对齐。"""

    url: str = ""
    method: str = ""
    headers: list[CaseRequestParam] = Field(default_factory=list)
    urlParams: list[CaseRequestParam] = Field(default_factory=list)
    bodyParams: list[CaseRequestParam] = Field(default_factory=list)


class CaseSyncPayload(BaseModel):
    """手工用例同步请求：由前端 convert 视图解析后提交。"""

    source_path: str
    case_type: str
    case_title: str
    case_id: str = ""
    case_priority: str = ""
    case_precondition: str = ""
    platform: str = ""
    steps: list[str] = Field(default_factory=list)
    expected: list[str] = Field(default_factory=list)
    request: CaseRequest | None = None


class CaseSyncResult(BaseModel):
    """同步结果：target_dir 用于前端成功提示。"""

    case_id: str
    case_type: str
    case_path: str
    target_dir: str
    updated: bool = False
