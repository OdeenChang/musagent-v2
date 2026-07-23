#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tempo_check.py — 分段节奏一致性客观检测（断点"节奏不统一"的量化代理）

方法（诚实边界：librosa 节拍跟踪对生成音频是估计值，±2-3 BPM 误差常见；
结果用于相对比较——段间 BPM 方差 vs 统一后是否收敛，绝对值以人评为准）：
- 对每个 seg_*.wav（或单个整曲 wav 按 stitch_report 切段）做 onset + beat_track 估计 BPM；
- 输出逐段 BPM、均值、极差、标准差；节奏漂移大的段对即"切歌感"来源。

用法：python3 tempo_check.py <分段目录|wav目录> [--json out.json] [--target-bpm 105]
"""
import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description="分段 BPM 一致性检测")
    ap.add_argument("src", type=Path, help="含 seg_*.wav 的目录")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--target-bpm", type=float, default=None, help="目标 BPM（算拉伸比）")
    args = ap.parse_args()

    files = sorted(args.src.glob("seg_*.wav")) or sorted(args.src.glob("*.wav"))
    if not files:
        print(f"ERROR: {args.src} 下无 wav", file=sys.stderr)
        return 2

    import librosa
    import numpy as np

    rows = []
    for f in files:
        y, sr = librosa.load(str(f), sr=32000, mono=True)
        tempo = librosa.beat.beat_track(y=y, sr=sr, units="time")[0]
        bpm = float(np.atleast_1d(tempo)[0])
        rows.append({"seg": f.name, "sec": round(len(y) / sr, 1), "bpm": round(bpm, 1)})

    bpms = [r["bpm"] for r in rows]
    stats = {"mean": round(float(np.mean(bpms)), 1),
             "min": min(bpms), "max": max(bpms),
             "range": round(max(bpms) - min(bpms), 1),
             "std": round(float(np.std(bpms, ddof=1)), 2) if len(bpms) > 1 else 0.0}
    if args.target_bpm:
        for r in rows:
            r["stretch_ratio_to_target"] = round(args.target_bpm / r["bpm"], 4)
        stats["target_bpm"] = args.target_bpm
    out = {"src": str(args.src), "method": "librosa beat_track（估计值，相对比较用）",
           "segments": rows, "stats": stats}

    print("| 段 | 时长 | 估计 BPM |" + (" 拉伸比→目标 |" if args.target_bpm else ""))
    print("|---|---|---|" + ("---|" if args.target_bpm else ""))
    for r in rows:
        line = f"| {r['seg']} | {r['sec']}s | {r['bpm']} |"
        if args.target_bpm:
            line += f" {r['stretch_ratio_to_target']} |"
        print(line)
    print(f"\nBPM 均值 {stats['mean']}，极差 {stats['range']}，σ {stats['std']}")
    if args.json:
        args.json.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"→ {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
