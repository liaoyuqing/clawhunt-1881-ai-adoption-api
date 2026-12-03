from __future__ import annotations

from typing import Any, Optional, Protocol


class CacheBackend(Protocol):
    """缓存后端接口。"""

    def get(self, key: str) -> Optional[Any]:
        ...

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        ...

    def delete(self, key: str) -> None:
        ...

    def clear(self) -> None:
        ...
