"""采集验收证据：跑用例、调用接口、把实测值写入机读日志。

产出（均写入 docs/checks/）：
  pytest-run.log      完整用例清单与退出码
  sample-response-*.json  真实接口响应快照
  ac-states.log       固定 5 列机读证据表

用法：
    python scripts/collect_evidence.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHECK_DIR = REPO_ROOT / "docs" / "checks"
sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

OPERATOR = {"X-Actor-Id": "actor-ops"}
ANALYST = {"X-Actor-Id": "actor-analyst"}


def run_pytest() -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT)
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-v", "--tb=short"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    return completed.returncode, (completed.stdout or "") + (completed.stderr or "")


def collect_samples() -> list[tuple[str, str, int, dict]]:
    """调用真实接口，取回响应快照。返回 (文件名, 场景, HTTP 状态, 响应体)。"""
    samples: list[tuple[str, str, int, dict]] = []
    with TestClient(app) as client:
        client.headers.update(OPERATOR)
        for period in ("2026-06", "2026-05", "2026-01"):
            response = client.get(
                "/api/dash/ai-adoption", params={"site_id": "site-001", "period": period}
            )
            samples.append(
                ("sample-response-" + period + ".json", "正常取数 " + period, response.status_code, response.json())
            )

        client.headers.update({"X-Actor-Id": "actor-analyst"})
        denied = client.get(
            "/api/dash/ai-adoption", params={"site_id": "site-002", "period": "2026-06"}
        )
        samples.append(("sample-response-forbidden.json", "越权访问", denied.status_code, denied.json()))

        client.headers.update(OPERATOR)
        bad = client.get(
            "/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-13"}
        )
        samples.append(("sample-response-bad-period.json", "非法统计月份", bad.status_code, bad.json()))

    # 模拟 S5-GW 复核队列不可用
    os.environ["MOCK_SOURCES_UNAVAILABLE"] = "S5-GW"
    from app.deps import reset_dependencies

    reset_dependencies()
    with TestClient(app) as client:
        client.headers.update(OPERATOR)
        degraded = client.get(
            "/api/dash/ai-adoption", params={"site_id": "site-001", "period": "2026-06"}
        )
        samples.append(
            ("sample-response-partial-s5gw-down.json", "复核队列不可用", degraded.status_code, degraded.json())
        )
    os.environ.pop("MOCK_SOURCES_UNAVAILABLE", None)
    reset_dependencies()

    return samples


def metric(payload: dict, feature_code: str, code: str):
    for feature in payload["features"]:
        if feature["feature_code"] == feature_code:
            return feature["metrics"].get(code)
    return None


def feature_block(payload: dict, feature_code: str) -> dict:
    for feature in payload["features"]:
        if feature["feature_code"] == feature_code:
            return feature
    return {}


def build_ac_states(samples: list[tuple[str, str, int, dict]], pytest_rc: int, pytest_text: str) -> list[str]:
    """生成固定 5 列的机读证据表：AC编号|状态项|期望值|实测值|证据文件。"""
    rows: list[str] = []
    by_name = {name: payload for name, _, _, payload in samples}
    status_by_name = {name: status for name, _, status, _ in samples}
    normal = by_name["sample-response-2026-06.json"]["data"]
    may = by_name["sample-response-2026-05.json"]["data"]
    jan = by_name["sample-response-2026-01.json"]["data"]
    degraded = by_name["sample-response-partial-s5gw-down.json"]["data"]
    forbidden = by_name["sample-response-forbidden.json"]
    bad_period = by_name["sample-response-bad-period.json"]

    # 用例数量从 pytest 的收集摘要读取，而不是靠文本标记计数。
    collected = 0
    for line in pytest_text.splitlines():
        if line.startswith("collected ") and " items" in line:
            collected = int(line.split()[1])
            break
    passed = 0
    failed = 0
    for line in pytest_text.splitlines():
        if " passed" in line or " failed" in line:
            for token in line.replace("=", " ").replace(",", " ").split():
                if token == "passed":
                    continue
            parts = [p.strip() for p in line.replace("=", " ").split() if p.strip().isdigit()]
            if " failed" in line or " error" in line:
                failed = int(parts[-1]) if parts else failed
            else:
                passed = int(parts[-1]) if parts else passed
    total = collected if collected else passed + failed

    rows.append(
        "AC1|知识问答 2026-06 采纳率|0.8|"
        + str(metric(normal, "knowledge_qa", "AI_ADOPTION_RATE"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|知识问答 2026-06 输出数|5|"
        + str(metric(normal, "knowledge_qa", "AI_OUTPUT_COUNT"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|知识问答 2026-06 采纳数|4|"
        + str(metric(normal, "knowledge_qa", "AI_ADOPTED_COUNT"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|知识问答 2026-06 修改幅度中位数|0.2|"
        + str(metric(normal, "knowledge_qa", "AI_EDIT_RATIO_MEDIAN"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|知识问答 2026-06 拒答率|0.2|"
        + str(metric(normal, "knowledge_qa", "AI_REFUSAL_RATE"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|知识问答 2026-06 有用率|0.6|"
        + str(metric(normal, "knowledge_qa", "AI_USEFUL_RATE"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|智能客服 2026-06 采纳率|0.75|"
        + str(metric(normal, "support_chat", "AI_ADOPTION_RATE"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|智能客服 2026-06 修改幅度中位数|0.2|"
        + str(metric(normal, "support_chat", "AI_EDIT_RATIO_MEDIAN"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|智能客服 2026-06 升级人工率|0.25|"
        + str(metric(normal, "support_chat", "AI_ESCALATION_RATE"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|供需抽取 2026-06 采纳率|0.2|"
        + str(metric(normal, "supply_demand_extract", "AI_ADOPTION_RATE"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|供需抽取 2026-06 修改幅度中位数|0.25|"
        + str(metric(normal, "supply_demand_extract", "AI_EDIT_RATIO_MEDIAN"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|供需抽取 2026-05 采纳率|0.0|"
        + str(metric(may, "supply_demand_extract", "AI_ADOPTION_RATE"))
        + "|docs/checks/sample-response-2026-05.json"
    )
    rows.append(
        "AC1|供需抽取 2026-05 修改幅度中位数|None|"
        + str(metric(may, "supply_demand_extract", "AI_EDIT_RATIO_MEDIAN"))
        + "|docs/checks/sample-response-2026-05.json"
    )
    rows.append(
        "AC1|匹配推荐 2026-01 采纳率|0.6667|"
        + str(metric(jan, "match_recommend", "AI_ADOPTION_RATE"))
        + "|docs/checks/sample-response-2026-01.json"
    )
    rows.append(
        "AC1|匹配推荐 2026-01 修改幅度中位数|0.2916|"
        + str(metric(jan, "match_recommend", "AI_EDIT_RATIO_MEDIAN"))
        + "|docs/checks/sample-response-2026-01.json"
    )
    rows.append(
        "AC1|驳回原因分布 供需抽取 2026-06|字段缺失:2,分类错误:1,数量异常:1|"
        + ",".join(
            item["reason"] + ":" + str(item["count"])
            for item in metric(normal, "supply_demand_extract", "AI_REJECTION_REASON_DIST")
        )
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|近 6 个月趋势覆盖 2026-01 至 2026-06|6|"
        + str(len(normal["trend"]))
        + "|docs/checks/sample-response-2026-06.json"
    )

    low = feature_block(normal, "supply_demand_extract")
    rows.append(
        "AC2|供需抽取 low_adoption 标记|low_adoption|"
        + str(low.get("flag"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC2|连续低于阈值月数|2|" + str(low["low_adoption_detail"]["consecutive_months_below"])
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC2|低采纳阈值取自口径库|0.3|" + str(normal["thresholds"]["low_adoption_rate"])
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC2|连续月数要求取自口径库|2|" + str(normal["thresholds"]["low_adoption_consecutive_months"])
        + "|docs/checks/sample-response-2026-06.json"
    )
    other = feature_block(normal, "knowledge_qa")
    rows.append(
        "AC2|知识问答不触发 low_adoption|None|" + str(other.get("flag"))
        + "|docs/checks/sample-response-2026-06.json"
    )

    rows.append(
        "AC3|复核队列不可用时 HTTP 状态|200|" + str(status_by_name["sample-response-partial-s5gw-down.json"])
        + "|docs/checks/sample-response-partial-s5gw-down.json"
    )
    rows.append(
        "AC3|缺失来源标识|缺失 S5-GW|缺失 "
        + ",".join(item["source_code"] for item in degraded["missing_sources"])
        + "|docs/checks/sample-response-partial-s5gw-down.json"
    )
    rows.append(
        "AC3|受影响功能标注|knowledge_qa,support_chat|"
        + ",".join(
            sorted(
                {
                    feature_code
                    for item in degraded["missing_sources"]
                    for feature_code in item["affected_features"]
                }
            )
        )
        + "|docs/checks/sample-response-partial-s5gw-down.json"
    )
    rows.append(
        "AC3|不可用来源对应指标 AI_OUTPUT_COUNT 置空|None|"
        + str(metric(degraded, "knowledge_qa", "AI_OUTPUT_COUNT"))
        + "|docs/checks/sample-response-partial-s5gw-down.json"
    )
    rows.append(
        "AC3|未受影响功能 supply_demand_extract 的 AI_OUTPUT_COUNT|5|"
        + str(metric(degraded, "supply_demand_extract", "AI_OUTPUT_COUNT"))
        + "|docs/checks/sample-response-partial-s5gw-down.json"
    )
    rows.append(
        "AC3|整体数据状态|partial|" + str(degraded["data_status"])
        + "|docs/checks/sample-response-partial-s5gw-down.json"
    )

    rows.append(
        "接口|统一响应信封 code|0|"
        + str(by_name["sample-response-2026-06.json"].get("code"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "接口|越权访问 HTTP 状态|403|" + str(status_by_name["sample-response-forbidden.json"])
        + "|docs/checks/sample-response-forbidden.json"
    )
    rows.append(
        "接口|越权访问错误码|40300|" + str(forbidden.get("code"))
        + "|docs/checks/sample-response-forbidden.json"
    )
    rows.append(
        "接口|非法统计月份 HTTP 状态|400|" + str(status_by_name["sample-response-bad-period.json"])
        + "|docs/checks/sample-response-bad-period.json"
    )
    rows.append(
        "接口|非法统计月份错误码|40001|" + str(bad_period.get("code"))
        + "|docs/checks/sample-response-bad-period.json"
    )
    rows.append(
        "接口|缓存首次命中标记|miss|" + str(normal.get("cache"))
        + "|docs/checks/sample-response-2026-06.json"
    )
    rows.append(
        "AC1|知识问答 2026-01 采纳率|0.75|"
        + str(metric(jan, "knowledge_qa", "AI_ADOPTION_RATE"))
        + "|docs/checks/sample-response-2026-01.json"
    )
    rows.append(
        "AC1|知识问答 2026-01 修改幅度中位数|0.2|"
        + str(metric(jan, "knowledge_qa", "AI_EDIT_RATIO_MEDIAN"))
        + "|docs/checks/sample-response-2026-01.json"
    )
    rows.append(
        "用例|全量用例通过数|" + str(total) + "|" + str(passed)
        + "|docs/checks/pytest-run.log"
    )
    rows.append(
        "用例|全量用例退出码|0|" + str(pytest_rc) + "|docs/checks/pytest-run.log"
    )
    return rows


def main() -> int:
    CHECK_DIR.mkdir(parents=True, exist_ok=True)

    pytest_rc, pytest_text = run_pytest()
    (CHECK_DIR / "pytest-run.log").write_text(
        pytest_text
        + "\nEXIT_CODE="
        + str(pytest_rc)
        + "\n",
        encoding="utf-8",
    )

    samples = collect_samples()
    for name, _label, _status, payload in samples:
        (CHECK_DIR / name).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    rows = build_ac_states(samples, pytest_rc, pytest_text)
    (CHECK_DIR / "ac-states.log").write_text(
        "AC编号|状态项|期望值|实测值|证据文件\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
    )

    print("pytest_rc=" + str(pytest_rc))
    print("rows=" + str(len(rows)))
    print("samples=" + str(len(samples)))
    return 0 if pytest_rc == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
