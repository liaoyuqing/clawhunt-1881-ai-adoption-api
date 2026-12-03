from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.cache.base import CacheBackend
from app.cache.keys import build_cache_key
from app.caliber.loader import CaliberConfig, FeatureCaliber, load_caliber_config
from app.caliber.metrics import build_registry
from app.caliber.registry import CaliberRegistry, MetricContext
from app.domain import QaLog, ReviewRecord
from app.errors import UpstreamUnavailable
from app.periods import month_range
from app.upstream.base import SOURCE_S3_KB

TREND_METRIC_CODES = (
    "AI_OUTPUT_COUNT",
    "AI_ADOPTED_COUNT",
    "AI_ADOPTION_RATE",
    "AI_EDIT_RATIO_MEDIAN",
)


@dataclass
class SourceHealth:
    """单个上游来源的取数结果与健康状态。"""

    source_code: str
    available: bool
    reason: str = ""


class AiAdoptionService:
    """AI 采纳率面板聚合服务。

    取数顺序：按来源分组批量取回复核记录与问答日志 -> 按功能与月份分桶 ->
    交由口径库注册的计算函数出数 -> 判定连续低采纳标记 -> 组装趋势。
    任一上游不可用时降级为部分数据，并登记缺失来源。
    """

    def __init__(
        self,
        caliber: CaliberConfig,
        registry: CaliberRegistry,
        clients: dict[str, Any],
        cache: CacheBackend,
        cache_ttl_seconds: int,
        trend_months: int = 6,
        low_adoption_rate_override: float | None = None,
    ) -> None:
        self.caliber = caliber
        self.registry = registry
        self.clients = clients
        self.cache = cache
        self.cache_ttl_seconds = cache_ttl_seconds
        self.trend_months = trend_months
        self.low_adoption_rate_override = low_adoption_rate_override

    # ---------------- 取数 ----------------

    def _review_sources(self) -> list[str]:
        return [code for code, client in self.clients.items() if hasattr(client, "fetch_reviews")]

    def _qa_sources(self) -> list[str]:
        return [code for code, client in self.clients.items() if hasattr(client, "fetch_qa_logs")]

    def _collect(
        self, site_id: str, periods: list[str]
    ) -> tuple[dict, dict, list[SourceHealth]]:
        reviews: dict[tuple[str, str], list[ReviewRecord]] = {}
        qa_logs: dict[tuple[str, str], list[QaLog]] = {}
        health: list[SourceHealth] = []

        for source_code in self._review_sources():
            client = self.clients[source_code]
            try:
                records = client.fetch_reviews(site_id, periods)
            except UpstreamUnavailable as exc:
                health.append(SourceHealth(source_code, False, exc.reason))
                continue
            health.append(SourceHealth(source_code, True))
            for record in records:
                reviews.setdefault((record.feature_code, record.period), []).append(record)

        for source_code in self._qa_sources():
            client = self.clients[source_code]
            try:
                logs = client.fetch_qa_logs(site_id, periods)
            except UpstreamUnavailable as exc:
                health.append(SourceHealth(source_code, False, exc.reason))
                continue
            health.append(SourceHealth(source_code, True))
            for log in logs:
                qa_logs.setdefault((log.feature_code, log.period), []).append(log)

        return reviews, qa_logs, health

    # ---------------- 指标计算 ----------------

    def _feature_metrics(
        self,
        feature: FeatureCaliber,
        reviews: list[ReviewRecord],
        qa_logs: list[QaLog],
        unavailable_sources: set[str],
    ) -> dict[str, Any]:
        ctx = MetricContext(reviews=tuple(reviews), qa_logs=tuple(qa_logs))
        metrics: dict[str, Any] = {}
        for code in feature.metric_codes():
            metric = self.registry.get(code)
            if metric.needs_reviews and feature.review_source in unavailable_sources:
                metrics[code] = None
                continue
            if metric.needs_qa_logs:
                qa_source = feature.qa_log_source or SOURCE_S3_KB
                if qa_source in unavailable_sources:
                    metrics[code] = None
                    continue
            metrics[code] = self.registry.compute(code, ctx)
        return metrics

    def _feature_missing_sources(
        self, feature: FeatureCaliber, unavailable_sources: set[str]
    ) -> list[str]:
        missing: list[str] = []
        if feature.review_source in unavailable_sources:
            missing.append(feature.review_source)
        if feature.qa_log_source and feature.qa_log_source in unavailable_sources:
            missing.append(feature.qa_log_source)
        return missing

    def _data_status(self, feature: FeatureCaliber, unavailable_sources: set[str]) -> str:
        """按该功能自身的来源总数判定数据完整度。

        只有一个来源的功能（供需抽取、匹配推荐）来源挂掉即为 unavailable，
        有两个来源的功能（知识问答）只挂一个时为 partial。
        """
        missing = self._feature_missing_sources(feature, unavailable_sources)
        total_sources = 1 + (1 if feature.qa_log_source else 0)
        if not missing:
            return "complete"
        if len(missing) >= total_sources:
            return "unavailable"
        return "partial"

    def threshold(self) -> float:
        """低采纳阈值。优先取运行期覆盖值，否则取口径库配置。"""
        if self.low_adoption_rate_override is not None:
            return self.low_adoption_rate_override
        return self.caliber.low_adoption_rate_threshold

    def _low_adoption_detail(self, rate_series: list[tuple[str, float | None]]) -> dict[str, Any]:
        """判定以最后一期为终点、连续低于阈值是否达到要求月数。

        rate_series 为升序的 (月份, 采纳率)。从末尾向前回溯，遇到第一个
        不低于阈值的月份或缺失月份即停止，因此统计的是「连续」月数。
        """
        threshold = self.threshold()
        required = self.caliber.low_adoption_consecutive_months
        months_below: list[str] = []
        for period, rate in reversed(rate_series):
            if rate is None or rate >= threshold:
                break
            months_below.append(period)
        months_below.reverse()
        return {
            "threshold": threshold,
            "consecutive_months_required": required,
            "consecutive_months_below": len(months_below),
            "months_below": months_below,
            "flag": "low_adoption" if len(months_below) >= required else None,
        }

    # ---------------- 对外入口 ----------------

    def aggregate(self, site_id: str, period: str) -> dict[str, Any]:
        """返回该站点该月份的完整聚合结果。"""
        cache_key = build_cache_key(self.caliber.caliber_version, site_id, period)
        cached = self.cache.get(cache_key)
        if cached is not None:
            payload = dict(cached)
            payload["cache"] = "hit"
            return payload

        periods = month_range(period, self.trend_months)
        reviews, qa_logs, health = self._collect(site_id, periods)
        unavailable_sources = {item.source_code for item in health if not item.available}

        metrics_by_period: dict[tuple[str, str], dict[str, Any]] = {}
        rate_series_by_feature: dict[str, list[tuple[str, float | None]]] = {}
        for feature in self.caliber.features:
            series: list[tuple[str, float | None]] = []
            for month in periods:
                metrics = self._feature_metrics(
                    feature,
                    reviews.get((feature.feature_code, month), []),
                    qa_logs.get((feature.feature_code, month), []),
                    unavailable_sources,
                )
                metrics_by_period[(feature.feature_code, month)] = metrics
                series.append((month, metrics.get("AI_ADOPTION_RATE")))
            rate_series_by_feature[feature.feature_code] = series

        feature_payloads: list[dict[str, Any]] = []
        for feature in self.caliber.features:
            current_metrics = metrics_by_period[(feature.feature_code, period)]
            detail = self._low_adoption_detail(rate_series_by_feature[feature.feature_code])
            flags = [detail["flag"]] if detail["flag"] else []
            feature_payloads.append(
                {
                    "feature_code": feature.feature_code,
                    "feature_name": feature.feature_name,
                    "review_source": feature.review_source,
                    "qa_log_source": feature.qa_log_source,
                    "metrics": current_metrics,
                    "flag": detail["flag"],
                    "flags": flags,
                    "low_adoption_detail": detail,
                    "data_status": self._data_status(feature, unavailable_sources),
                    "missing_sources": self._feature_missing_sources(feature, unavailable_sources),
                }
            )

        trend_payloads: list[dict[str, Any]] = []
        for index, month in enumerate(periods):
            month_features = []
            for feature in self.caliber.features:
                metrics = metrics_by_period[(feature.feature_code, month)]
                detail = self._low_adoption_detail(
                    rate_series_by_feature[feature.feature_code][: index + 1]
                )
                month_features.append(
                    {
                        "feature_code": feature.feature_code,
                        "feature_name": feature.feature_name,
                        "metrics": {code: metrics.get(code) for code in TREND_METRIC_CODES},
                        "flag": detail["flag"],
                        "data_status": self._data_status(feature, unavailable_sources),
                    }
                )
            trend_payloads.append({"period": month, "features": month_features})

        missing_source_payload = [
            {
                "source_code": item.source_code,
                "reason": item.reason,
                "affected_features": [
                    feature.feature_code
                    for feature in self.caliber.features
                    if item.source_code
                    in [feature.review_source]
                    + ([feature.qa_log_source] if feature.qa_log_source else [])
                ],
            }
            for item in health
            if not item.available
        ]

        overall_status = "partial" if missing_source_payload else "complete"
        payload: dict[str, Any] = {
            "site_id": site_id,
            "period": period,
            "caliber_version": self.caliber.caliber_version,
            "caliber_codes": self.registry.codes(),
            "thresholds": {
                "low_adoption_rate": self.threshold(),
                "low_adoption_consecutive_months": self.caliber.low_adoption_consecutive_months,
            },
            "data_status": overall_status,
            "missing_sources": missing_source_payload,
            "features": feature_payloads,
            "trend": trend_payloads,
            "trend_months": self.trend_months,
        }

        # 只缓存完整结果，避免上游恢复后仍返回降级数据。
        if overall_status == "complete":
            self.cache.set(cache_key, payload, self.cache_ttl_seconds)
        payload = dict(payload)
        payload["cache"] = "miss"
        return payload

    def describe_caliber(self) -> list[dict[str, Any]]:
        return self.registry.describe()


def build_default_service(
    clients: dict[str, Any],
    cache: CacheBackend,
    caliber: CaliberConfig | None = None,
    cache_ttl_seconds: int = 60,
    trend_months: int = 6,
    low_adoption_rate_override: float | None = None,
) -> AiAdoptionService:
    return AiAdoptionService(
        caliber=caliber or load_caliber_config(),
        registry=build_registry(),
        clients=clients,
        cache=cache,
        cache_ttl_seconds=cache_ttl_seconds,
        trend_months=trend_months,
        low_adoption_rate_override=low_adoption_rate_override,
    )
