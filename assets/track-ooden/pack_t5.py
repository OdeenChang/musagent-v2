# -*- coding: utf-8 -*-
"""
pack_t5.py — B 机 T5 回传一键打包（整曲实测收工命令）

收集 outputs/<brief_id>/ 下的整曲产物到一个 zip，避免多渠道遗漏：
  1. stitch_report.json（段计划/种子/耗时/复检，必含）
  2. qa_report.json（track-qa 闭环结果，必含；verdict=fail 也照传）
  3. full_track.wav（loudnorm 后整曲；若不存在则收 full_track_raw.wav）
  4. 终端日志（outdir 内 *.log / *.txt，如有）
  5. --segments 时追加 8 个分段 wav 与 full_track_raw.wav

用法：
  python pack_t5.py --outdir outputs/brief-20260721-oden
退出码：0 正常；2 关键文件缺失。
"""
import argparse
import sys
import time
import zipfile
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REQUIRED = ["stitch_report.json", "qa_report.json"]


def main() -> int:
    ap = argparse.ArgumentParser(description="B 机 T5 回传一键打包")
    ap.add_argument("--outdir", type=Path, required=True, help="整曲产物目录 outputs/<brief_id>")
    ap.add_argument("--segments", action="store_true", help="追加 8 个分段 wav 与裸拼 raw 版")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    outdir = args.outdir
    if not outdir.is_dir():
        print(f"ERROR: 目录不存在 {outdir}", file=sys.stderr)
        return 2

    missing = [n for n in REQUIRED if not (outdir / n).exists()]
    if missing:
        print(f"ERROR: 缺关键文件 {missing}（先跑 run_fulltrack.py 与 run_qa.py）", file=sys.stderr)
        return 2

    files = [outdir / n for n in REQUIRED]
    final = outdir / "full_track.wav"
    raw = outdir / "full_track_raw.wav"
    if final.exists():
        files.append(final)
    elif raw.exists():
        files.append(raw)
        print("注意：full_track.wav 不存在（loudnorm 失败），改收裸拼版", flush=True)
    else:
        print("ERROR: 整曲 wav 缺失", file=sys.stderr)
        return 2

    loudfix = sorted(outdir.glob("*_loudfix.wav"))
    for f in loudfix:  # run_qa 的响度补救版（QA 实际打分的候选，必收）
        if f not in files:
            files.append(f)
    files += sorted(outdir.glob("*.log")) + sorted(outdir.glob("*.txt"))
    if args.segments:
        files += sorted(outdir.glob("seg_*.wav"))
        if raw.exists() and raw not in files:
            files.append(raw)

    out = args.out or outdir.parent / f"t5_handoff_{time.strftime('%Y%m%d_%H%M')}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.name)
            print(f"  + {f.name} ({f.stat().st_size // 1024} KB)", flush=True)

    print(f"\n打包完成 → {out}（{out.stat().st_size // 1024 // 1024} MB）", flush=True)
    print("把这个 zip 发给 A 机（经 xuxuyang）即完成 T5 回传。", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
