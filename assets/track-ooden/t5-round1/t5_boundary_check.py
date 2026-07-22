#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T5 拼接断点客观分析：等功率交叉淡化边界的能量连续性 + 爆音检测。

方法（诚实边界：这是能量/采样级代理指标，和声与音色断点仍需人评试听）：
- 对 full_track_raw.wav（32kHz mono int16）计算 50ms 窗 RMS；
- 每个拼接边界（stitch_report 段实际时长 - 累计 2s 淡化）检查：
  a) 能量跳变：边界前 0.5s 与后 0.5s 的 RMS 差（dB）；
  b) 爆音：淡化区内采样突跳（|x[n]-x[n-1]| > 0.5 满幅视为 click）。
用法：python3 t5_boundary_check.py <full_track_raw.wav> <stitch_report.json>
"""
import json
import math
import sys
import wave

import numpy as np

wav_path, rep_path = sys.argv[1], sys.argv[2]
rep = json.load(open(rep_path, encoding="utf-8"))

with wave.open(wav_path, "rb") as w:
    sr = w.getframerate()
    n = w.getnframes()
    pcm = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64) / 32768.0

xf = 2.0  # crossfade 秒
actual = [s["actual_sec"] for s in rep["segments"]]
names = [s["section"] for s in rep["segments"]]

# 边界中心时刻：第 i 个接缝（1-based）中心 = sum(actual[:i]) - i*xf
bounds = [sum(actual[:i]) - i * xf for i in range(1, len(actual))]

win = int(0.05 * sr)


def rms_db(a):
    if len(a) == 0:
        return -99.0
    r = math.sqrt(float(np.mean(a * a)) + 1e-12)
    return 20 * math.log10(r + 1e-9)


print(f"整曲 {len(pcm)/sr:.1f}s sr={sr} | 接缝 {len(bounds)} 个 | 总 RMS {rms_db(pcm):.1f} dBFS")
print("| 接缝 | 位置 | 前0.5s RMS | 后0.5s RMS | 能量跳变 | 爆音 | 判定 |")
print("|---|---|---|---|---|---|---|")
rows = []
for i, t in enumerate(bounds):
    c = int(t * sr)
    pre = pcm[c - int(1.5 * sr):c - int(0.5 * sr)]   # 淡化区前 0.5s
    post = pcm[c + int(0.5 * sr):c + int(1.5 * sr)]  # 淡化区后 0.5s
    xregion = pcm[c - int(xf / 2 * sr):c + int(xf / 2 * sr)]
    step = abs(rms_db(post) - rms_db(pre))
    clicks = int(np.sum(np.abs(np.diff(xregion)) > 0.5))
    verdict = "平滑" if step < 6 and clicks == 0 else ("可闻跳变" if step >= 6 else "有爆音")
    rows.append({"joint": f"{names[i]}→{names[i+1]}", "t_sec": round(t, 1),
                 "pre_db": round(rms_db(pre), 1), "post_db": round(rms_db(post), 1),
                 "step_db": round(step, 1), "clicks": clicks, "verdict": verdict})
    print(f"| {names[i]}→{names[i+1]} | {t:.1f}s | {rms_db(pre):.1f} | {rms_db(post):.1f} "
          f"| {step:.1f} dB | {clicks} | {verdict} |")

out = {"wav": wav_path, "method": "50ms RMS 能量跳变 + 淡化区采样突跳（客观代理，和声/音色断点需人评）",
       "joints": rows}
json_path = rep_path.replace("stitch_report.json", "boundary_check.json")
with open(json_path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(f"\n→ {json_path}")
