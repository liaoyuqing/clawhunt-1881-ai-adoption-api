from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewRecord:
    """一条 AI 输出的复核记录（来自 S5-GW 复核队列或 S3-MATCH 复核记录）。"""

    output_id: str
    site_id: str
    feature_code: str
    period: str
    review_state: str
    draft_text: str
    final_text: str | None
    rejection_reason: str | None
    escalated: bool
    reviewed_at: str

    @property
    def adopted(self) -> bool:
        return self.review_state == "adopted"


@dataclass(frozen=True)
class QaLog:
    """一条带出处的问答日志（来自 S3-KB）。"""

    log_id: str
    site_id: str
    feature_code: str
    period: str
    refused: bool
    useful: bool
    created_at: str
