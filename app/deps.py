from __future__ import annotations

from functools import lru_cache

from fastapi import Header

from app.cache.base import CacheBackend
from app.cache.factory import build_cache_backend
from app.caliber.loader import CaliberConfig, load_caliber_config
from app.caliber.metrics import build_registry
from app.config import ACTOR_HEADER_NAME, Settings
from app.security import Actor, resolve_actor
from app.service.ai_adoption import AiAdoptionService
from app.upstream.http_clients import build_http_clients
from app.upstream.mock_clients import build_mock_clients


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()


@lru_cache(maxsize=1)
def get_caliber_config() -> CaliberConfig:
    return load_caliber_config()


def get_clients() -> dict:
    """按运行模式选择上游客户端集合。

    默认使用本地 mock 夹具；设置 UPSTREAM_MODE=http 时改走真实对接点。
    """
    import os

    mode = os.environ.get("UPSTREAM_MODE", "mock").strip().lower()
    if mode == "http":
        return build_http_clients()
    return build_mock_clients()


@lru_cache(maxsize=1)
def get_cache_backend() -> CacheBackend:
    settings = get_settings()
    return build_cache_backend(settings.cache_backend, settings.redis_url)


@lru_cache(maxsize=1)
def get_service() -> AiAdoptionService:
    settings = get_settings()
    return AiAdoptionService(
        caliber=get_caliber_config(),
        registry=build_registry(),
        clients=get_clients(),
        cache=get_cache_backend(),
        cache_ttl_seconds=settings.cache_ttl_seconds,
        trend_months=settings.trend_months,
        low_adoption_rate_override=settings.low_adoption_rate_override,
    )


def reset_dependencies() -> None:
    """清空进程内缓存的依赖实例，供测试在切换运行期开关后重建。"""
    get_settings.cache_clear()
    get_caliber_config.cache_clear()
    get_cache_backend.cache_clear()
    get_service.cache_clear()


def get_actor(actor_id: str | None = Header(default=None, alias=ACTOR_HEADER_NAME)) -> Actor:
    """依赖项：解析请求主体。缺失或非法一律拒绝。"""
    settings = get_settings()
    if not actor_id:
        from app.errors import ApiError

        raise ApiError(40100, "缺少请求主体标识", http_status=401)
    return resolve_actor(actor_id, settings.auth_mode)
