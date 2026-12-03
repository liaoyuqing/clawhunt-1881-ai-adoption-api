from __future__ import annotations

import hmac
import os
from dataclasses import dataclass

from app.errors import ApiError


@dataclass(frozen=True)
class Actor:
    """请求主体。"""

    actor_id: str
    role: str
    site_ids: tuple[str, ...]

    def can_read_site(self, site_id: str) -> bool:
        if self.role == "platform_admin":
            return True
        return site_id in self.site_ids


# 演示用的虚构账号表。真实项目应替换为统一鉴权服务返回的主体。
MOCK_ACTORS: dict[str, Actor] = {
    "actor-ops": Actor(
        actor_id="actor-ops",
        role="site_operator",
        site_ids=("site-001", "site-002"),
    ),
    "actor-analyst": Actor(
        actor_id="actor-analyst",
        role="analyst",
        site_ids=("site-001",),
    ),
    "actor-admin": Actor(
        actor_id="actor-admin",
        role="platform_admin",
        site_ids=(),
    ),
}


def resolve_actor(actor_id: str, auth_mode: str = "mock") -> Actor:
    """解析请求主体。

    mock 模式按本地虚构账号表解析；真实模式读取由平台下发的签名头，
    密钥只从环境变量读取，缺失时拒绝请求而不是降级放行。
    """
    if auth_mode == "mock":
        actor = MOCK_ACTORS.get(actor_id)
        if actor is None:
            raise ApiError(40100, "请求主体不存在或未授权", http_status=401)
        return actor

    signature = os.environ.get("PLATFORM_SIGNATURE_SECRET", "")
    provided = os.environ.get("PLATFORM_ACTOR_SIGNATURE", "")
    if not signature:
        raise ApiError(40100, "鉴权服务未配置，拒绝放行", http_status=401)
    if not hmac.compare_digest(provided, signature):
        raise ApiError(40100, "请求主体签名校验失败", http_status=401)
    actor = MOCK_ACTORS.get(actor_id)
    if actor is None:
        raise ApiError(40100, "请求主体不存在或未授权", http_status=401)
    return actor
