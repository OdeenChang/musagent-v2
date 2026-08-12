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

_RUBBERBAND_OK: bool | None = None


def _has_rubberband() -> bool:
    """探测 ffmpeg 是否含 rubberband filter（2026-08-09 审查实测：brew 与
    npm ffmpeg-static 系构建常缺 librubberband，rit 模式直接崩）。
    缺时降级 atempo（同样变速不变调，精度略逊于 rubberband，可接受）。"""
    global _RUBBERBAND_OK
    if _RUBBERBAND_OK is None:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=30)
        _RUBBERBAND_OK = "rubberband" in r.stdout
    return _RUBBERBAND_OK


def _atempo_chain(tempo: float) -> str:
    """atempo 单级限 [0.5, 2.0]（新版上限 100），超范围拆多级链（0.25→0.5,0.5）。"""
    parts = []
    t = tempo
    while t < 0.5:
        parts.append("atempo=0.5")
        t /= 0.5
    while t > 2.0:
        parts.append("atempo=2.0")
        t /= 2.0
    parts.append(f"atempo={t:.4f}")
    return ",".join(parts)


def ending_fix(wav_in: str | Path, wav_out: str | Path,
               rit_sec: float = 8.0, rit_factor: float = 1.2,
               fade_sec: float = 3.5, xfade: float = 0.5,
               rit: bool = True) -> dict:
    y, sr = sf.read(str(wav_in), always_2d=True)
    total = len(y) / sr
    # 参数校验（2026-08-09 后端复审：rit_factor=0 除零、<0 时拆链死循环挂死）
    if rit and rit_factor <= 0:
        raise ValueError(f"rit_factor 必须 > 0（收到 {rit_factor}）")
    if rit and rit_sec >= total:
        raise ValueError(f"rit_sec（{rit_sec}s）须短于全曲（{total:.1f}s）")
    if fade_sec >= total:
        raise ValueError(f"fade_sec（{fade_sec}s）须短于全曲（{total:.1f}s）")
    if rit:
        split = total - rit_sec
        tempo = 1.0 / rit_factor
        # rubberband 后尾长 = rit_sec * rit_factor；acrossfade 重叠 xfade 秒。
        # 无 rubberband 时降级 atempo（atempo 单级限 [0.5,100]，本场景 0.83 单级够用）
        stretch = (f"rubberband=tempo={tempo:.4f}" if _has_rubberband()
                   else _atempo_chain(tempo))
        tail_new = rit_sec * rit_factor
        out_dur = split + tail_new - xfade
        fc = (f"[0:a]atrim=0:{split},asetpts=PTS-STARTPTS[a];"
              f"[0:a]atrim={split}:{total},asetpts=PTS-STARTPTS,"
              f"{stretch}[b];"
              f"[a][b]acrossfade=d={xfade}:c1=tri:c2=tri,"
              f"afade=t=out:st={out_dur - fade_sec:.2f}:d={fade_sec}")
    else:
        out_dur = total
        fc = f"afade=t=out:st={total - fade_sec:.2f}:d={fade_sec}"
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-i", str(wav_in), "-filter_complex", fc, str(wav_out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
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
