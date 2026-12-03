from __future__ import annotations

import os

import httpx

from app.domain import QaLog, ReviewRecord
from app.errors import UpstreamUnavailable
from app.upstream.base import SOURCE_S3_KB, SOURCE_S3_MATCH, SOURCE_S5_GW


def _base_url(source_code: str) -> str:
    """读取上游服务基址；只从环境变量取，缺失时视为该来源未接入。"""
    env_key = source_code.replace("-", "_") + "_BASE_URL"
    return os.environ.get(env_key, "").strip()


class HttpReviewSourceClient:
    """按已约定的对接点调用真实上游复核接口。

    对接点：GET <BASE_URL>/internal/ai-review/records?site_id=&periods=a,b,c
    期望响应：{"items": [{"output_id","site_id","feature_code","period","review_state",
    "draft_text","final_text","rejection_reason","escalated","reviewed_at"}]}
    """

    def __init__(self, source_code: str, timeout_seconds: float = 5.0) -> None:
        self.source_code = source_code
        self.timeout_seconds = timeout_seconds

    def fetch_reviews(self, site_id: str, periods: list[str]) -> tuple[ReviewRecord, ...]:
        base = _base_url(self.source_code)
        if not base:
            raise UpstreamUnavailable(self.source_code, "未配置 " + self.source_code + " 上游地址")
        params = {"site_id": site_id, "periods": ",".join(periods)}
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.get(base + "/internal/ai-review/records", params=params)
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # noqa: BLE001 - 统一转为上游不可用
            raise UpstreamUnavailable(
                self.source_code, self.source_code + " 调用失败: " + str(exc)
            ) from exc
        return tuple(
            ReviewRecord(
                output_id=item["output_id"],
                site_id=item["site_id"],
                feature_code=item["feature_code"],
                period=item["period"],
                review_state=item["review_state"],
                draft_text=item["draft_text"],
                final_text=item.get("final_text"),
                rejection_reason=item.get("rejection_reason"),
                escalated=bool(item.get("escalated", False)),
                reviewed_at=item.get("reviewed_at", ""),
            )
            for item in payload.get("items", [])
        )


class HttpQaLogClient:
    """按已约定的对接点调用 S3-KB 问答日志接口。

    对接点：GET <BASE_URL>/internal/kb/qa-logs?site_id=&periods=a,b,c
    期望响应：{"items": [{"log_id","site_id","feature_code","period","refused","useful","created_at"}]}
    """

    source_code = SOURCE_S3_KB

    def __init__(self, timeout_seconds: float = 5.0) -> None:
        self.timeout_seconds = timeout_seconds

    def fetch_qa_logs(self, site_id: str, periods: list[str]) -> tuple[QaLog, ...]:
        base = _base_url(self.source_code)
        if not base:
            raise UpstreamUnavailable(self.source_code, "未配置 " + self.source_code + " 上游地址")
        params = {"site_id": site_id, "periods": ",".join(periods)}
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.get(base + "/internal/kb/qa-logs", params=params)
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # noqa: BLE001 - 统一转为上游不可用
            raise UpstreamUnavailable(
                self.source_code, self.source_code + " 调用失败: " + str(exc)
            ) from exc
        return tuple(
            QaLog(
                log_id=item["log_id"],
                site_id=item["site_id"],
                feature_code=item["feature_code"],
                period=item["period"],
                refused=bool(item.get("refused", False)),
                useful=bool(item.get("useful", False)),
                created_at=item.get("created_at", ""),
            )
            for item in payload.get("items", [])
        )


def build_http_clients() -> dict:
    return {
        SOURCE_S5_GW: HttpReviewSourceClient(SOURCE_S5_GW),
        SOURCE_S3_MATCH: HttpReviewSourceClient(SOURCE_S3_MATCH),
        SOURCE_S3_KB: HttpQaLogClient(),
    }
