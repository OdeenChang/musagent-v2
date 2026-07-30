# -*- coding: utf-8 -*-
"""
ending_fix.py — 尾奏手术工具（MusAgent v2.0，2026-07-30 用户验收首例）

治"戛然而止"：最后 rit_sec 秒时间拉伸 rit_factor 倍（rubberband，音高不变，
= 渐慢 ritardando），接缝合处交叉淡化防咔哒，结尾 fade_sec 秒渐弱。
随后必须接 loudness_fix 重新归一（增益被 fade 拉低）。

首例：09_漂浮梦境 s6141（钢琴质感不错但结尾硬切）→ rit 0.8333 + fade 3.5s
用户判"这版可以，09 定格"——后处理救活路径首胜，此类缺陷先手术后重抽。

用法：python ending_fix.py <in.wav> <out.wav> [--rit-sec 8] [--rit-factor 1.2]
      [--fade-sec 3.5] [--xfade 0.5] [--no-rit]
退出码：0=成功 2=错误。
"""
import argparse
import subprocess
import sys
from pathlib import Path

import soundfile as sf


def ending_fix(wav_in: str | Path, wav_out: str | Path,
               rit_sec: float = 8.0, rit_factor: float = 1.2,
               fade_sec: float = 3.5, xfade: float = 0.5,
               rit: bool = True) -> dict:
    y, sr = sf.read(str(wav_in), always_2d=True)
    total = len(y) / sr
    if rit:
        split = total - rit_sec
        tempo = 1.0 / rit_factor
        # rubberband 后尾长 = rit_sec * rit_factor；acrossfade 重叠 xfade 秒
        tail_new = rit_sec * rit_factor
        out_dur = split + tail_new - xfade
        fc = (f"[0:a]atrim=0:{split},asetpts=PTS-STARTPTS[a];"
              f"[0:a]atrim={split}:{total},asetpts=PTS-STARTPTS,"
              f"rubberband=tempo={tempo:.4f}[b];"
              f"[a][b]acrossfade=d={xfade}:c1=tri:c2=tri,"
              f"afade=t=out:st={out_dur - fade_sec:.2f}:d={fade_sec}")
    else:
        out_dur = total
        fc = f"afade=t=out:st={total - fade_sec:.2f}:d={fade_sec}"
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-i", str(wav_in), "-filter_complex", fc, str(wav_out)],
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr[-500:]}")
    return {"fixed_path": str(wav_out), "duration_sec": round(out_dur, 2),
            "rit": rit, "rit_sec": rit_sec, "rit_factor": rit_factor,
            "fade_sec": fade_sec}


def main() -> int:
    ap = argparse.ArgumentParser(description="尾奏手术：渐慢+渐弱（治戛然而止）")
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--rit-sec", type=float, default=8.0, help="渐慢区间（结尾倒数秒数）")
    ap.add_argument("--rit-factor", type=float, default=1.2, help="拉伸倍率（1.2=慢 20%）")
    ap.add_argument("--fade-sec", type=float, default=3.5, help="渐弱时长")
    ap.add_argument("--xfade", type=float, default=0.5, help="接缝合处交叉淡化")
    ap.add_argument("--no-rit", action="store_true", help="只做渐弱不做渐慢")
    args = ap.parse_args()
    try:
        r = ending_fix(args.input, args.output, rit_sec=args.rit_sec,
                       rit_factor=args.rit_factor, fade_sec=args.fade_sec,
                       xfade=args.xfade, rit=not args.no_rit)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(f"OK: {r['fixed_path']}（{r['duration_sec']}s，"
          f"rit={r['rit']} fade={r['fade_sec']}s）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
