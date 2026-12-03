from __future__ import annotations

import json
from typing import Any, Optional

from app.cache.base import CacheBackend


class RedisCacheBackend(CacheBackend):
    """Redis 实现。与内存实现使用同一套键规则与 TTL，切换不影响业务语义。"""

    def __init__(self, redis_client) -> None:
        self._client = redis_client

    def get(self, key: str) -> Optional[Any]:
        raw = self._client.get(key)
        if raw is None:
            return None
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        return json.loads(raw)

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._client.set(key, json.dumps(value, ensure_ascii=False), ex=ttl_seconds)

    def delete(self, key: str) -> None:
        self._client.delete(key)

    def clear(self) -> None:
        # 只清理本接口命中的键空间，避免影响其它业务。
        for key in self._client.scan_iter(match="dash:ai-adoption:*"):
            self._client.delete(key)
