from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "config.json"

BASE_METRIC_CODES = (
    "AI_OUTPUT_COUNT",
    "AI_ADOPTED_COUNT",
    "AI_ADOPTION_RATE",
    "AI_EDIT_RATIO_MEDIAN",
    "AI_REJECTED_COUNT",
    "AI_REJECTION_REASON_DIST",
)


@dataclass(frozen=True)
class FeatureCaliber:
    """一个 AI 功能的口径配置：来源与扩展指标编码。"""

    feature_code: str
    feature_name: str
    review_source: str
    qa_log_source: str | None
    extra_metric_codes: tuple[str, ...]

    def metric_codes(self) -> tuple[str, ...]:
        return BASE_METRIC_CODES + self.extra_metric_codes


@dataclass(frozen=True)
class CaliberConfig:
    """口径库配置。阈值与阈值版本随配置走，业务代码不硬编码。"""

    caliber_version: str
    low_adoption_rate_threshold: float
    low_adoption_consecutive_months: int
    sites: tuple[str, ...]
    default_period: str
    features: tuple[FeatureCaliber, ...]

    def feature(self, feature_code: str) -> FeatureCaliber | None:
        for item in self.features:
            if item.feature_code == feature_code:
                return item
        return None


def load_caliber_config(path: Path | str | None = None) -> CaliberConfig:
    target = Path(path) if path else CONFIG_PATH
    payload = json.loads(target.read_text(encoding="utf-8"))
    features = tuple(
        FeatureCaliber(
            feature_code=item["feature_code"],
            feature_name=item["feature_name"],
            review_source=item["review_source"],
            qa_log_source=item.get("qa_log_source"),
            extra_metric_codes=tuple(item.get("extra_metric_codes", [])),
        )
        for item in payload["features"]
    )
    return CaliberConfig(
        caliber_version=payload["caliber_version"],
        low_adoption_rate_threshold=float(payload["low_adoption_rate_threshold"]),
        low_adoption_consecutive_months=int(payload["low_adoption_consecutive_months"]),
        sites=tuple(payload.get("sites", [])),
        default_period=payload.get("default_period", ""),
        features=features,
    )
