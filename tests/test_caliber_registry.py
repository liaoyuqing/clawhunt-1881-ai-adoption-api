"""口径库计算函数注册：按编码取数、注册冲突保护、编码清单。"""

from __future__ import annotations

import pytest

from app.caliber.loader import load_caliber_config
from app.caliber.metrics import build_registry
from app.caliber.registry import CaliberMetric, CaliberRegistry, MetricContext
from app.domain import ReviewRecord


def test_registry_exposes_expected_codes():
    """口径库编码清单固定，接口与测试共用同一份契约。"""
    registry = build_registry()
    assert registry.codes() == [
        "AI_ADOPTED_COUNT",
        "AI_ADOPTION_RATE",
        "AI_EDIT_RATIO_MEDIAN",
        "AI_ESCALATION_RATE",
        "AI_OUTPUT_COUNT",
        "AI_REFUSAL_RATE",
        "AI_REJECTED_COUNT",
        "AI_REJECTION_REASON_DIST",
        "AI_USEFUL_RATE",
    ]


def test_duplicate_code_is_rejected():
    """同一编码重复注册会被拒绝，避免口径被静默覆盖。"""
    registry = CaliberRegistry()
    metric = CaliberMetric(
        code="X", name="x", unit="条", description="x", compute=lambda ctx: 1
    )
    registry.register(metric)
    with pytest.raises(ValueError):
        registry.register(metric)


def test_unknown_code_raises():
    """取未注册的编码会报错。"""
    registry = build_registry()
    with pytest.raises(KeyError):
        registry.get("AI_NOT_REGISTERED")


def _record(state: str, draft: str, final: str | None = None, reason: str | None = None):
    return ReviewRecord(
        output_id="o1",
        site_id="site-001",
        feature_code="knowledge_qa",
        period="2026-06",
        review_state=state,
        draft_text=draft,
        final_text=final,
        rejection_reason=reason,
        escalated=False,
        reviewed_at="2026-06-16T09:00:00Z",
    )


def test_metric_functions_compute_independently():
    """注册的计算函数可以被单独调用并给出正确结果。"""
    registry = build_registry()
    ctx = MetricContext(
        reviews=(
            _record("adopted", "a b c", "a b x"),
            _record("rejected", "d e", None, "字段缺失"),
        )
    )
    assert registry.compute("AI_OUTPUT_COUNT", ctx) == 2
    assert registry.compute("AI_ADOPTED_COUNT", ctx) == 1
    assert registry.compute("AI_ADOPTION_RATE", ctx) == 0.5
    assert registry.compute("AI_REJECTED_COUNT", ctx) == 1
    assert registry.compute("AI_EDIT_RATIO_MEDIAN", ctx) == 0.3333


def test_caliber_config_exposes_threshold_and_features():
    """口径库配置里带阈值、连续月数与功能来源。"""
    config = load_caliber_config()
    assert config.low_adoption_rate_threshold == 0.3
    assert config.low_adoption_consecutive_months == 2
    assert config.caliber_version == "cal-2026.11"
    names = {item.feature_code for item in config.features}
    assert names == {"knowledge_qa", "support_chat", "supply_demand_extract", "match_recommend"}


def test_caliber_endpoint_lists_registry(api):
    """口径库查询接口可列出已注册指标。"""
    response = api.get("/api/dash/ai-adoption/caliber")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["caliber_version"] == "cal-2026.11"
    codes = {item["code"] for item in data["metrics"]}
    assert "AI_ADOPTION_RATE" in codes
    assert data["thresholds"]["low_adoption_rate"] == 0.3
