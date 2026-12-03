"""AC3：复核队列接口不可用时接口返回部分数据并标明缺失来源。

本文件通过 MOCK_SOURCES_UNAVAILABLE 运行期开关真实模拟上游不可用：
  S5-GW 复核队列不可用 -> 知识问答与智能客服的复核类指标缺失（值为 null），
                          供需抽取与匹配推荐（来自 S3-MATCH）仍正常返回；
  S3-KB 问答日志不可用 -> 知识问答的拒答率与有用率缺失，其余不受影响；
  全部来源不可用 -> 仍返回 HTTP 200，各功能 data_status 为 unavailable。
"""

from __future__ import annotations

import pytest

from tests.conftest import api, feature_of, payload_of


def test_ac3_s5_gw_unavailable_returns_partial_data(monkeypatch, client):
    """S5-GW 复核队列不可用：接口 200 返回部分数据，并标明缺失来源。"""
    monkeypatch.setenv("MOCK_SOURCES_UNAVAILABLE", "S5-GW")
    from app.deps import reset_dependencies

    reset_dependencies()
    client.headers.update({"X-Actor-Id": "actor-ops"})

    response = client.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    assert response.status_code == 200, response.text
    data = payload_of(response)

    # 缺失来源被明确标出
    assert data["data_status"] == "partial"
    assert len(data["missing_sources"]) == 1
    missing = data["missing_sources"][0]
    assert missing["source_code"] == "S5-GW"
    assert missing["reason"]
    assert set(missing["affected_features"]) == {"knowledge_qa", "support_chat"}

    # 依赖 S5-GW 的功能：复核类指标为 null，且状态标为 partial / unavailable
    knowledge = feature_of(data, "knowledge_qa")
    assert knowledge["data_status"] in ("partial", "unavailable")
    assert knowledge["missing_sources"] == ["S5-GW"]
    assert knowledge["metrics"]["AI_OUTPUT_COUNT"] is None
    assert knowledge["metrics"]["AI_ADOPTION_RATE"] is None
    assert knowledge["metrics"]["AI_EDIT_RATIO_MEDIAN"] is None
    # 知识问答的问答日志来自 S3-KB，仍然可用
    assert knowledge["metrics"]["AI_REFUSAL_RATE"] == 0.2
    assert knowledge["metrics"]["AI_USEFUL_RATE"] == 0.6

    support = feature_of(data, "support_chat")
    assert support["missing_sources"] == ["S5-GW"]
    assert support["metrics"]["AI_OUTPUT_COUNT"] is None
    assert support["metrics"]["AI_ESCALATION_RATE"] is None

    # 不依赖 S5-GW 的功能照常返回真实数值
    extract = feature_of(data, "supply_demand_extract")
    assert extract["data_status"] == "complete"
    assert extract["missing_sources"] == []
    assert extract["metrics"]["AI_OUTPUT_COUNT"] == 5
    assert extract["metrics"]["AI_ADOPTION_RATE"] == 0.2
    assert extract["metrics"]["AI_EDIT_RATIO_MEDIAN"] == 0.25


def test_ac3_s3_kb_unavailable_marks_only_qa_metrics(monkeypatch, client):
    """S3-KB 问答日志不可用：仅拒答率与有用率缺失，复核类指标正常。"""
    monkeypatch.setenv("MOCK_SOURCES_UNAVAILABLE", "S3-KB")
    from app.deps import reset_dependencies

    reset_dependencies()
    client.headers.update({"X-Actor-Id": "actor-ops"})

    response = client.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    assert response.status_code == 200
    data = payload_of(response)

    assert data["data_status"] == "partial"
    assert [item["source_code"] for item in data["missing_sources"]] == ["S3-KB"]

    knowledge = feature_of(data, "knowledge_qa")
    assert knowledge["missing_sources"] == ["S3-KB"]
    assert knowledge["metrics"]["AI_REFUSAL_RATE"] is None
    assert knowledge["metrics"]["AI_USEFUL_RATE"] is None
    # 复核数据来自 S5-GW，不受影响
    assert knowledge["metrics"]["AI_OUTPUT_COUNT"] == 5
    assert knowledge["metrics"]["AI_ADOPTION_RATE"] == 0.8

    support = feature_of(data, "support_chat")
    assert support["missing_sources"] == []
    assert support["metrics"]["AI_OUTPUT_COUNT"] == 4


def test_ac3_all_sources_unavailable_still_returns_200(monkeypatch, client):
    """全部上游不可用时接口不 5xx，仍返回结构完整的部分数据并标明全部缺失来源。"""
    monkeypatch.setenv("MOCK_SOURCES_UNAVAILABLE", "S5-GW,S3-KB,S3-MATCH")
    from app.deps import reset_dependencies

    reset_dependencies()
    client.headers.update({"X-Actor-Id": "actor-ops"})

    response = client.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    assert response.status_code == 200, response.text
    data = payload_of(response)

    assert data["data_status"] == "partial"
    assert sorted(item["source_code"] for item in data["missing_sources"]) == [
        "S3-KB",
        "S3-MATCH",
        "S5-GW",
    ]
    for feature in data["features"]:
        assert feature["data_status"] == "unavailable"
        assert feature["metrics"]["AI_OUTPUT_COUNT"] is None
        assert feature["metrics"]["AI_ADOPTION_RATE"] is None
    assert len(data["trend"]) == 6


def test_ac3_degraded_result_is_not_cached(monkeypatch, client):
    """降级结果不入缓存：上游恢复后必须能拿到完整数据，而不是被降级缓存挡住。"""
    monkeypatch.setenv("MOCK_SOURCES_UNAVAILABLE", "S5-GW")
    from app.deps import reset_dependencies

    reset_dependencies()
    client.headers.update({"X-Actor-Id": "actor-ops"})
    params = {"site_id": "site-001", "period": "2026-06"}

    first = payload_of(client.get("/api/dash/ai-adoption", params=params))
    assert first["data_status"] == "partial"

    monkeypatch.delenv("MOCK_SOURCES_UNAVAILABLE")
    reset_dependencies()
    client.headers.update({"X-Actor-Id": "actor-ops"})

    second = payload_of(client.get("/api/dash/ai-adoption", params=params))
    assert second["data_status"] == "complete"
    assert second["missing_sources"] == []
    assert feature_of(second, "knowledge_qa")["metrics"]["AI_OUTPUT_COUNT"] == 5
