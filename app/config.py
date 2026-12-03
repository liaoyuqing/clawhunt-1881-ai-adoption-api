from __future__ import annotations

import os
from dataclasses import dataclass

# 请求主体头名称。在模块导入时读取，FastAPI 依赖注入需要静态别名。
ACTOR_HEADER_NAME = os.environ.get("ACTOR_HEADER", "X-Actor-Id")


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return float(raw)


@dataclass(frozen=True)
class Settings:
    """运行期配置。密钥与连接串只从环境变量读取，不写死在代码里。"""

    app_name: str = "membership-space-dashboard"
    cache_backend: str = "memory"
    cache_ttl_seconds: int = 60
    redis_url: str = ""
    auth_mode: str = "mock"
    actor_header: str = "X-Actor-Id"
    request_id_header: str = "X-Request-Id"
    trend_months: int = 6
    mock_data_dir: str = ""
    mock_unavailable_sources: tuple[str, ...] = ()
    low_adoption_rate_override: float | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        unavailable = os.environ.get("MOCK_SOURCES_UNAVAILABLE", "")
        override_raw = os.environ.get("AI_ADOPTION_LOW_ADOPTION_RATE", "")
        override = float(override_raw) if override_raw.strip() else None
        return cls(
            cache_backend=(os.environ.get("CACHE_BACKEND", "memory").strip().lower() or "memory"),
            cache_ttl_seconds=_env_int("DASH_AI_ADOPTION_CACHE_TTL_SECONDS", 60),
            redis_url=os.environ.get("REDIS_URL", ""),
            auth_mode=(os.environ.get("AUTH_MODE", "mock").strip().lower() or "mock"),
            actor_header=os.environ.get("ACTOR_HEADER", "X-Actor-Id"),
            request_id_header=os.environ.get("REQUEST_ID_HEADER", "X-Request-Id"),
            trend_months=_env_int("DASH_AI_ADOPTION_TREND_MONTHS", 6),
            mock_data_dir=os.environ.get("MOCK_DATA_DIR", ""),
            mock_unavailable_sources=tuple(s.strip() for s in unavailable.split(",") if s.strip()),
            low_adoption_rate_override=override,
        )
