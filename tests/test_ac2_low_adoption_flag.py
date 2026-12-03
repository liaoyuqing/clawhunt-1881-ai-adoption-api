"""AC2：连续 2 个月低于阈值的功能带 low_adoption 标记。

阈值来自口径库配置（默认 30%），连续月数要求也来自口径库配置（默认 2 个月）。
判定规则：以统计月份为终点向前回溯，遇到第一个采纳率不低于阈值（或采纳率缺失）的月份即停止，
因此只有「连续」低于阈值才计数。

手工推算（阈值 0.3）：
  供需抽取 2026-05 采纳率 0 / 3 = 0.0，2026-06 采纳率 1 / 5 = 0.2，均低于 0.3 -> 连续 2 个月 -> low_adoption
  其余功能在 2026-01 至 2026-06 各月采纳率都不低于 0.3 -> 不标记
"""

from __future__ import annotations

import pytest

from tests.conftest import api, feature_of, payload_of


def test_ac2_supply_demand_extract_flagged_low_adoption(api):
    """供需抽取连续 2 个月低于阈值 -> 带 low_adoption 标记。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    data = payload_of(response)
    feature = feature_of(data, "supply_demand_extract")
    assert feature["flag"] == "low_adoption"
    assert "low_adoption" in feature["flags"]
    detail = feature["low_adoption_detail"]
    assert detail["threshold"] == 0.3
    assert detail["consecutive_months_required"] == 2
    assert detail["consecutive_months_below"] == 2
    assert detail["months_below"] == ["2026-05", "2026-06"]


@pytest.mark.parametrize(
    "feature_code",
    ["knowledge_qa", "support_chat", "match_recommend"],
)
def test_ac2_other_features_not_flagged(api, feature_code):
    """其余功能采纳率均不低于阈值，不应带 low_adoption 标记。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    data = payload_of(response)
    feature = feature_of(data, feature_code)
    assert feature["flag"] is None
    assert feature["flags"] == []
    assert feature["low_adoption_detail"]["consecutive_months_below"] == 0


def test_ac2_flag_not_set_when_only_one_month_below(api):
    """只有 1 个月低于阈值时不应标记（2026-05 之后没有连续第 2 个低月）。

    以 2026-05 为统计月份时，2026-04 采纳率 3 / 4 = 0.75 不低于阈值，
    连续低月数为 1，达不到要求的 2 个月。
    """
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-05"})
    data = payload_of(response)
    feature = feature_of(data, "supply_demand_extract")
    assert feature["metrics"]["AI_ADOPTION_RATE"] == 0.0
    assert feature["flag"] is None
    assert feature["low_adoption_detail"]["consecutive_months_below"] == 1


def test_ac2_threshold_reads_from_caliber_config(api):
    """阈值来自口径库配置而非硬编码，接口把阈值回传给调用方。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    data = payload_of(response)
    assert data["thresholds"]["low_adoption_rate"] == 0.3
    assert data["thresholds"]["low_adoption_consecutive_months"] == 2
    assert data["caliber_version"] == "cal-2026.11"


def test_ac2_threshold_override_from_env(monkeypatch, client):
    """运行期可覆盖阈值：调高到 0.9 后，所有功能都应被标记（证明判定读的是配置值）。"""
    monkeypatch.setenv("AI_ADOPTION_LOW_ADOPTION_RATE", "0.9")
    from app.deps import reset_dependencies

    reset_dependencies()
    client.headers.update({"X-Actor-Id": "actor-ops"})
    response = client.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    data = payload_of(response)
    assert data["thresholds"]["low_adoption_rate"] == 0.9
    for feature in data["features"]:
        assert feature["flag"] == "low_adoption", feature["feature_code"]
        assert feature["low_adoption_detail"]["consecutive_months_below"] == 6
