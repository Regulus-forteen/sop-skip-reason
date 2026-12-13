# 验证报告

执行时间：2026-12-13
运行环境：Windows 11 / Python 3.13.13 / pytest 9.2.0 / SQLAlchemy 2.0.50 / PyYAML 6.0.3 / alembic 1.20.1

---

## 一、验收标准 1：种子数据正好 12 个编码、4 个类别，code 唯一且均为小写下划线格式

证据：`tests/test_skip_reason.py::test_seed_counts`、`test_seed_written_and_regex`、
`test_seed_idempotent`、`test_code_unique_constraint` 全部通过。

- 12 条编码，`{not_applicable, member_declined, prerequisite_missing, staff_shortage,
  venue_unavailable, budget_not_approved, duplicate_step, step_unclear, system_blocked,
  customer_request, time_conflict, other_with_text}`
- 4 个类别：`condition / resource / process / other`
- 每条 code 均匹配 `^[a-z][a-z_]*$`（应用层 `validate_code()` + 测试断言 + 迁移 CHECK 三重）
- code 唯一：DB 层 `UNIQUE`，重复插入抛 `IntegrityError`（有用例覆盖）
- 幂等：种子脚本连跑两次，第二次 `inserted=0 updated=12 total=12`

---

## 二、验收标准 2：脚本对 300 条虚构文本运行成功，输出 CSV 行数为 300，命中率不低于 70%

### 2.1 生成样本

```
$ python tools/gen_samples.py
wrote 300 rows -> data/skip_reason_samples.csv
```

### 2.2 归一化

```
$ python scripts/normalize_skip_reasons.py --in data/skip_reason_samples.csv \
      --out out/skip_reasons_normalized.csv --report out/skip_reasons_report.json
total=300 hit=253 fallback=47 hit_rate=84.33%
  other_with_text          47
  member_declined          24
  venue_unavailable        24
  budget_not_approved      23
  duplicate_step           23
  not_applicable           23
  prerequisite_missing     23
  staff_shortage           23
  step_unclear             23
  time_conflict            23
  customer_request         22
  system_blocked           22
```

- 输出 CSV 行数 **300**（等于输入行数，空行不跳过也不吞）
- 命中率 **84.33%**，高于 70% 门槛
- `by_code` 各计数之和 = 300，`by_category` 各计数之和 = 300（测试断言）

### 2.3 未命中分析

```
$ python tools/analyze_fallback.py --in out/skip_reasons_normalized.csv
total=300 fallback=47 rate=15.67%

可补规则的未命中样本 -> 建议 code:
  budget_not_approved      3
  prerequisite_missing     2
  duplicate_step           2
  step_unclear             2
  system_blocked           2
  staff_shortage           1
  venue_unavailable        1
  customer_request         1
  time_conflict            1
  not_applicable           1

完全无关联样本（应保持 other_with_text）: 31
```

47 条兜底 = **约 16 条口语变体**（规则待补，例如「人手不够」「钱没批下来」「电脑死机了」
「说明写得含糊」）+ **31 条与跳过原因完全无关的文本**（如「签到完成」「纪要已归档」）。
后者本就应留在 `other_with_text` 交给 AI 归类工单，不属于规则缺陷。

有意保留这部分未命中：真实历史文本里口语表达占比不低，命中率若接近 100% 反而说明样本是
照着规则写出来的，测不出问题。补规则建议已由 `tools/analyze_fallback.py` 输出。

---

## 三、验收标准 3：同一文本命中多条规则时按 priority 取最高，有单元测试覆盖

证据：`tests/test_skip_reason.py::test_priority_conflict`（三组参数化用例）通过。

| 输入文本 | 同时命中的规则 | 取到的结果 |
|---|---|---|
| 场地不可用，会员婉拒 | R-VU-001(80)、R-MD-001(90) | `member_declined` / R-MD-001 |
| 预算未批，时间冲突 | R-BN-001(95)、R-TC-001(70) | `budget_not_approved` / R-BN-001 |
| 系统故障，步骤说明不清 | R-SB-001(85)、R-SU-001(60) | `system_blocked` / R-SB-001 |

配套断言：
- `test_rules_sorted_deterministic`：规则列表排序键 `(-priority, rule_id)` 单调，保证同一文本结果确定。
- `test_all_rule_codes_declared`：所有规则引用的 code 都在 `codes:` 段声明，防止规则指向不存在的编码。
- `test_fallback_code_used`：无关文本落 `other_with_text` 且 `matched_rule_id` 为空。

---

## 四、完整测试输出

```
$ python -m pytest -v
============================= test session starts =============================
platform win32 -- Python 3.13.13, pytest-9.2.0, pluggy-1.7.0
rootdir: D:\...\ch3066
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.13.0, flet-0.86.4
collected 13 items

tests\test_skip_reason.py .............                                  [100%]

======================== 13 passed, 1 warning in 0.35s ========================
```

（唯一 warning 来自 anyio 插件的 pytest 10 弃用提示，与本单代码无关。）

---

## 五、已知边界

1. 迁移按 PostgreSQL 16 书写（`~` 正则、`true`、`now()`），本地 SQLite 测试改用
   `metadata.create_all()`，SQLite 不支持该 CHECK 语法 —— 格式校验在应用层与测试中仍然覆盖。
2. 接入客户项目时需把迁移的 `down_revision` 改为其当前 Alembic head，否则会把历史链切断。
3. `rules/skip_reason_rules.yaml` 的 `pattern` 用 Python `re` 语法，与迁移里的 POSIX 正则不是同一套，
   修改规则文件不影响已建好的表约束。
4. 300 条样本是生成的虚构文本，不代表客户真实数据分布；接入真实历史后建议重跑
   `analyze_fallback.py`，按实际未命中样本补规则，命中率预期还会变化。
