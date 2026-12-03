from __future__ import annotations

from typing import Any


def success(data: Any, request_id: str, message: str = "ok", meta: dict | None = None) -> dict:
    """统一响应信封：成功。"""
    body: dict = {"code": 0, "message": message, "data": data, "request_id": request_id}
    if meta:
        body["meta"] = meta
    return body


def failure(code: int, message: str, request_id: str, data: Any = None) -> dict:
    """统一响应信封：失败。"""
    return {"code": code, "message": message, "data": data, "request_id": request_id}
