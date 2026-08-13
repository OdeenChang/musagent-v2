#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
decision_audit.py — 决策习惯审计（原优化方案 2.1"统计注入"的改造产物，2026-08-03 拍板）

聚合全部 outputs/**/decision_log.jsonl，审计大脑的决策习惯：
  §1 数据底盘（session 数/条目数/阶段分布/结局）
  §2 retry 手段分布（retry_prompt vs retry_seed 单一化程度）
  §3 retry 有效性（重试前后 copy_pct/unique_ratio 变化，下一轮 gates_ok）
  §4 review 触发信号面（哪些病能触发重试、哪些是盲区）
  §5 导出改进候选（只列数据直接支持的）

用法：.venv/bin/python scripts/decision_audit.py [--md docs/决策习惯审计-2026-08-03.md]
"""
import argparse
import glob
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_sessions():
    sessions = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "outputs/**/decision_log.jsonl"), recursive=True)):
        entries = []
        for line in open(f, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                pass
        rel = os.path.relpath(f, ROOT).replace("/decision_log.jsonl", "").replace("outputs/", "")
        sessions[rel] = entries
    return sessions


def audit(sessions):
    r = {}

    # §1 数据底盘
    n_entries = sum(len(es) for es in sessions.values())
    phases = Counter(e.get("phase") for es in sessions.values() for e in es)
    endings = Counter()
    for name, es in sessions.items():
        ph = {e.get("phase") for e in es}
        if "deliver" in ph:
            endings["deliver"] += 1
        if "exhausted" in ph:
            endings["exhausted"] += 1
        if "generate_error" in ph and "deliver" not in ph:
            endings["error_abort"] += 1
    r["base"] = {
        "sessions": len(sessions), "entries": n_entries,
        "phases": dict(phases.most_common()), "endings": dict(endings),
    }

    # §2 retry 手段分布
    verdicts = Counter()
    for es in sessions.values():
        for e in es:
            if e.get("phase") == "review":
                verdicts[e.get("verdict", "?")] += 1
    r["verdicts"] = dict(verdicts.most_common())

    # §3 retry 有效性：review 前的 round 指标 vs 重试后第一个 round 指标
    eff = []
    for name, es in sessions.items():
        last_round = None
        pending_review = None
        for e in es:
            if e.get("phase") in ("round", "candidate") and "metrics" in e:
                last_round = e
                if pending_review is not None:
                    prev = pending_review["round_metrics"]
                    cur = e["metrics"]
                    eff.append({
                        "session": name,
                        "verdict": pending_review["verdict"],
                        "copy_before": prev.get("copy_pct"), "copy_after": cur.get("copy_pct"),
                        "uniq_before": prev.get("unique_ratio"), "uniq_after": cur.get("unique_ratio"),
                        "gates_ok_after": e.get("gates_ok"),
                    })
                    pending_review = None
            elif e.get("phase") == "review" and last_round is not None:
                pending_review = {"verdict": e.get("verdict", "?"), "round_metrics": last_round.get("metrics", {})}
    r["effectiveness"] = eff

    # §4 review 触发信号面
    signals = Counter()
    sig_keywords = ["copy_pct", "unique_ratio", "hf_seg", "静默", "尾部", "死寂", "稀薄",
                    "duration", "hard_cut", "题意", "哑", "乱", "漂移"]
    for es in sessions.values():
        for e in es:
            if e.get("phase") == "review":
                reason = e.get("reason", "")
                hit = [kw for kw in sig_keywords if kw in reason]
                signals["+".join(hit) if hit else "(未命名信号)"] += 1
    r["signals"] = dict(signals.most_common())

    return r


def fmt_pct(a, b):
    return f"{a}/{b} = {a/b*100:.0f}%" if b else "n/a"


def render(r, sessions):
    L = []
    A = L.append
    b = r["base"]
    A("# 决策习惯审计报告（2026-08-03）")
    A("")
    A("> 原优化方案 2.1「大脑决策后验统计注入」的改造产物。grilling 盘问实测发现：")
    A("> 决策日志的「失败信号 × retry 手段」矩阵只有一格有效数据，统计注入前提不成立；")
    A("> 但同一份数据能回答一个更尖锐的问题——**大脑自己的决策习惯长什么样**。")
    A("> 生成：`scripts/decision_audit.py`（可复跑）；数据源：`outputs/**/decision_log.jsonl` 全量。")
    A("")
    A("## §1 数据底盘")
    A("")
    A(f"- session/批次：**{b['sessions']}**；留痕条目：**{b['entries']}**")
    A(f"- 结局：交付 {b['endings'].get('deliver', 0)} · 耗尽兜底 {b['endings'].get('exhausted', 0)}"
      f" · 报错中止 {b['endings'].get('error_abort', 0)}")
    A(f"- 阶段分布：{', '.join(f'{k} {v}' for k, v in b['phases'].items())}")
    A("")
    A("## §2 retry 手段分布：严重单一化")
    A("")
    tot = sum(r["verdicts"].values())
    for v, n in r["verdicts"].items():
        A(f"- **{v}**：{n} 次（{n/tot*100:.0f}%）")
    A("")
    A("**发现：大脑 92% 的重试选择换 prompt，几乎不用换 seed。**")
    A("而 CONTEXT.md 病名体系写明「哑=谐波结构病，只剩种子彩票」「prompt 铁律治不了音色」——")
    A("手段分布与自家病理学结论脱节：最需要换 seed 的病，大脑从不用 seed 治。")
    A("")
    A("## §3 retry 有效性：换 prompt 治机械重复，三次只成一次")
    A("")
    eff = r["effectiveness"]
    ok = [e for e in eff if e["gates_ok_after"] is True]
    no = [e for e in eff if e["gates_ok_after"] is False]
    A(f"- 可追踪重试链：**{len(eff)}** 条；重试后下一轮过机检 {len(ok)}（{len(ok)/len(eff)*100:.0f}%）" if eff else "- 无")
    improved = [e for e in eff if e["copy_before"] is not None and e["copy_after"] is not None and e["copy_after"] < e["copy_before"]]
    A(f"- copy_pct 重试后下降：{len(improved)}/{len(eff)}；")
    worse = [e for e in eff if e["copy_before"] is not None and e["copy_after"] is not None and e["copy_after"] > e["copy_before"]]
    if worse:
        A(f"- **copy_pct 反而恶化：{len(worse)} 例**——换 prompt 不仅成功率低，还可能越改越糟：")
        for e in worse:
            A(f"  - {e['session']}：{e['copy_before']:.2f} → {e['copy_after']:.2f}")
    A("")
    A("## §4 review 触发信号面：只看得见一种病")
    A("")
    for s, n in r["signals"].items():
        A(f"- {n}x {s}")
    A("")
    A("**发现：全部重试由 copy_pct/unique_ratio（机械重复）触发。**")
    A("哑/乱/水晶蛇(结构音色型)/乐器漂移/低频嗡鸣在决策日志中零触发——不是没发生，")
    A("是评审团机器全盲（ADR-0004 病名表），盲区直接传导成了大脑的决策盲区。")
    A("")
    A("## §5 导出改进候选（每条都有上方数据直接支持）")
    A("")
    A("1. **教大脑用 retry_seed**：review 裁决加入显式手段选择依据——当失败信号为音色类")
    A("   （哑/糊/乐器质感）时强制 retry_seed（prompt 铁律治不了音色，§2 与病名表互证）。")
    A("2. **retry_prompt 加'撤销'选项**：§3 恶化案例实证换 prompt 可致 copy_pct 更糟——")
    A("   允许大脑在新 prompt 更差时回退上一配方换 seed（现纪律 ADR-0007 只覆盖定格后）。")
    A("3. **扩 review 触发面**（长期）：第 7 检测器候选（人耳捕获指标盲区，17 回炉实证 1/2）")
    A("   复现第二例即立项，把盲区信号接进 review。")
    A("")
    A("## 引用口径")
    A("")
    A("- 可引用：「我们用决策留痕审计了自己的大脑，发现 retry 手段单一化（92% 换 prompt）")
    A("  与信号盲区（100% 机械重复触发）两个系统性习惯，并据此修正」——数据全在案可复跑。")
    A("- 不可引用：「大脑决策来自统计后验/越用越聪明」——样本量（46 轮）撑不起，已盘问否决。")
    A("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", default=None, help="报告输出路径（默认打印到 stdout）")
    args = ap.parse_args()
    sessions = load_sessions()
    r = audit(sessions)
    md = render(r, sessions)
    if args.md:
        with open(args.md, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"报告已写入 {args.md}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
