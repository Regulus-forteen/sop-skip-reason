# -*- coding: utf-8 -*-
"""生成 300 条虚构的 SOP 跳过原因测试文本。

不做真实数据导入：全部文本由随机模板拼出，与任何真实会员、企业、订单无关。
分布：250 条规则易命中 + 20 条口语变体（部分会漏，用于检验兜底）+ 30 条与跳过原因无关。

用法:
    python tools/gen_samples.py --out data/skip_reason_samples.csv --seed 42
"""
from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

EASY: dict[str, list[str]] = {
    "not_applicable": ["本次不适用", "条件不满足", "本阶段不涉及", "不涉及本单"],
    "member_declined": ["会员婉拒", "客户婉拒了", "会员明确拒绝", "会员不同意", "会员不愿参加"],
    "prerequisite_missing": ["前置条件缺失", "资料未齐", "资质未交", "材料未提供", "前置条件未满足"],
    "staff_shortage": ["人手不足", "人员不足", "人力不足", "没人跟进", "排不出人"],
    "venue_unavailable": ["场地不可用", "会议室被占", "场地被占用", "场地维修", "场地未交付"],
    "budget_not_approved": ["预算未批", "预算没批", "超预算", "预算不足", "费用未批"],
    "duplicate_step": ["与其他步骤重复", "重复步骤", "和上一步重复", "已包含在其他步骤"],
    "step_unclear": ["步骤说明不清", "描述不清", "口径不明确", "看不懂步骤"],
    "system_blocked": ["系统故障", "系统异常", "页面打不开", "登录不上", "接口超时"],
    "customer_request": ["应会员要求", "按客户要求", "会员要求改期", "客户要求改为"],
    "time_conflict": ["时间冲突", "档期冲突", "时间重叠", "排期撞了"],
}

SUFFIX = ["，已与会员确认", "，下期再排", "，记录在案", "，已同步运营", "，等待补充",
          "，暂无影响", "，待复盘", "，已上报", "，内部协调中", "，改到下月"]

# 口语变体：规则里没有对应说法，用于检验兜底与后续 AI 归类工单
VARIANTS = [
    "人手不够，实在忙不过来",
    "会员那边拒绝了这次安排",
    "场地另有他用，先跳过",
    "经费还没落实，暂时做不了",
    "说明写得含糊，看不懂",
    "电脑死机了，没跑完",
    "和前面那一步重叠了",
    "时间上错不开",
    "材料还在路上，没到",
    "这个环节暂时搁置",
    "会员说等下个月再说",
    "场地临时被别的活动占了",
    "预算那边还在走流程",
    "操作说明没写清楚",
    "系统一直转圈",
    "上次做过了，这次不用",
    "时间安排不开",
    "会员不配合提供资料",
    "条件还差一点，先不启动",
    "钱没批下来",
]

UNRELATED = [
    "已按流程完成签到，会员到场 12 人",
    "本次记录已归档，附现场照片 3 张",
    "会员反馈现场布置满意",
    "工单已流转至运营组确认",
    "会后整理纪要并发送给参会人",
    "签到表已扫描存档",
    "物料清点无误，归还仓库",
    "本期活动参与人数较上期增加",
    "已完成现场设备检查",
    "会员企业新增两家，资料待录入",
    "现场拍照留存，已上传附件",
    "签到二维码运行正常",
    "流程按既定节奏推进",
    "已完成满意度问卷回收 20 份",
    "本周共处理工单 37 条",
    "现场秩序良好，无异常",
    "已完成场地布置复核",
    "记录已同步至知识库",
    "会员企业联系人信息已更新",
    "签到数据已导出并核对",
    "现场物料按清单发放完毕",
    "本期纪要已上传共享盘",
    "活动照片已整理成册",
    "参会名单与报名表一致",
    "已完成设备归还登记",
    "流程节点均有留痕",
    "问卷结果已汇总成表",
    "现场签到用时 15 分钟",
    "工单处理时长符合预期",
    "资料已按分类归档",
]


def build_rows(seed: int = 42) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    rows: list[str] = []

    codes = list(EASY)
    target_easy = 250
    per_code = target_easy // len(codes)
    remainder = target_easy - per_code * len(codes)

    for idx, code in enumerate(codes):
        count = per_code + (1 if idx < remainder else 0)
        phrases = EASY[code]
        for i in range(count):
            phrase = phrases[i % len(phrases)]
            suffix = SUFFIX[(i + idx) % len(SUFFIX)]
            rows.append(phrase + suffix)

    rows.extend(VARIANTS)
    rows.extend(UNRELATED)

    rng.shuffle(rows)
    return [(f"SR-{i + 1:04d}", text) for i, text in enumerate(rows)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成虚构测试样本")
    parser.add_argument("--out", type=Path,
                        default=Path(__file__).resolve().parents[1] / "data/skip_reason_samples.csv")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    rows = build_rows(args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["step_run_id", "skip_reason_text"])
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
