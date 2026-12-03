from __future__ import annotations

from typing import Sequence


def tokenize(text: str) -> list[str]:
    """按空白切分词元。"""
    return text.split()


def levenshtein_distance(left: Sequence[str], right: Sequence[str]) -> int:
    """词元级编辑距离（插入 / 删除 / 替换 各计 1）。"""
    if not left:
        return len(right)
    if not right:
        return len(left)
    previous = list(range(len(right) + 1))
    for i, left_token in enumerate(left, start=1):
        current = [i]
        for j, right_token in enumerate(right, start=1):
            cost = 0 if left_token == right_token else 1
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost))
        previous = current
    return previous[-1]


def edit_ratio(draft_text: str, final_text: str | None) -> float:
    """修改幅度：草稿与定稿的词元级编辑距离除以草稿词元数，保留 4 位小数。"""
    if final_text is None:
        return 0.0
    draft = tokenize(draft_text)
    if not draft:
        return 0.0
    return round(levenshtein_distance(draft, tokenize(final_text)) / len(draft), 4)


def median(values: list[float]) -> float | None:
    """中位数；偶数个样本取中间两个的均值，保留 4 位小数。"""
    if not values:
        return None
    ordered = sorted(values)
    count = len(ordered)
    if count % 2 == 1:
        return round(ordered[count // 2], 4)
    middle = count // 2
    return round((ordered[middle - 1] + ordered[middle]) / 2, 4)
