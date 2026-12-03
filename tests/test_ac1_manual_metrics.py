"""AC1：各功能采纳率与修改幅度中位数与手工计算一致。

本文件所有期望值都是**人工手算**后写死的常量，不允许由被测代码再算一遍。
每个期望值上方都附了手工算式，便于验收逐条复核。

修改幅度口径：词元级编辑距离 / 草稿词元数，取中位数（偶数个样本取中间两个均值）。
"""

from __future__ import annotations

import pytest

from tests.conftest import api, feature_of, payload_of

# ---------------------------------------------------------------------------
# 手工计算基准（站点 site-001）
#
# 数据集构成见 scripts/gen_mock_data.py 的 FEATURE_PLAN 与各 *_PROFILES。
# 一个月的「输出数」= 该月采纳条数 + 该月驳回条数。
# ---------------------------------------------------------------------------

# 知识问答 2026-06：采纳 4 条 + 驳回 1 条
#   输出数 = 4 + 1 = 5
#   采纳数 = 4
#   采纳率 = 4 / 5 = 0.8
#   修改幅度四条分别为：
#     草稿「会员 手册 第三章 报销 流程」(5 词元) / 定稿同 -> 0 / 5 = 0.0
#     草稿「合同 模板 在 资源 中心」(5 词元) / 定稿多「下载」 -> 1 / 5 = 0.2
#     草稿「入驻 需要 提交 营业执照 扫描件」(5 词元) / 定稿少「扫描件」 -> 1 / 5 = 0.2
#     草稿「续约 提前 三十 天 申请」(5 词元) / 定稿多「提交」 -> 1 / 5 = 0.2
#   中位数 = 排序 [0.0, 0.2, 0.2, 0.2] 取中间两个均值 = (0.2 + 0.2) / 2 = 0.2
#   驳回原因：「出处不完整」1 条，占比 1 / 1 = 1.0
#   问答日志：共 10 条，拒答 2 条 -> 2 / 10 = 0.2；有用 6 条 -> 6 / 10 = 0.6
KNOWLEDGE_2026_06 = {
    "output_count": 5,
    "adopted_count": 4,
    "adoption_rate": 0.8,
    "edit_ratio_median": 0.2,
    "rejection_dist": [("出处不完整", 1, 1.0)],
    "refusal_rate": 0.2,
    "useful_rate": 0.6,
    "escalation_rate": 0.0,
}

# 知识问答 2026-01：采纳 3 条 + 驳回 1 条
#   输出数 = 3 + 1 = 4；采纳数 = 3；采纳率 = 3 / 4 = 0.75
#   修改幅度：0.0 / 0.2 / 0.2 -> 排序 [0.0, 0.2, 0.2] 中位数 = 0.2
#   问答日志：共 10 条，拒答 2 条 -> 0.2；有用 6 条 -> 0.6
KNOWLEDGE_2026_01 = {
    "output_count": 4,
    "adopted_count": 3,
    "adoption_rate": 0.75,
    "edit_ratio_median": 0.2,
    "rejection_dist": [("出处不完整", 1, 1.0)],
    "refusal_rate": 0.2,
    "useful_rate": 0.6,
    "escalation_rate": 0.0,
}

# 智能客服 2026-06：采纳 3 条 + 驳回 1 条
#   输出数 = 3 + 1 = 4；采纳数 = 3；采纳率 = 3 / 4 = 0.75
#   修改幅度：0.2（多「优先」）/ 0.0（无变化）/ 0.2（「本月」改「下月」）-> 排序 [0.0, 0.2, 0.2] 中位数 = 0.2
#   升级人工：当月首条被驳回输出记为升级 -> 1 / 4 = 0.25
SUPPORT_2026_06 = {
    "output_count": 4,
    "adopted_count": 3,
    "adoption_rate": 0.75,
    "edit_ratio_median": 0.2,
    "rejection_dist": [("超出服务范围", 1, 1.0)],
    "escalation_rate": 0.25,
}

# 智能客服 2026-03：采纳 4 条（含 profile0 重复一次）+ 驳回 1 条
#   输出数 = 4 + 1 = 5；采纳数 = 4；采纳率 = 4 / 5 = 0.8
#   修改幅度：0.2 / 0.0 / 0.2 / 0.2 -> 排序 [0.0, 0.2, 0.2, 0.2] 中位数 = (0.2 + 0.2) / 2 = 0.2
#   升级人工：1 / 5 = 0.2
SUPPORT_2026_03 = {
    "output_count": 5,
    "adopted_count": 4,
    "adoption_rate": 0.8,
    "edit_ratio_median": 0.2,
    "rejection_dist": [("超出服务范围", 1, 1.0)],
    "escalation_rate": 0.2,
}

# 供需抽取 2026-06：采纳 1 条 + 驳回 4 条
#   输出数 = 1 + 4 = 5；采纳数 = 1；采纳率 = 1 / 5 = 0.2
#   修改幅度：「企业 需求 轮胎 规格」(4 词元) / 定稿多「翻新」-> 1 / 4 = 0.25
#   驳回原因：「字段缺失」2 条 -> 2 / 4 = 0.5；「数量异常」1 条 -> 0.25；「分类错误」1 条 -> 0.25
EXTRACT_2026_06 = {
    "output_count": 5,
    "adopted_count": 1,
    "adoption_rate": 0.2,
    "edit_ratio_median": 0.25,
    "rejection_dist": [("字段缺失", 2, 0.5), ("数量异常", 1, 0.25), ("分类错误", 1, 0.25)],
    "escalation_rate": 0.0,
}

# 供需抽取 2026-02：采纳 2 条 + 驳回 2 条
#   输出数 = 2 + 2 = 4；采纳数 = 2；采纳率 = 2 / 4 = 0.5
#   修改幅度：0.25（多「翻新」）与 0.2（「三千」改「五千」，5 词元）-> 排序 [0.2, 0.25] 中位数 = (0.2 + 0.25) / 2 = 0.225
EXTRACT_2026_02 = {
    "output_count": 4,
    "adopted_count": 2,
    "adoption_rate": 0.5,
    "edit_ratio_median": 0.225,
    "rejection_dist": [("字段缺失", 1, 0.5), ("数量异常", 1, 0.5)],
    "escalation_rate": 0.0,
}

# 供需抽取 2026-05：当月无采纳记录，3 条全部被驳回
#   输出数 = 0 + 3 = 3；采纳数 = 0；采纳率 = 0 / 3 = 0.0
#   修改幅度：没有已采纳且有定稿的样本 -> 无值（null）
#   驳回原因：三条各 1 条 -> 各占 1 / 3 = 0.3333
EXTRACT_2026_05 = {
    "output_count": 3,
    "adopted_count": 0,
    "adoption_rate": 0.0,
    "edit_ratio_median": None,
    "rejection_dist": [("字段缺失", 1, 0.3333), ("数量异常", 1, 0.3333), ("分类错误", 1, 0.3333)],
    "escalation_rate": 0.0,
}

# 匹配推荐 2026-01：采纳 4 条 + 驳回 2 条
#   输出数 = 4 + 2 = 6；采纳数 = 4；采纳率 = 4 / 6 = 0.6667
#   修改幅度：
#     「A 供应 需求 匹配」(4 词元) / 定稿同 -> 0.0
#     「推荐 商机 编号 七」(4 词元) / 定稿「九」-> 1 / 4 = 0.25
#     「企业 资质 齐全」(3 词元) / 定稿「良好」-> 1 / 3 = 0.3333
#     「对接 会 议 安排」(4 词元) / 定稿「对接 会议 安排」-> 编辑距离 2 -> 2 / 4 = 0.5
#   中位数 = 排序 [0.0, 0.25, 0.3333, 0.5] 取中间两个均值 = (0.25 + 0.3333) / 2 = 0.2916
#   驳回原因：「资质不足」1 条、「信息不足」1 条，各占 0.5
MATCH_2026_01 = {
    "output_count": 6,
    "adopted_count": 4,
    "adoption_rate": 0.6667,
    "edit_ratio_median": 0.2916,
    "rejection_dist": [("资质不足", 1, 0.5), ("信息不足", 1, 0.5)],
    "escalation_rate": 0.0,
}


def _assert_rejection_dist(actual: list[dict], expected: list[tuple[str, int, float]]) -> None:
    """核对驳回原因分布。

    内容按「原因 -> (条数, 占比)」逐项核对，与返回顺序无关；
    排序规则单独核对：条数降序（同条数时按原因字典序，该规则写在实现里）。
    """
    assert len(actual) == len(expected), (actual, expected)
    actual_map = {item["reason"]: (item["count"], item["ratio"]) for item in actual}
    assert len(actual_map) == len(actual), "驳回原因不应重复"
    for reason, count, ratio in expected:
        assert reason in actual_map, (reason, actual_map)
        assert actual_map[reason] == (count, ratio), (reason, actual_map[reason], (count, ratio))

    counts = [item["count"] for item in actual]
    assert counts == sorted(counts, reverse=True), ("驳回原因应按条数降序", counts)


@pytest.mark.parametrize(
    ("period", "feature_code", "expected"),
    [
        ("2026-06", "knowledge_qa", KNOWLEDGE_2026_06),
        ("2026-01", "knowledge_qa", KNOWLEDGE_2026_01),
        ("2026-06", "support_chat", SUPPORT_2026_06),
        ("2026-03", "support_chat", SUPPORT_2026_03),
        ("2026-06", "supply_demand_extract", EXTRACT_2026_06),
        ("2026-02", "supply_demand_extract", EXTRACT_2026_02),
        ("2026-05", "supply_demand_extract", EXTRACT_2026_05),
        ("2026-01", "match_recommend", MATCH_2026_01),
    ],
)
def test_ac1_metrics_match_manual_calculation(api, period, feature_code, expected):
    """逐功能核对采纳率、修改幅度中位数与手工计算结果一致。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": period})
    assert response.status_code == 200, response.text
    data = payload_of(response)
    metrics = feature_of(data, feature_code)["metrics"]

    assert metrics["AI_OUTPUT_COUNT"] == expected["output_count"]
    assert metrics["AI_ADOPTED_COUNT"] == expected["adopted_count"]
    assert metrics["AI_ADOPTION_RATE"] == expected["adoption_rate"]
    assert metrics["AI_EDIT_RATIO_MEDIAN"] == expected["edit_ratio_median"]
    if feature_code == "support_chat":
        # 升级人工率只对智能客服返回。
        assert metrics["AI_ESCALATION_RATE"] == expected["escalation_rate"]
    else:
        assert "AI_ESCALATION_RATE" not in metrics
    _assert_rejection_dist(metrics["AI_REJECTION_REASON_DIST"], expected["rejection_dist"])

    if "refusal_rate" in expected:
        assert metrics["AI_REFUSAL_RATE"] == expected["refusal_rate"]
        assert metrics["AI_USEFUL_RATE"] == expected["useful_rate"]


def test_ac1_knowledge_qa_extra_metrics_only_on_knowledge_qa(api):
    """拒答率与有用率只出现在知识问答上。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    data = payload_of(response)
    knowledge = feature_of(data, "knowledge_qa")["metrics"]
    support = feature_of(data, "support_chat")["metrics"]
    assert knowledge["AI_REFUSAL_RATE"] == 0.2
    assert knowledge["AI_USEFUL_RATE"] == 0.6
    assert "AI_REFUSAL_RATE" not in support
    assert "AI_USEFUL_RATE" not in support
    assert support["AI_ESCALATION_RATE"] == 0.25


def test_ac1_adoption_rate_is_consistent_with_counts(api):
    """采纳率必须等于采纳数除以输出数，不能自相矛盾。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    data = payload_of(response)
    for feature in data["features"]:
        metrics = feature["metrics"]
        outputs = metrics["AI_OUTPUT_COUNT"]
        adopted = metrics["AI_ADOPTED_COUNT"]
        assert outputs == adopted + metrics["AI_REJECTED_COUNT"]
        if outputs:
            assert metrics["AI_ADOPTION_RATE"] == round(adopted / outputs, 4)


def test_ac1_trend_covers_six_months(api):
    """近 6 个月趋势：2026-06 往前 6 个月，即 2026-01 至 2026-06。"""
    response = api.get("/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"})
    data = payload_of(response)
    periods = [item["period"] for item in data["trend"]]
    assert periods == ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06"]
    assert data["trend_months"] == 6

    # 趋势里 2026-06 的供需抽取采纳率与当期一致：1 / 5 = 0.2
    target = None
    for month in data["trend"]:
        if month["period"] == "2026-06":
            for item in month["features"]:
                if item["feature_code"] == "supply_demand_extract":
                    target = item
    assert target is not None
    assert target["metrics"]["AI_ADOPTION_RATE"] == 0.2
    assert target["metrics"]["AI_OUTPUT_COUNT"] == 5
