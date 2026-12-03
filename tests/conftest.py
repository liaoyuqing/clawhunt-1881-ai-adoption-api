"""测试夹具。

原则：每个用例都从干净的依赖实例开始，避免进程内缓存或 lru_cache 把上一次
用例的结果带进来（那会让降级类用例被缓存命中掩盖）。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.deps import reset_dependencies  # noqa: E402
from app.main import app  # noqa: E402

OPERATOR = {"X-Actor-Id": "actor-ops"}
ANALYST = {"X-Actor-Id": "actor-analyst"}
ADMIN = {"X-Actor-Id": "actor-admin"}


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """每个用例都回到默认运行期配置。"""
    for name in (
        "MOCK_SOURCES_UNAVAILABLE",
        "AI_ADOPTION_LOW_ADOPTION_RATE",
        "UPSTREAM_MODE",
        "CACHE_BACKEND",
        "REDIS_URL",
        "AUTH_MODE",
    ):
        monkeypatch.delenv(name, raising=False)
    reset_dependencies()
    yield
    reset_dependencies()


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def api(client: TestClient) -> TestClient:
    """带运营人员身份的客户端。"""
    client.headers.update(OPERATOR)
    return client


def payload_of(response) -> dict:
    """取出统一信封中的 data 部分。"""
    body = response.json()
    assert body["code"] == 0, body
    return body["data"]


def feature_of(payload: dict, feature_code: str) -> dict:
    for item in payload["features"]:
        if item["feature_code"] == feature_code:
            return item
    raise AssertionError("未找到功能: " + feature_code)


def trend_of(payload: dict, feature_code: str, period: str) -> dict:
    for month in payload["trend"]:
        if month["period"] != period:
            continue
        for item in month["features"]:
            if item["feature_code"] == feature_code:
                return item
    raise AssertionError("未找到趋势点: " + feature_code + "@" + period)
