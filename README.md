# sop_skip_reason 编码表与历史文本归一化

本单交付 SOP 步骤「跳过原因」的编码表（12 条 / 4 类）、Alembic 迁移与种子数据、关键词规则（YAML）、
归一化脚本 `normalize_skip_reasons.py`，以及 300 条虚构测试文本与命中率报告。

## 目录结构

```
ch3066/
├─ alembic/versions/20261213_0001_sop_skip_reason.py   建表 + 约束（PostgreSQL）
├─ app/
│  ├─ models.py        SopSkipReason 模型、code 格式校验
│  └─ db.py            engine / session 工厂（SQLite 本地，PG 生产）
├─ seeds/
│  └─ sop_skip_reason_seed.py   12 条种子，按 code 幂等 upsert
├─ rules/
│  └─ skip_reason_rules.yaml    编码表 + 关键词规则（rule_id / pattern / code / priority）
├─ scripts/
│  └─ normalize_skip_reasons.py 历史自由文本 -> 编码映射，输出 CSV + report.json
├─ tools/
│  ├─ gen_samples.py        生成 300 条虚构测试文本（固定 seed，可复现）
│  └─ analyze_fallback.py   统计未命中分布，给补规则建议
├─ data/skip_reason_samples.csv  300 条虚构样本
├─ tests/                  pytest 用例（13 条）
├─ out/                    归一化产物（CSV + report.json）
├─ pytest.ini
├─ requirements.txt
├─ README.md
└─ REPORT.md               真实运行结果

```

## 运行方法

```bash
pip install -r requirements.txt

# 1. 生成 300 条虚构测试文本
python tools/gen_samples.py

# 2. 归一化
python scripts/normalize_skip_reasons.py \
    --in data/skip_reason_samples.csv \
    --out out/skip_reasons_normalized.csv \
    --report out/skip_reasons_report.json

# 3. 未命中分析（可选）
python tools/analyze_fallback.py --in out/skip_reasons_normalized.csv

# 4. 测试
python -m pytest -v
```

写入数据库：

```bash
# 生产：交给客户项目的 Alembic 环境
# 把 alembic/versions/20261213_0001_sop_skip_reason.py 放入客户 alembic/versions/，
# 把 down_revision 改成客户当前 head，然后 alembic upgrade head

# 本地验证（SQLite，用 create_all 建表）
python -m seeds.sop_skip_reason_seed --dsn sqlite:///./local.db
```

## 编码表（12 条 / 4 类）

| category | code | label |
|---|---|---|
| condition | not_applicable | 本次不适用 |
| condition | member_declined | 会员婉拒 |
| condition | prerequisite_missing | 前置条件缺失 |
| resource | staff_shortage | 人手不足 |
| resource | venue_unavailable | 场地不可用 |
| resource | budget_not_approved | 预算未批 |
| process | duplicate_step | 与其他步骤重复 |
| process | step_unclear | 步骤说明不清 |
| process | system_blocked | 系统故障 |
| other | customer_request | 应会员要求 |
| other | time_conflict | 时间冲突 |
| other | other_with_text | 其他需填写说明 |

单一数据源：编码表写在 `rules/skip_reason_rules.yaml` 的 `codes:` 段，种子脚本从那里读，
避免代码与迁移各写一份。

## 规则与优先级

- 规则字段：`rule_id` / `pattern`（正则，对 `skip_reason_text` 做 `search`）/ `code` / `priority`。
- 匹配顺序：`priority` 降序，同 `priority` 按 `rule_id` 升序，命中即停 —— 保证同一文本每次结果一致。
- 未命中任何规则 -> `other_with_text`，`matched_rule_id` 留空，交由后续 AI 归类工单处理。
- 当前优先级设计（数字越大越优先）：

| priority | code |
|---|---|
| 95 | budget_not_approved |
| 90 | member_declined |
| 85 | system_blocked |
| 80 | venue_unavailable |
| 75 | staff_shortage |
| 72 | prerequisite_missing |
| 70 | time_conflict |
| 60 | step_unclear |
| 55 | duplicate_step |
| 50 | customer_request |
| 40 | not_applicable |
| 20 | other_with_text |

冲突示例：`"预算未批，时间冲突"` -> `budget_not_approved`（95 > 70）；
`"场地不可用，会员婉拒"` -> `member_declined`（90 > 80）。

## 输出格式

`skip_reasons_normalized.csv`（UTF-8 with BOM，Excel 可直接打开，固定四列）：

| step_run_id | raw_text | mapped_code | matched_rule_id |
|---|---|---|---|
| SR-0001 | 预算未批，已与会员确认 | budget_not_approved | R-BN-001 |

`skip_reasons_report.json`：

```json
{
  "rule_policy_version": "sop-skip-normalize-v1",
  "rule_count": 29,
  "total": 300,
  "hit": 253,
  "fallback": 47,
  "hit_rate": 0.8433,
  "by_code": {"...": 0},
  "by_category": {"...": 0},
  "missed_samples": []
}
```

## 与项目其他工单的对接点

- **SOP 引擎（S3-SOP）**：只读 `sop_skip_reason` 的 `code` 与 `label`，用 `is_active` 过滤可选原因，
  用 `sort_order` 排序下拉框；不读历史自由文本。
- **AI 归类工单**：消费 `mapped_code = other_with_text` 的行，把 `raw_text` 归到 11 个具体编码之一，
  归好的样本回灌到 `rules/skip_reason_rules.yaml` 提升命中率。
- **报表/驾驶舱**：按 `by_category` 四个维度（condition / resource / process / other）做跳过原因分布。
- 依赖缺失时：本单所有产物不依赖其他工单，SOP 引擎未就绪也可独立运行与验收。

## 数据与保密

`data/skip_reason_samples.csv` 全部由 `tools/gen_samples.py` 用固定随机种子拼出，
与任何真实会员、企业、订单无关；交付物中不含客户名称。
