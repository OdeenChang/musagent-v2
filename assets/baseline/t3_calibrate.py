#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3 基线校准：读取 t3-results.json，计算 σ、M3 通过线，输出报告用 Markdown 行。

用法：python3 t3_calibrate.py [t3-results.json 路径]
默认读取同目录 t3-results.json。阈值判定规则留痕见 docs/evaluation.md 评测纪律。
"""
import json
import math
import sys
from pathlib import Path

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("t3-results.json")
data = json.loads(src.read_text(encoding="utf-8"))
items = [data[k] for k in sorted(data, key=int)]

targets = [it["clap_target"] for it in items]
antis = [it["clap_anti"] for it in items]
n = len(items)
mean = sum(targets) / n
var = sum((x - mean) ** 2 for x in targets) / (n - 1)  # 样本标准差 ddof=1
sigma = math.sqrt(var)
m3_line = mean + sigma

passed = [it for it in items if it["clap_ok"]]
clipped = [it for it in items if it["clipped"]]
neg = [it for it in items if it["clap_target"] < 0]
lufs = [it["loudness_lufs"] for it in items]
peaks = [it["true_peak_dbtp"] for it in items]

print("== 全局 ==")
print(f"n={n} mean={mean:.4f} sigma(ddof=1)={sigma:.4f} M3线=mean+1σ={m3_line:.4f}")
print(f"判别OK={len(passed)}/{n} 目标负分={len(neg)}/{n} 削波={len(clipped)}/{n}")
print(f"CLAP target 范围 {min(targets):.4f} ~ {max(targets):.4f}")
print(f"响度范围 {min(lufs):.1f} ~ {max(lufs):.1f} LUFS | 峰值范围 {min(peaks):.1f} ~ {max(peaks):.1f} dBTP")
print(f"anti 均值={sum(antis)/n:.4f} | anti>target 条数={sum(1 for a,t in zip(antis,targets) if a>=t)}")

print("\n== 分风格 ==")
styles = {}
for it in items:
    styles.setdefault(it["style"], []).append(it)
for s, group in styles.items():
    t = [g["clap_target"] for g in group]
    m = sum(t) / len(t)
    ok = sum(1 for g in group if g["clap_ok"])
    cl = sum(1 for g in group if g["clipped"])
    print(f"{s}: 判别 {ok}/{len(group)} 均值 {m:.4f} 削波 {cl}/{len(group)}")

print("\n== 报告数据表 Markdown 行 ==")
print("| # | 风格 | 场景 | 时长(s) | 峰值(dBTP) | 削波? | 响度(LUFS) | CLAP 目标 | CLAP 无关 | 判别 OK | 备注 |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for i, it in enumerate(items, 1):
    note = ""
    if not it["clap_ok"] and it["clap_anti"] >= it["clap_target"] and it["clap_target"] > 0.2:
        note = "anti 失效（见归因 4）"
    elif it["clap_target"] < 0:
        note = "目标负分"
    row = (
        f"| {i} | {it['style']} | {it['scene']} | {it['duration_s']:.1f} "
        f"| {it['true_peak_dbtp']:.1f} | {'是' if it['clipped'] else '否'} "
        f"| {it['loudness_lufs']:.1f} | {it['clap_target']:.4f} | {it['clap_anti']:.4f} "
        f"| {'✅' if it['clap_ok'] else '❌'} | {note} |"
    )
    print(row)
