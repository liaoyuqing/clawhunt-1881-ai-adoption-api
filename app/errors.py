from __future__ import annotations


class ApiError(Exception):
    """业务错误：携带统一信封使用的错误码与 HTTP 状态。"""

    def __init__(self, code: int, message: str, http_status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class UpstreamUnavailable(Exception):
    """上游依赖不可用。聚合层捕获后降级为部分数据，不让整单失败。"""

    def __init__(self, source_code: str, reason: str) -> None:
        super().__init__(reason)
        self.source_code = source_code
        self.reason = reason
