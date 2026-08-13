# -*- coding: utf-8 -*-
"""
audio_probe.py — 音频硬指标三合一检测（track-qa 技能）

判定阈值（M0 定稿 2026-07-28，对应评测 M2）：
  时长 duration_sec ∈ [75, 97]（引擎定档 95s 直出；ADR-0011 剪尾救活允许短至 75s，<75s=残品不交付）
  true peak < -1 dBTP（严格小于）
  响度 loudness_lufs ∈ [-15, -13]（即 -14±1）

用法：
  python audio_probe.py <audio.wav> [--json out.json]
退出码：0 = 三项全过；1 = 存在不合格项；2 = 环境/文件错误。
依赖：ffmpeg、ffprobe（PATH 中）、pyloudnorm、soundfile。
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DURATION_RANGE = (75.0, 97.0)  # [93,97]→[75,97]：ADR-0011 剪尾短曲可交付（2026-08-12 盘问拍板）
PEAK_LIMIT = -1.0          # 严格小于
LUFS_RANGE = (-15.0, -13.0)


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=60)
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe 失败: {r.stderr.strip()[:200]}")
    return float(json.loads(r.stdout)["format"]["duration"])


def probe_true_peak(path: Path) -> float:
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=300)
    # ffmpeg 汇总段形如 "Peak:       -6.0 dBFS"（多声道多行），取最大值
    peaks = re.findall(r"Peak:\s*(-?[\d.]+)\s*dB", r.stderr[-2000:])
    if not peaks:
        raise RuntimeError("ffmpeg ebur128 未返回 Peak")
    return max(float(x) for x in peaks)


def probe_loudness(path: Path) -> float:
    """BS.1770 多声道综合响度（与 ffmpeg ebur128 / 外部标准表口径一致）。
    2026-07-28 修订：不再先混单声道——旧口径对立体声会低报 ~3-4dB，
    导致响度归一永远对不齐（M1 e2e 实测交付 -18.2 实为 -14.0）。"""
    import soundfile as sf
    import pyloudnorm as pyln
    audio, sr = sf.read(str(path), always_2d=True)
    meter = pyln.Meter(sr)
    return float(meter.integrated_loudness(audio.astype("float64")))


def probe(path: Path) -> dict:
    dur = probe_duration(path)
    peak = probe_true_peak(path)
    lufs = probe_loudness(path)
    return {
        "audio_path": str(path),
        "duration_sec": round(dur, 1),
        "duration_pass": DURATION_RANGE[0] <= dur <= DURATION_RANGE[1],
        # 两位小数（2026-08-09 后端复审 #16：peak=-1.04 显示 -1.0 却判负，
        # 留痕视觉矛盾；判定仍用原值）
        "true_peak_dbtp": round(peak, 2),
        "peak_pass": peak < PEAK_LIMIT,
        "loudness_lufs": round(lufs, 2),
        "loudness_pass": LUFS_RANGE[0] <= lufs <= LUFS_RANGE[1],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="音频硬指标三合一检测")
    ap.add_argument("audio", help="音频文件路径")
    ap.add_argument("--json", help="结果写入的 JSON 路径（默认打印到 stdout）")
    args = ap.parse_args()

    path = Path(args.audio)
    if not path.exists():
        print(f"ERROR: 文件不存在 {path}", file=sys.stderr)
        return 2
    try:
        result = probe(path)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    result["overall_pass"] = (
        result["duration_pass"] and result["peak_pass"] and result["loudness_pass"]
    )
    out = json.dumps(result, ensure_ascii=False, indent=2)
    if args.json:
        Path(args.json).write_text(out, encoding="utf-8")
    print(out, flush=True)
    return 0 if result["overall_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
