"""统一响应体：{"code": 0, "message": "ok", "data": ...}。"""

from collections.abc import Sequence
from typing import Any

from fastapi.encoders import jsonable_encoder


def ok(data: Any = None, message: str = "ok") -> dict:
    return {"code": 0, "message": message, "data": jsonable_encoder(data)}


def page_response(items: Sequence, total: int, current: int, size: int) -> dict:
    """分页响应：data = {items, total, page, size}。"""
    return ok({"items": list(items), "total": total, "page": current, "size": size})
