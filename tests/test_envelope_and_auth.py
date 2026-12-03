"""统一响应信封、权限依赖与参数校验。"""

from __future__ import annotations

from tests.conftest import ADMIN, ANALYST, OPERATOR, api, client, feature_of, payload_of


def test_envelope_shape_on_success(api):
    """成功响应统一信封：code / message / data / request_id。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    body = response.json()
    assert response.status_code == 200
    assert set(body) >= {"code", "message", "data", "request_id"}
    assert body["code"] == 0
    assert body["message"] == "ok"
    assert body["request_id"]
    assert response.headers["X-Request-Id"] == body["request_id"]


def test_request_id_is_propagated_from_header(client):
    """客户端传入的 request id 会被透传，便于链路排查。"""
    client.headers.update(OPERATOR)
    client.headers.update({"X-Request-Id": "req-trace-0001"})
    response = client.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    assert response.json()["request_id"] == "req-trace-0001"


def test_missing_actor_is_rejected(client):
    """缺少请求主体标识 -> 401，仍使用统一信封。"""
    response = client.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    assert response.status_code == 401
    body = response.json()
    assert body["code"] == 40100
    assert body["data"] is None
    assert body["request_id"]


def test_unknown_actor_is_rejected(client):
    """未知请求主体 -> 401。"""
    client.headers.update({"X-Actor-Id": "actor-unknown"})
    response = client.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    assert response.status_code == 401
    assert response.json()["code"] == 40100


def test_actor_cannot_read_other_site(client):
    """分析师只能看授权站点，越权访问 -> 403。"""
    client.headers.update(ANALYST)
    ok = client.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    assert ok.status_code == 200

    denied = client.get("/api/dash/ai-adoption", params={"site_id": "site-002", "period": "2026-06"})
    assert denied.status_code == 403
    body = denied.json()
    assert body["code"] == 40300
    assert body["data"] is None


def test_admin_can_read_any_site(client):
    """平台管理员可访问任意站点。"""
    client.headers.update(ADMIN)
    response = client.get("/api/dash/ai-adoption", params={"site_id": "site-002", "period": "2026-06"})
    assert response.status_code == 200
    assert payload_of(response)["site_id"] == "site-002"


def test_invalid_period_is_rejected(api):
    """统计月份格式非法 -> 400，统一信封返回错误码。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-13"})
    assert response.status_code == 400
    body = response.json()
    assert body["code"] == 40001
    assert body["data"] is None


def test_missing_required_query_param(api):
    """缺少必填参数 -> 422。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001"})
    assert response.status_code == 422


def test_healthz_ok(api):
    """存活探针返回统一信封。"""
    response = api.get("/healthz")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "ok"
