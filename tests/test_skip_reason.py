# -*- coding: utf-8 -*-
"""sop_skip_reason 编码表、种子、归一化脚本的验收测试。"""
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import CODE_PATTERN, SopSkipReason
from normalize_skip_reasons import FALLBACK_CODE, load_rules, match_one
from seeds.sop_skip_reason_seed import RULES_PATH, load_code_rows, seed

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data/skip_reason_samples.csv"
NORMALIZER = ROOT / "scripts/normalize_skip_reasons.py"

EXPECTED_CODES = {
    "not_applicable", "member_declined", "prerequisite_missing",
    "staff_shortage", "venue_unavailable", "budget_not_approved",
    "duplicate_step", "step_unclear", "system_blocked",
    "customer_request", "time_conflict", "other_with_text",
}
EXPECTED_CATEGORIES = {"condition", "resource", "process", "other"}


# ---------- 验收标准 1：12 编码 4 类，code 唯一且小写下划线 ----------

def test_seed_counts(session):
    rows = load_code_rows()
    assert len(rows) == 12
    assert {r["code"] for r in rows} == EXPECTED_CODES
    assert {r["category"] for r in rows} == EXPECTED_CATEGORIES
    for r in rows:
        assert CODE_PATTERN.match(r["code"]), r["code"]
        assert r["label"]
        assert isinstance(r["sort_order"], int)


def test_seed_written_and_regex(session):
    rows = load_code_rows()
    result = seed(session, rows)
    session.commit()
    assert result["total"] == 12
    stored = session.execute(select(SopSkipReason)).scalars().all()
    assert len(stored) == 12
    assert len({s.category for s in stored}) == 4
    for s in stored:
        assert re.match(r"^[a-z][a-z_]*$", s.code)


def test_seed_idempotent(session):
    rows = load_code_rows()
    seed(session, rows)
    session.commit()
    second = seed(session, rows)
    session.commit()
    assert second["inserted"] == 0
    assert second["updated"] == 12
    assert second["total"] == 12


def test_code_unique_constraint(session):
    session.add(SopSkipReason(code="not_applicable", label="重复", category="condition",
                              is_active=True, sort_order=1))
    session.commit()
    session.add(SopSkipReason(code="not_applicable", label="重复2", category="condition",
                              is_active=True, sort_order=2))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


# ---------- 验收标准 2：300 条运行成功、CSV 300 行、命中率 >= 70% ----------

def test_samples_file_has_300_rows():
    assert SAMPLES.exists(), "先运行 tools/gen_samples.py 生成样本"
    with SAMPLES.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 300
    assert {"step_run_id", "skip_reason_text"} <= set(rows[0])


def test_normalize_end_to_end(tmp_path):
    out_csv = tmp_path / "normalized.csv"
    report_path = tmp_path / "report.json"
    proc = subprocess.run(
        [sys.executable, str(NORMALIZER),
         "--in", str(SAMPLES), "--out", str(out_csv),
         "--report", str(report_path), "--rules", str(RULES_PATH)],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert proc.returncode == 0, proc.stderr

    with out_csv.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 300
    assert list(rows[0].keys()) == ["step_run_id", "raw_text", "mapped_code", "matched_rule_id"]

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["total"] == 300
    assert report["hit_rate"] >= 0.70, report
    assert sum(report["by_code"].values()) == 300
    assert sum(report["by_category"].values()) == 300
    assert isinstance(report["missed_samples"], list)


def test_fallback_code_used(session):
    rules, codes = load_rules(RULES_PATH)
    code, rule_id = match_one("会员到场 12 人，签到完成", rules)
    assert code == FALLBACK_CODE
    assert rule_id == ""


# ---------- 验收标准 3：多条命中按 priority 取最高，有单测覆盖 ----------

@pytest.mark.parametrize(
    "text,expected_code,expected_rule",
    [
        ("场地不可用，会员婉拒", "member_declined", "R-MD-001"),
        ("预算未批，时间冲突", "budget_not_approved", "R-BN-001"),
        ("系统故障，步骤说明不清", "system_blocked", "R-SB-001"),
    ],
)
def test_priority_conflict(text, expected_code, expected_rule):
    rules, _ = load_rules(RULES_PATH)
    code, rule_id = match_one(text, rules)
    assert (code, rule_id) == (expected_code, expected_rule)


def test_rules_sorted_deterministic():
    rules, _ = load_rules(RULES_PATH)
    keys = [(-r.priority, r.rule_id) for r in rules]
    assert keys == sorted(keys)


def test_all_rule_codes_declared():
    rules, codes = load_rules(RULES_PATH)
    assert rules, "规则为空"
    for r in rules:
        assert r.code in codes, r.rule_id


def test_priority_is_descending_by_construction():
    rules, _ = load_rules(RULES_PATH)
    priorities = [r.priority for r in rules]
    assert priorities == sorted(priorities, reverse=True)
