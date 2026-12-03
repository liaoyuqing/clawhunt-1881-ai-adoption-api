"""生成虚构数据集（AI 复核记录与知识库问答日志）。

数据集全部为虚构内容：站点名、功能名、文本与驳回原因均为示例，不含任何真实企业或个人信息。
每条采纳记录的「草稿 / 定稿」文本被刻意设计成可手工计算修改幅度（词元级编辑距离 / 草稿词元数），
便于验收用例写出人工算出的期望值。

用法：
    python scripts/gen_mock_data.py
生成：
    data/mock/s5_gw_reviews.json
    data/mock/s3_match_reviews.json
    data/mock/s3_kb_qa_logs.json
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "data" / "mock"

SITE_PRIMARY = "site-001"
SITE_SECONDARY = "site-002"

# --------------------------------------------------------------------------
# 已采纳输出的「草稿 / 定稿」文本模板。
# 括号内为手工推算的修改幅度（编辑距离 / 草稿词元数）。
# --------------------------------------------------------------------------
KNOWLEDGE_PROFILES = [
    ("会员 手册 第三章 报销 流程", "会员 手册 第三章 报销 流程"),          # 0 / 5 = 0.0
    ("合同 模板 在 资源 中心", "合同 模板 在 资源 中心 下载"),              # 1 / 5 = 0.2
    ("入驻 需要 提交 营业执照 扫描件", "入驻 需要 提交 营业执照"),          # 1 / 5 = 0.2
    ("续约 提前 三十 天 申请", "续约 提前 三十 天 提交 申请"),            # 1 / 5 = 0.2
]

SUPPORT_PROFILES = [
    ("工单 已 转 人工 处理", "工单 已 转 人工 优先 处理"),                # 1 / 5 = 0.2
    ("退款 流程 见 帮助 中心", "退款 流程 见 帮助 中心"),                  # 0 / 5 = 0.0
    ("活动 报名 截止 本月 底", "活动 报名 截止 下月 底"),                # 1 / 5 = 0.2
]

EXTRACT_PROFILES = [
    ("企业 需求 轮胎 规格", "企业 需求 轮胎 规格 翻新"),                  # 1 / 4 = 0.25
    ("供应 能力 每月 三千 吨", "供应 能力 每月 五千 吨"),                  # 1 / 5 = 0.2
    ("交付 周期 十五 天", "交付 周期 二十 天"),                          # 1 / 4 = 0.25
]

MATCH_PROFILES = [
    ("A 供应 需求 匹配", "A 供应 需求 匹配"),                            # 0 / 4 = 0.0
    ("推荐 商机 编号 七", "推荐 商机 编号 九"),                            # 1 / 4 = 0.25
    ("企业 资质 齐全", "企业 资质 良好"),                                # 1 / 3 = 0.3333
    ("对接 会 议 安排", "对接 会议 安排"),                                # 1 / 4 = 0.25
]

# --------------------------------------------------------------------------
# 每个功能每个月份的记录构成。
# adopted_indexes 指向对应文本模板；reasons 为该月驳回记录的原因列表。
# --------------------------------------------------------------------------
FEATURE_PLAN = {
    "knowledge_qa": {
        "source": "S5-GW",
        "profiles": KNOWLEDGE_PROFILES,
        "months": {
            "2025-12": ([0, 1, 2, 3], ["出处不完整"]),
            "2026-01": ([0, 1, 2], ["出处不完整"]),
            "2026-02": ([0, 1, 2, 3], ["口径不匹配"]),
            "2026-03": ([0, 1, 2], ["出处不完整"]),
            "2026-04": ([0, 1, 2, 3], ["口径不匹配"]),
            "2026-05": ([0, 1, 2, 3], ["出处不完整"]),
            "2026-06": ([0, 1, 2, 3], ["出处不完整"]),
        },
    },
    "support_chat": {
        "source": "S5-GW",
        "profiles": SUPPORT_PROFILES,
        "months": {
            "2025-12": ([0, 1], ["超出服务范围", "转人工原因不匹配"]),
            "2026-01": ([0, 1], ["超出服务范围", "转人工原因不匹配"]),
            "2026-02": ([0, 1, 2], ["超出服务范围"]),
            "2026-03": ([0, 1, 2, 0], ["超出服务范围"]),
            "2026-04": ([0, 1, 2], ["转人工原因不匹配"]),
            "2026-05": ([0, 1, 2], ["超出服务范围"]),
            "2026-06": ([0, 1, 2], ["超出服务范围"]),
        },
    },
    "supply_demand_extract": {
        "source": "S3-MATCH",
        "profiles": EXTRACT_PROFILES,
        "months": {
            "2025-12": ([0, 1, 2], ["字段缺失"]),
            "2026-01": ([0, 1, 2], ["字段缺失"]),
            "2026-02": ([0, 1], ["字段缺失", "数量异常"]),
            "2026-03": ([0, 1, 2], ["分类错误"]),
            "2026-04": ([0, 1, 2], ["字段缺失"]),
            "2026-05": ([], ["字段缺失", "数量异常", "分类错误"]),
            "2026-06": ([0], ["字段缺失", "字段缺失", "数量异常", "分类错误"]),
        },
    },
    "match_recommend": {
        "source": "S3-MATCH",
        "profiles": MATCH_PROFILES,
        "months": {
            "2025-12": ([0, 1, 2, 3], ["资质不足", "信息不足"]),
            "2026-01": ([0, 1, 2, 3], ["资质不足", "信息不足"]),
            "2026-02": ([0, 1, 2], ["信息不足"]),
            "2026-03": ([0, 1, 2, 3, 1], ["资质不足"]),
            "2026-04": ([0, 1, 2, 3], ["信息不足"]),
            "2026-05": ([0, 1, 2, 3, 0], ["资质不足"]),
            "2026-06": ([0, 1, 2, 3], ["资质不足", "信息不足"]),
        },
    },
}

# 知识问答问答日志：每月总量 / 拒答数 / 有用数。
QA_LOG_PLAN = {
    "2025-12": (10, 1, 5),
    "2026-01": (10, 2, 6),
    "2026-02": (10, 1, 7),
    "2026-03": (10, 2, 6),
    "2026-04": (10, 1, 8),
    "2026-05": (10, 3, 5),
    "2026-06": (10, 2, 6),
}


def build_reviews() -> tuple[list[dict], list[dict]]:
    """按计划生成复核记录，按来源分桶返回。"""
    buckets: dict[str, list[dict]] = {"S5-GW": [], "S3-MATCH": []}
    for feature_code, plan in FEATURE_PLAN.items():
        profiles = plan["profiles"]
        for period, (adopted_indexes, reasons) in plan["months"].items():
            seq = 0
            for profile_index in adopted_indexes:
                draft, final = profiles[profile_index]
                seq += 1
                buckets[plan["source"]].append(
                    {
                        "output_id": f"{feature_code}-{period}-a{seq:02d}",
                        "site_id": SITE_PRIMARY,
                        "feature_code": feature_code,
                        "period": period,
                        "review_state": "adopted",
                        "draft_text": draft,
                        "final_text": final,
                        "rejection_reason": None,
                        "escalated": False,
                        "reviewed_at": f"{period}-16T09:{seq:02d}:00Z",
                    }
                )
            rejected_seq = 0
            for reason in reasons:
                seq += 1
                rejected_seq += 1
                # 智能客服：每月第一条被驳回的输出记为「升级人工」，便于手工推算升级人工率。
                escalated = feature_code == "support_chat" and rejected_seq == 1
                buckets[plan["source"]].append(
                    {
                        "output_id": f"{feature_code}-{period}-r{seq:02d}",
                        "site_id": SITE_PRIMARY,
                        "feature_code": feature_code,
                        "period": period,
                        "review_state": "rejected",
                        "draft_text": "待人工确认的输出内容",
                        "final_text": None,
                        "rejection_reason": reason,
                        "escalated": escalated,
                        "reviewed_at": f"{period}-17T09:{seq:02d}:00Z",
                    }
                )
    return buckets["S5-GW"], buckets["S3-MATCH"]


def build_qa_logs() -> list[dict]:
    items: list[dict] = []
    for period, (total, refused, useful) in QA_LOG_PLAN.items():
        for index in range(total):
            # 前 refused 条为拒答；其后的 useful 条为有用。两者互斥，便于手工推算拒答率与有用率。
            is_refused = index < refused
            is_useful = (not is_refused) and (index - refused) < useful
            items.append(
                {
                    "log_id": f"qa-{period}-{index + 1:02d}",
                    "site_id": SITE_PRIMARY,
                    "feature_code": "knowledge_qa",
                    "period": period,
                    "refused": is_refused,
                    "useful": is_useful,
                    "created_at": f"{period}-18T10:{index:02d}:00Z",
                }
            )
    return items


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {path.relative_to(REPO_ROOT)}")


def main() -> None:
    s5_gw, s3_match = build_reviews()
    write_json(
        OUT_DIR / "s5_gw_reviews.json",
        {
            "source_code": "S5-GW",
            "note": "虚构数据：AI 复核队列统计接口的返回样例。",
            "items": s5_gw,
        },
    )
    write_json(
        OUT_DIR / "s3_match_reviews.json",
        {
            "source_code": "S3-MATCH",
            "note": "虚构数据：供需抽取与匹配推荐的复核记录样例。",
            "items": s3_match,
        },
    )
    write_json(
        OUT_DIR / "s3_kb_qa_logs.json",
        {
            "source_code": "S3-KB",
            "note": "虚构数据：知识库问答日志样例。",
            "items": build_qa_logs(),
        },
    )


if __name__ == "__main__":
    main()
