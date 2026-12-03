from __future__ import annotations

from collections import Counter

from app.caliber.registry import CaliberMetric, CaliberRegistry, MetricContext
from app.textmetrics import edit_ratio, median

REJECTION_REASON_METRIC = "AI_REJECTION_REASON_DIST"


def _output_count(ctx: MetricContext) -> int:
    return len(ctx.reviews)


def _adopted_count(ctx: MetricContext) -> int:
    return sum(1 for record in ctx.reviews if record.adopted)


def _adoption_rate(ctx: MetricContext) -> float | None:
    total = len(ctx.reviews)
    if total == 0:
        return None
    adopted = sum(1 for record in ctx.reviews if record.adopted)
    return round(adopted / total, 4)


def _edit_ratio_median(ctx: MetricContext) -> float | None:
    """修改幅度中位数：只统计已采纳且存在定稿的输出。"""
    ratios = [
        edit_ratio(record.draft_text, record.final_text)
        for record in ctx.reviews
        if record.adopted and record.final_text is not None
    ]
    return median(ratios)


def _rejection_reason_dist(ctx: MetricContext) -> list[dict]:
    """驳回原因分布：按出现次数降序，同次数按原因字典序。"""
    reasons = [record.rejection_reason for record in ctx.reviews if not record.adopted and record.rejection_reason]
    counter = Counter(reasons)
    total = len(reasons)
    ordered = sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    return [
        {"reason": reason, "count": count, "ratio": round(count / total, 4) if total else 0.0}
        for reason, count in ordered
    ]


def _rejected_count(ctx: MetricContext) -> int:
    return sum(1 for record in ctx.reviews if not record.adopted)


def _refusal_rate(ctx: MetricContext) -> float | None:
    if not ctx.qa_logs:
        return None
    refused = sum(1 for log in ctx.qa_logs if log.refused)
    return round(refused / len(ctx.qa_logs), 4)


def _useful_rate(ctx: MetricContext) -> float | None:
    if not ctx.qa_logs:
        return None
    useful = sum(1 for log in ctx.qa_logs if log.useful)
    return round(useful / len(ctx.qa_logs), 4)


def _escalation_rate(ctx: MetricContext) -> float | None:
    """升级人工率：升级条数 / 输出数。"""
    if not ctx.reviews:
        return None
    escalated = sum(1 for record in ctx.reviews if record.escalated)
    return round(escalated / len(ctx.reviews), 4)


def build_registry() -> CaliberRegistry:
    """注册全部口径库计算函数。编码是业务代码与口径库之间的唯一契约。"""
    registry = CaliberRegistry()
    registry.register(
        CaliberMetric(
            code="AI_OUTPUT_COUNT",
            name="AI 输出数",
            unit="条",
            description="统计周期内该 AI 功能产生的输出总条数。",
            compute=_output_count,
        )
    )
    registry.register(
        CaliberMetric(
            code="AI_ADOPTED_COUNT",
            name="AI 采纳数",
            unit="条",
            description="统计周期内该 AI 功能输出被人工采纳的条数。",
            compute=_adopted_count,
        )
    )
    registry.register(
        CaliberMetric(
            code="AI_ADOPTION_RATE",
            name="AI 采纳率",
            unit="比率",
            description="采纳数除以输出数，保留 4 位小数。",
            compute=_adoption_rate,
        )
    )
    registry.register(
        CaliberMetric(
            code="AI_EDIT_RATIO_MEDIAN",
            name="修改幅度中位数",
            unit="比率",
            description="已采纳输出的草稿与定稿词元编辑距离除以草稿词元数，取中位数。",
            compute=_edit_ratio_median,
        )
    )
    registry.register(
        CaliberMetric(
            code="AI_REJECTED_COUNT",
            name="AI 驳回数",
            unit="条",
            description="统计周期内该 AI 功能输出被人工驳回的条数。",
            compute=_rejected_count,
        )
    )
    registry.register(
        CaliberMetric(
            code=REJECTION_REASON_METRIC,
            name="驳回原因分布",
            unit="条",
            description="按驳回原因统计条数与占比，按条数降序。",
            compute=_rejection_reason_dist,
        )
    )
    registry.register(
        CaliberMetric(
            code="AI_REFUSAL_RATE",
            name="拒答率",
            unit="比率",
            description="知识问答拒答条数除以问答日志总条数。",
            compute=_refusal_rate,
            needs_reviews=False,
            needs_qa_logs=True,
        )
    )
    registry.register(
        CaliberMetric(
            code="AI_USEFUL_RATE",
            name="有用率",
            unit="比率",
            description="知识问答被标记为有用的条数除以问答日志总条数。",
            compute=_useful_rate,
            needs_reviews=False,
            needs_qa_logs=True,
        )
    )
    registry.register(
        CaliberMetric(
            code="AI_ESCALATION_RATE",
            name="升级人工率",
            unit="比率",
            description="升级到人工处理的条数除以输出总条数。",
            compute=_escalation_rate,
        )
    )
    return registry
