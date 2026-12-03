from __future__ import annotations

import re

PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def parse_period(period: str) -> tuple[int, int]:
    """把 `YYYY-MM` 解析为 (年, 月)，格式非法时抛 ValueError。"""
    if not PERIOD_RE.match(period or ""):
        raise ValueError("period 必须形如 YYYY-MM")
    year, month = period.split("-")
    return int(year), int(month)


def format_period(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def month_range(end_period: str, count: int) -> list[str]:
    """返回以 end_period 结尾、长度为 count 的连续月份列表（升序）。"""
    year, month = parse_period(end_period)
    periods: list[str] = []
    for offset in range(count - 1, -1, -1):
        y, m = shift_month(year, month, -offset)
        periods.append(format_period(y, m))
    return periods
