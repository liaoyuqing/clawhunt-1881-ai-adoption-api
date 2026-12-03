"""缓存行为：键规则、命中、TTL 与降级结果不入缓存。"""

from __future__ import annotations

from app.cache.keys import build_cache_key
from app.cache.memory_cache import MemoryCacheBackend
from tests.conftest import api, feature_of, payload_of


def test_cache_key_format():
    """缓存键规则：dash:ai-adoption:<口径库版本>:<站点>:<统计月份>。"""
    key = build_cache_key("cal-2026.11", "site-001", "2026-06")
    assert key == "dash:ai-adoption:cal-2026.11:site-001:2026-06"


def test_second_call_is_cache_hit(api):
    """同样的站点与月份第二次请求命中缓存。"""
    params = {"site_id": "site-001", "period": "2026-06"}
    first = payload_of(api.get("/api/dash/ai-adoption", params=params))
    second = payload_of(api.get("/api/dash/ai-adoption", params=params))
    assert first["cache"] == "miss"
    assert second["cache"] == "hit"
    # 命中缓存时数据必须完全一致
    assert first["features"] == second["features"]


def test_different_period_uses_different_key(api):
    """不同统计月份使用不同的缓存键，互不污染。"""
    first = payload_of(api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"}))
    second = payload_of(api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-05"}))
    assert first["cache"] == "miss"
    assert second["cache"] == "miss"
    assert feature_of(second, "supply_demand_extract")["metrics"]["AI_OUTPUT_COUNT"] == 3


def test_memory_cache_ttl_expires():
    """内存缓存按 TTL 过期。"""
    cache = MemoryCacheBackend()
    cache.set("k", {"v": 1}, ttl_seconds=0)
    # ttl 为 0 表示立即过期
    assert cache.get("k") is None


def test_memory_cache_hit_and_miss():
    """内存缓存命中与未命中计数正确。"""
    cache = MemoryCacheBackend()
    assert cache.get("absent") is None
    cache.set("present", {"v": 2}, ttl_seconds=60)
    assert cache.get("present") == {"v": 2}
    assert cache.hits == 1
    assert cache.misses == 1
