from __future__ import annotations

from typing import Protocol

from app.domain import QaLog, ReviewRecord

SOURCE_S5_GW = "S5-GW"
SOURCE_S3_KB = "S3-KB"
SOURCE_S3_MATCH = "S3-MATCH"


class ReviewSourceClient(Protocol):
    """提供复核记录的来源（S5-GW 复核队列 / S3-MATCH 复核记录）。"""

    source_code: str

    def fetch_reviews(self, site_id: str, periods: list[str]) -> tuple[ReviewRecord, ...]:
        """取回指定站点与月份的复核记录；不可用时抛 UpstreamUnavailable。"""
        ...


class QaLogSourceClient(Protocol):
    """提供问答日志的来源（S3-KB）。"""

    source_code: str

    def fetch_qa_logs(self, site_id: str, periods: list[str]) -> tuple[QaLog, ...]:
        """取回指定站点与月份的问答日志；不可用时抛 UpstreamUnavailable。"""
        ...
