# -*- coding: utf-8 -*-
"""历史跳过原因自由文本 -> 编码映射。

用法:
    python scripts/normalize_skip_reasons.py \
        --in data/skip_reason_samples.csv \
        --out out/skip_reasons_normalized.csv \
        --report out/skip_reasons_report.json \
        --rules rules/skip_reason_rules.yaml

输入 CSV 必须含列 step_run_id, skip_reason_text。
输出 CSV 固定四列：step_run_id, raw_text, mapped_code, matched_rule_id。
未命中任何规则的文本归 other_with_text，matched_rule_id 留空，留待 AI 归类工单处理。
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

FALLBACK_CODE = "other_with_text"
ID_COL = "step_run_id"
TEXT_COL = "skip_reason_text"


@dataclass(frozen=True)
class Rule:
    rule_id: str
    code: str
    priority: int
    pattern: re.Pattern[str]
    source: str


def load_rules(path: Path) -> tuple[list[Rule], dict[str, dict]]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    codes = {c["code"]: c for c in raw.get("codes", [])}
    rules: list[Rule] = []
    for item in raw.get("rules", []):
        rules.append(
            Rule(
                rule_id=str(item["rule_id"]),
                code=str(item["code"]),
                priority=int(item["priority"]),
                pattern=re.compile(str(item["pattern"])),
                source=str(item["pattern"]),
            )
        )
    # 排序：priority 降序，同 priority 按 rule_id 升序，保证确定性
    rules.sort(key=lambda r: (-r.priority, r.rule_id))
    for r in rules:
        if r.code not in codes:
            raise ValueError(f"rule {r.rule_id} 指向未声明的 code: {r.code}")
    return rules, codes


def match_one(text: str, rules: list[Rule]) -> tuple[str, str]:
    for rule in rules:
        if rule.pattern.search(text):
            return rule.code, rule.rule_id
    return FALLBACK_CODE, ""


def read_rows(path: Path) -> list[tuple[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = {ID_COL, TEXT_COL} - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"输入 CSV 缺少列: {sorted(missing)}")
        rows = []
        for row in reader:
            # 空行也计入总数，不吞行：id 与文本都为空时记一条空记录
            rows.append((row.get(ID_COL, "") or "", row.get(TEXT_COL, "") or ""))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="归一化历史跳过原因文本")
    parser.add_argument("--in", dest="inp", required=True, type=Path)
    parser.add_argument("--out", dest="out", required=True, type=Path)
    parser.add_argument("--report", dest="report", type=Path, default=None)
    parser.add_argument("--rules", dest="rules", type=Path,
                        default=Path(__file__).resolve().parents[1] / "rules/skip_reason_rules.yaml")
    args = parser.parse_args(argv)

    rules, codes = load_rules(args.rules)
    rows = read_rows(args.inp)

    out_rows = []
    by_code: dict[str, int] = {}
    by_category: dict[str, int] = {}
    missed: list[dict] = []
    hit = 0

    for step_run_id, text in rows:
        code, rule_id = match_one(text, rules)
        out_rows.append((step_run_id, text, code, rule_id))
        by_code[code] = by_code.get(code, 0) + 1
        cat = codes.get(code, {}).get("category", "unknown")
        by_category[cat] = by_category.get(cat, 0) + 1
        if code == FALLBACK_CODE:
            if len(missed) < 20:
                missed.append({"step_run_id": step_run_id, "raw_text": text})
        else:
            hit += 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["step_run_id", "raw_text", "mapped_code", "matched_rule_id"])
        writer.writerows(out_rows)

    total = len(out_rows)
    hit_rate = (hit / total) if total else 0.0
    report = {
        "rule_policy_version": "sop-skip-normalize-v1",
        "rules_file": str(args.rules),
        "rule_count": len(rules),
        "total": total,
        "hit": hit,
        "fallback": total - hit,
        "hit_rate": round(hit_rate, 4),
        "by_code": dict(sorted(by_code.items(), key=lambda kv: (-kv[1], kv[0]))),
        "by_category": dict(sorted(by_category.items())),
        "missed_samples": missed,
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"total={total} hit={hit} fallback={total - hit} hit_rate={hit_rate:.2%}")
    for code, n in report["by_code"].items():
        print(f"  {code:24s} {n}")
    if hit_rate < 0.70:
        print("WARNING: hit_rate 低于 70%", file=sys.stderr)
    return 0 if total else 1


if __name__ == "__main__":
    raise SystemExit(main())
