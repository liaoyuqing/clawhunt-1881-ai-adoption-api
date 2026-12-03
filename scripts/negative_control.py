"""反向对照脚本：故意改坏实现，确认对应用例会变红。

目的：证明验收用例真的能「抓到」问题，而不是「未崩」就算通过。
做法：把工程复制到临时目录 -> 注入一处缺陷 -> 跑指定用例 -> 必须失败（非零退出码）。
缺陷只存在于临时副本，工作目录中的工程不被修改。

用法：
    python scripts/negative_control.py
输出：
    docs/checks/negative-control.log
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LOG_PATH = REPO_ROOT / "docs" / "checks" / "negative-control.log"

IGNORE = shutil.ignore_patterns(
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "docs",
    "*.pyc",
)


@dataclass(frozen=True)
class Mutation:
    """一处人为注入的缺陷。"""

    key: str
    ac: str
    description: str
    relative_file: str
    old_text: str
    new_text: str
    test_target: str


MUTATIONS = [
    Mutation(
        key="ac1-edit-ratio-mean",
        ac="AC1",
        description="把修改幅度中位数改成平均值（应得 0.2916，实得 0.2708）",
        relative_file="app/caliber/metrics.py",
        old_text="    return median(ratios)",
        new_text="    if not ratios:\n        return None\n    return round(sum(ratios) / len(ratios), 4)",
        test_target="tests/test_ac1_manual_metrics.py",
    ),
    Mutation(
        key="ac1-adoption-rate-always-one",
        ac="AC1",
        description="把采纳率固定为 1.0（掩盖真实的采纳数与输出数差异）",
        relative_file="app/caliber/metrics.py",
        old_text="    adopted = sum(1 for record in ctx.reviews if record.adopted)\n    return round(adopted / total, 4)",
        new_text="    return 1.0",
        test_target="tests/test_ac1_manual_metrics.py",
    ),
    Mutation(
        key="ac2-never-flag",
        ac="AC2",
        description="把连续低采纳所需月数改成 999，使 low_adoption 永远不触发",
        relative_file="app/service/ai_adoption.py",
        old_text="        required = self.caliber.low_adoption_consecutive_months",
        new_text="        required = 999",
        test_target="tests/test_ac2_low_adoption_flag.py",
    ),
    Mutation(
        key="ac3-hide-missing-source",
        ac="AC3",
        description="上游不可用时仍标记为可用，隐藏缺失来源并返回空数据",
        relative_file="app/service/ai_adoption.py",
        old_text="                health.append(SourceHealth(source_code, False, exc.reason))",
        new_text="                health.append(SourceHealth(source_code, True, exc.reason))",
        test_target="tests/test_ac3_partial_data.py",
    ),
    Mutation(
        key="auth-skip-permission",
        ac="权限",
        description="去掉站点越权校验，使无权限主体也能读取其它站点数据",
        relative_file="app/main.py",
        old_text="    if not actor.can_read_site(site_id):\n        raise ApiError(40300, \"无权访问该站点的数据\", http_status=403)",
        new_text="    pass",
        test_target="tests/test_envelope_and_auth.py",
    ),
]


def run_mutation(mutation: Mutation, workdir: Path) -> tuple[int, str]:
    """在临时副本里注入缺陷并运行对应用例，返回 (退出码, 输出尾部)。"""
    target = workdir / mutation.relative_file
    source = target.read_text(encoding="utf-8")
    if mutation.old_text not in source:
        raise RuntimeError(
            "缺陷注入锚点未命中: " + mutation.key + " @ " + mutation.relative_file
        )
    target.write_text(source.replace(mutation.old_text, mutation.new_text, 1), encoding="utf-8")

    # 继承当前环境：清空 PATH/SYSTEMROOT 会让 Windows 的 asyncio 导入失败，
    # 那样每次注入都会因为环境问题而非被测缺陷而「变红」，形成假绿。
    env = dict(os.environ)
    env["PYTHONPATH"] = str(workdir)
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", mutation.test_target],
        cwd=str(workdir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    return completed.returncode, output


def main() -> int:
    lines: list[str] = []
    lines.append("# 反向对照运行记录")
    lines.append("")
    lines.append("目的：证明验收用例能抓到人为注入的缺陷（而不是「未崩」即算通过）。")
    lines.append("方式：工程复制到临时目录 -> 注入缺陷 -> 跑指定用例 -> 期望用例失败（退出码非 0）。")
    lines.append("工作目录中的工程不受影响。")
    lines.append("")

    baseline = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    baseline_tail = ((baseline.stdout or "") + (baseline.stderr or "")).strip().splitlines()[-1:]
    lines.append("== 基线（未注入缺陷） ==")
    lines.append("命令: python -m pytest -q")
    lines.append("退出码: " + str(baseline.returncode))
    lines.append("结果: " + (baseline_tail[0] if baseline_tail else ""))
    lines.append("")
    if baseline.returncode != 0:
        lines.append("基线未通过，反向对照中止。")
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        LOG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return 1

    all_ok = True
    for mutation in MUTATIONS:
        with tempfile.TemporaryDirectory(prefix="negctl-") as tmp:
            workdir = Path(tmp) / "repo"
            shutil.copytree(REPO_ROOT, workdir, ignore=IGNORE)
            exit_code, output = run_mutation(mutation, workdir)

        failed = exit_code != 0
        # 判定必须建立在「断言失败」上：若失败原因是环境或收集错误，说明缺陷没被真正抓到。
        assertion_hit = ("AssertionError" in output) or ("assert " in output)
        if exit_code != 0 and not assertion_hit:
            raise RuntimeError(
                "用例失败但不是断言失败，判定不可信: " + mutation.key + "\n" + output[-2000:]
            )
        tail = output.strip().splitlines()[-3:]
        lines.append("== 注入缺陷: " + mutation.key + " ==")
        lines.append("验收标准: " + mutation.ac)
        lines.append("注入内容: " + mutation.description)
        lines.append("受影响文件: " + mutation.relative_file)
        lines.append("执行命令: python -m pytest -q " + mutation.test_target)
        lines.append("退出码: " + str(exit_code))
        lines.append("断言命中: " + ("是" if assertion_hit else "否"))
        lines.append("判定: " + ("用例变红且为断言失败（符合预期，说明该检查能抓到此缺陷）" if failed else "用例仍为绿（异常：检查未能抓到缺陷）"))
        for item in tail:
            lines.append("输出: " + item)
        lines.append("")
        if not failed:
            all_ok = False

    lines.append("== 总结 ==")
    lines.append("注入缺陷数: " + str(len(MUTATIONS)))
    lines.append("全部被对应用例抓到: " + ("是" if all_ok else "否"))
    lines.append("")

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("written " + str(LOG_PATH.relative_to(REPO_ROOT)))
    print("all_caught=" + str(all_ok))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
