from __future__ import annotations

import time
from typing import Any, Optional

from app.cache.base import CacheBackend


class MemoryCacheBackend(CacheBackend):
    """进程内缓存实现，带 TTL 过期。单测与本地默认使用该实现。"""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, Any]] = {}
        self.hits = 0
        self.misses = 0

    def _expired(self, key: str, now: float) -> bool:
        item = self._store.get(key)
        if item is None:
            return True
        expire_at = item[0]
        if expire_at <= now:
            self._store.pop(key, None)
            return True
        return False

    def get(self, key: str) -> Optional[Any]:
        now = time.monotonic()
        if self._expired(key, now):
            self.misses += 1
            return None
        self.hits += 1
        return self._store[key][1]

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._store[key] = (time.monotonic() + ttl_seconds, value)

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()
        self.hits = 0
        self.misses = 0
