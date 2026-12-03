from __future__ import annotations

import json
import os
from pathlib import Path

from app.domain import QaLog, ReviewRecord
from app.errors import UpstreamUnavailable
from app.upstream.base import SOURCE_S3_KB, SOURCE_S3_MATCH, SOURCE_S5_GW

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "mock"


def resolve_data_dir(explicit: str | None = None) -> Path:
    candidate = explicit or os.environ.get("MOCK_DATA_DIR") or str(DEFAULT_DATA_DIR)
    return Path(candidate)


def _load_payload(data_dir: Path, filename: str, source_code: str) -> dict:
    path = data_dir / filename
    if not path.exists():
        raise UpstreamUnavailable(source_code, "mock 数据文件缺失: " + filename)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UpstreamUnavailable(source_code, "mock 数据文件解析失败: " + filename) from exc


def _is_forced_unavailable(source_code: str) -> bool:
    """运行期开关：MOCK_SOURCES_UNAVAILABLE 以逗号分隔列出需要模拟不可用的来源。"""
    raw = os.environ.get("MOCK_SOURCES_UNAVAILABLE", "")
    return source_code in {item.strip() for item in raw.split(",") if item.strip()}


class MockReviewSourceClient:
    """从本地 JSON 夹具读取复核记录，模拟上游复核队列接口。"""

    def __init__(self, source_code: str, filename: str, data_dir: Path | None = None) -> None:
        self.source_code = source_code
        self.filename = filename
        self.data_dir = resolve_data_dir(str(data_dir) if data_dir else None)

    def fetch_reviews(self, site_id: str, periods: list[str]) -> tuple[ReviewRecord, ...]:
        if _is_forced_unavailable(self.source_code):
            raise UpstreamUnavailable(
                self.source_code, self.source_code + " 复核队列接口不可用（运行期模拟）"
            )
        payload = _load_payload(self.data_dir, self.filename, self.source_code)
        wanted = set(periods)
        records: list[ReviewRecord] = []
        for item in payload.get("items", []):
            if item.get("site_id") != site_id or item.get("period") not in wanted:
                continue
            records.append(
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
            )
        return tuple(records)


class MockQaLogClient:
    """从本地 JSON 夹具读取问答日志，模拟 S3-KB 问答日志接口。"""

    source_code = SOURCE_S3_KB

    def __init__(self, filename: str = "s3_kb_qa_logs.json", data_dir: Path | None = None) -> None:
        self.filename = filename
        self.data_dir = resolve_data_dir(str(data_dir) if data_dir else None)

    def fetch_qa_logs(self, site_id: str, periods: list[str]) -> tuple[QaLog, ...]:
        if _is_forced_unavailable(self.source_code):
            raise UpstreamUnavailable(
                self.source_code, self.source_code + " 问答日志接口不可用（运行期模拟）"
            )
        payload = _load_payload(self.data_dir, self.filename, self.source_code)
        wanted = set(periods)
        logs: list[QaLog] = []
        for item in payload.get("items", []):
            if item.get("site_id") != site_id or item.get("period") not in wanted:
                continue
            logs.append(
                QaLog(
                    log_id=item["log_id"],
                    site_id=item["site_id"],
                    feature_code=item["feature_code"],
                    period=item["period"],
                    refused=bool(item.get("refused", False)),
                    useful=bool(item.get("useful", False)),
                    created_at=item.get("created_at", ""),
                )
            )
        return tuple(logs)


def build_mock_clients(data_dir: Path | None = None) -> dict:
    """按来源编码返回默认的 mock 客户端集合。"""
    return {
        SOURCE_S5_GW: MockReviewSourceClient(SOURCE_S5_GW, "s5_gw_reviews.json", data_dir),
        SOURCE_S3_MATCH: MockReviewSourceClient(SOURCE_S3_MATCH, "s3_match_reviews.json", data_dir),
        SOURCE_S3_KB: MockQaLogClient("s3_kb_qa_logs.json", data_dir),
    }
