# -*- coding: utf-8 -*-
"""统计归一化结果里落到 other_with_text 的文本分布，输出补规则建议。

用法:
    python tools/analyze_fallback.py --in out/skip_reasons_normalized.csv
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

KEYWORDS = {
    "人手不够": "staff_shortage",
    "预算那边还在走流程": "budget_not_approved",
    "钱没批下来": "budget_not_approved",
    "经费还没落实": "budget_not_approved",
    "材料还在路上": "prerequisite_missing",
    "操作说明没写清楚": "step_unclear",
    "说明写得含糊": "step_unclear",
    "系统一直转圈": "system_blocked",
    "电脑死机了": "system_blocked",
    "和前面那一步重叠了": "duplicate_step",
    "上次做过了": "duplicate_step",
    "时间上错不开": "time_conflict",
    "会员拒绝了这次安排": "member_declined",
    "会员说等下个月再说": "customer_request",
    "场地另有他用": "venue_unavailable",
    "这个环节暂时搁置": "not_applicable",
    "条件还差一点": "prerequisite_missing",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="分析未命中文本")
    parser.add_argument("--in", dest="inp", type=Path,
                        default=Path(__file__).resolve().parents[1] / "out/skip_reasons_normalized.csv")
    args = parser.parse_args(argv)

    with args.inp.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    fallback = [r for r in rows if r["mapped_code"] == "other_with_text"]
    print(f"total={len(rows)} fallback={len(fallback)} rate={len(fallback)/len(rows):.2%}")

    suggestions: Counter[str] = Counter()
    unexplained: list[str] = []
    for r in fallback:
        text = r["raw_text"]
        hit = None
        for needle, code in KEYWORDS.items():
            if needle in text:
                hit = code
                break
        if hit:
            suggestions[hit] += 1
        else:
            unexplained.append(text)

    print("\n可补规则的未命中样本 -> 建议 code:")
    for code, n in suggestions.most_common():
        print(f"  {code:24s} {n}")
    print(f"\n完全无关联样本（应保持 other_with_text）: {len(unexplained)}")
    for t in unexplained[:5]:
        print("  -", t)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
