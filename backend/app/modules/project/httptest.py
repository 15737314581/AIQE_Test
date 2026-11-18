"""接口文档「在线测试」：由后端代发 HTTP 请求，规避浏览器跨域限制。"""

import time
from urllib.parse import urlparse

import httpx

from app.core.exceptions import AppError

# 响应体最多回传 512KB，避免大文件把前端卡住
MAX_RESPONSE_SIZE = 512 * 1024
ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}


def run_http_test(payload) -> dict:
    """按页面配置发送一次请求，返回状态码、耗时与响应体。"""
    method = (payload.method or "GET").upper()
    url = (payload.url or "").strip()

    if method not in ALLOWED_METHODS:
        raise AppError(400, f"不支持的请求方法：{method}")
    if not url:
        raise AppError(400, "请填写请求 URL")

    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES or not parsed.netloc:
        raise AppError(400, "URL 需以 http:// 或 https:// 开头")

    timeout = min(max(int(payload.timeout or 15), 1), 60)
    headers = {str(key): str(value) for key, value in (payload.headers or {}).items()}
    params = {str(key): str(value) for key, value in (payload.params or {}).items()}
    body = payload.body or None

    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.request(
                method,
                url,
                headers=headers,
                params=params,
                content=body.encode("utf-8") if body else None,
            )
    except httpx.TimeoutException as exc:
        raise AppError(504, f"请求超时（{timeout}s）") from exc
    except httpx.HTTPError as exc:
        raise AppError(502, f"请求发送失败：{exc}") from exc

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    raw = response.content or b""
    truncated = len(raw) > MAX_RESPONSE_SIZE
    text = raw[:MAX_RESPONSE_SIZE].decode(response.encoding or "utf-8", errors="replace")

    return {
        "status": response.status_code,
        "ok": response.is_success,
        "elapsed_ms": elapsed_ms,
        "headers": dict(response.headers),
        "content_type": response.headers.get("content-type", ""),
        "body": text,
        "size": len(raw),
        "truncated": truncated,
        "request_url": str(response.request.url),
    }
