from __future__ import annotations

import os

from app.cache.base import CacheBackend
from app.cache.memory_cache import MemoryCacheBackend
from app.cache.redis_cache import RedisCacheBackend


def build_cache_backend(backend: str | None = None, redis_url: str | None = None) -> CacheBackend:
    """按配置构建缓存后端；Redis 不可用时回退到内存实现，保证读接口不因缓存故障失败。"""
    name = (backend or os.environ.get("CACHE_BACKEND", "memory")).strip().lower()
    url = redis_url if redis_url is not None else os.environ.get("REDIS_URL", "")
    if name == "redis" and url:
        try:
            import redis  # 延迟导入，未装 redis 包时也能以内存模式运行

            client = redis.Redis.from_url(url, decode_responses=False)
            client.ping()
            return RedisCacheBackend(client)
        except Exception:  # noqa: BLE001 - 缓存降级不影响主流程
            return MemoryCacheBackend()
    return MemoryCacheBackend()
