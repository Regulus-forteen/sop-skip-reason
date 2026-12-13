# -*- coding: utf-8 -*-
"""写入 sop_skip_reason 种子数据（幂等）。

用法:
    python -m seeds.sop_skip_reason_seed            # 写入 DATABASE_URL 指向的库
    python -m seeds.sop_skip_reason_seed --dsn sqlite:///./local.db

幂等语义：按 code upsert。已存在则更新 label / category / sort_order / is_active，
不会重复插入，也不会改动其他字段；连跑两次结果一致（12 行）。
"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml
from sqlalchemy import select

from app.db import build_engine, create_all, make_session_factory, session_scope
from app.models import SopSkipReason, validate_code

RULES_PATH = Path(__file__).resolve().parents[1] / "rules/skip_reason_rules.yaml"


def load_code_rows(path: Path = RULES_PATH) -> list[dict]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    codes = raw.get("codes") or []
    if not codes:
        raise SystemExit(f"{path} 未定义 codes")
    seen: set[str] = set()
    for row in codes:
        code = validate_code(row["code"])
        if code in seen:
            raise SystemExit(f"重复的 code: {code}")
        seen.add(code)
    return codes


def seed(session, rows: list[dict]) -> dict:
    """按 code upsert，返回 {inserted, updated, total}。"""
    inserted = updated = 0
    for row in rows:
        existing = session.execute(
            select(SopSkipReason).where(SopSkipReason.code == row["code"])
        ).scalar_one_or_none()
        if existing is None:
            session.add(
                SopSkipReason(
                    code=row["code"],
                    label=row["label"],
                    category=row["category"],
                    is_active=bool(row.get("is_active", True)),
                    sort_order=int(row.get("sort_order", 0)),
                )
            )
            inserted += 1
        else:
            existing.label = row["label"]
            existing.category = row["category"]
            existing.is_active = bool(row.get("is_active", True))
            existing.sort_order = int(row.get("sort_order", 0))
            updated += 1
    session.flush()
    total = session.execute(select(SopSkipReason)).scalars().all()
    return {"inserted": inserted, "updated": updated, "total": len(total)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="写入 SOP 跳过原因种子数据")
    parser.add_argument("--dsn", default=None, help="SQLAlchemy DSN，默认取 DATABASE_URL")
    parser.add_argument("--rules", type=Path, default=RULES_PATH)
    args = parser.parse_args(argv)

    engine = build_engine(args.dsn)
    create_all(engine)
    factory = make_session_factory(engine)
    rows = load_code_rows(args.rules)
    with session_scope(factory) as session:
        result = seed(session, rows)
    print(f"seeded: inserted={result['inserted']} updated={result['updated']} total={result['total']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
