from __future__ import annotations

import uuid

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse

from app.config import Settings
from app.deps import get_actor, get_service, get_settings
from app.envelope import failure, success
from app.errors import ApiError
from app.periods import parse_period
from app.security import Actor
from app.service.ai_adoption import AiAdoptionService

app = FastAPI(
    title="运营管理平台 · 管理驾驶舱",
    version="0.1.0",
    description=(
        "AI 采纳率面板聚合接口。按 AI 功能输出采纳率、修改幅度中位数、"
        "驳回原因分布与近 6 个月趋势，数据来源为 AI 复核队列、知识库问答日志与匹配复核记录。"
    ),
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """为每个请求生成或透传 request_id，写入响应头与统一信封。"""
    settings = get_settings()
    incoming = request.headers.get(settings.request_id_header)
    request_id = incoming or ("req-" + uuid.uuid4().hex)
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers[settings.request_id_header] = request_id
    return response


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError):
    request_id = getattr(request.state, "request_id", "req-unknown")
    return JSONResponse(
        status_code=exc.http_status,
        content=failure(exc.code, exc.message, request_id),
    )


@app.get("/api/dash/ai-adoption", summary="AI 采纳率面板聚合数据")
def get_ai_adoption(
    request: Request,
    site_id: str = Query(..., description="站点标识", min_length=1),
    period: str = Query(..., description="统计月份，格式 YYYY-MM"),
    actor: Actor = Depends(get_actor),
    service: AiAdoptionService = Depends(get_service),
) -> dict:
    """按 AI 功能返回采纳率面板数据。"""
    request_id = getattr(request.state, "request_id", "req-unknown")
    try:
        parse_period(period)
    except ValueError as exc:
        raise ApiError(40001, str(exc)) from exc

    if not actor.can_read_site(site_id):
        raise ApiError(40300, "无权访问该站点的数据", http_status=403)

    payload = service.aggregate(site_id, period)
    return success(payload, request_id)


@app.get("/api/dash/ai-adoption/caliber", summary="口径库指标注册表")
def get_caliber_registry(
    request: Request,
    actor: Actor = Depends(get_actor),
    service: AiAdoptionService = Depends(get_service),
) -> dict:
    """返回口径库已注册的指标编码与元信息，便于前端与验收核对取数口径。"""
    request_id = getattr(request.state, "request_id", "req-unknown")
    return success(
        {
            "caliber_version": service.caliber.caliber_version,
            "metrics": service.describe_caliber(),
            "features": [
                {
                    "feature_code": item.feature_code,
                    "feature_name": item.feature_name,
                    "review_source": item.review_source,
                    "qa_log_source": item.qa_log_source,
                    "metric_codes": list(item.metric_codes()),
                }
                for item in service.caliber.features
            ],
            "thresholds": {
                "low_adoption_rate": service.threshold(),
                "low_adoption_consecutive_months": service.caliber.low_adoption_consecutive_months,
            },
        },
        request_id,
    )


@app.get("/healthz", summary="存活探针")
def healthz() -> dict:
    settings: Settings = get_settings()
    return success({"status": "ok", "app": settings.app_name}, "req-health")
