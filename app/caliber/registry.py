from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class MetricContext:
    """一次指标计算所需的全部输入。"""

    reviews: tuple = field(default_factory=tuple)
    qa_logs: tuple = field(default_factory=tuple)


@dataclass(frozen=True)
class CaliberMetric:
    """一条口径库条目：编码 + 计算函数 + 元信息。"""

    code: str
    name: str
    unit: str
    description: str
    compute: Callable[[MetricContext], Any]
    needs_reviews: bool = True
    needs_qa_logs: bool = False
    version: str = "1.0.0"


class CaliberRegistry:
    """口径库计算函数注册表。按编码取数，不在业务代码里散落计算公式。"""

    def __init__(self) -> None:
        self._metrics: dict[str, CaliberMetric] = {}

    def register(self, metric: CaliberMetric) -> CaliberMetric:
        if metric.code in self._metrics:
            raise ValueError(f"口径库编码重复: {metric.code}")
        self._metrics[metric.code] = metric
        return metric

    def get(self, code: str) -> CaliberMetric:
        try:
            return self._metrics[code]
        except KeyError as exc:
            raise KeyError(f"未注册的口径库编码: {code}") from exc

    def has(self, code: str) -> bool:
        return code in self._metrics

    def codes(self) -> list[str]:
        return sorted(self._metrics)

    def describe(self) -> list[dict[str, Any]]:
        return [
            {
                "code": m.code,
                "name": m.name,
                "unit": m.unit,
                "version": m.version,
                "description": m.description,
                "needs_reviews": m.needs_reviews,
                "needs_qa_logs": m.needs_qa_logs,
            }
            for m in sorted(self._metrics.values(), key=lambda item: item.code)
        ]

    def compute(self, code: str, ctx: MetricContext) -> Any:
        return self.get(code).compute(ctx)
