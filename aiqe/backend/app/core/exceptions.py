"""业务异常与全局异常处理：错误响应同样使用统一结构。"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# 字段中文名，用于把校验错误翻译成可读提示
FIELD_LABELS = {
    "username": "账号",
    "password": "密码",
    "nickname": "姓名",
    "phone": "手机号",
    "role": "角色",
    "status": "状态",
    "keyword": "关键词",
    "page": "页码",
    "size": "每页条数",
    "user_id": "用户 ID",
    "name": "项目名称",
    "description": "项目描述",
    "workspace_path": "工作空间目录",
    "is_active": "启用状态",
    "project_id": "项目 ID",
    "path": "路径",
    "message": "对话内容",
    "session_id": "会话标识",
    "name": "名称",
    "provider": "接口类型",
    "model_code": "模型代码",
    "base_url": "URL",
    "api_key": "Key",
    "model_id": "模型",
}


class AppError(Exception):
    """业务异常：由全局处理器转成 {code, message, data}。"""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def _error_body(status_code: int, message: str) -> dict:
    return {"code": status_code, "message": message, "data": None}


def _format_validation_error(error: dict) -> str:
    """取首个校验错误并翻译为中文提示。"""
    loc = [str(item) for item in error.get("loc", []) if item not in ("body", "query", "path")]
    raw_field = loc[-1] if loc else ""
    field = FIELD_LABELS.get(raw_field, raw_field)
    message = str(error.get("msg") or "参数不合法")

    # 自定义 validator 抛出的中文提示带 "Value error, " 前缀
    prefix = "Value error, "
    if message.startswith(prefix):
        return message[len(prefix):]

    error_type = error.get("type", "")
    if error_type == "missing":
        return f"缺少必填参数：{field}"
    if error_type in ("greater_than_equal", "less_than_equal", "greater_than", "less_than"):
        return f"参数「{field}」超出允许范围"
    if error_type in ("int_parsing", "int_type", "string_type"):
        return f"参数「{field}」类型不正确"
    if error_type == "string_too_short":
        return f"参数「{field}」长度不足"
    if error_type == "string_too_long":
        return f"参数「{field}」长度超限"
    return f"参数「{field}」不合法" if field else message


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_error_body(exc.status_code, exc.message))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        message = _format_validation_error(errors[0]) if errors else "参数不合法"
        return JSONResponse(status_code=422, content=_error_body(422, message))
