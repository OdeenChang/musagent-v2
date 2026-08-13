# -*- coding: utf-8 -*-
"""
tail_trim.py — 尾寂剪尾工具（ADR-0011，2026-08-12 盘问拍板）

治"尾部死寂"：自死寂缝起点前 buffer_sec 秒缓冲处截断（缓冲防渐弱弱尾
被误剪——慢钢琴弱尾音量可跌破静默缝阈值），末尾 fade_sec 秒渐弱防咔哒。

与 ending_fix 分工：戛然而止→ending_fix 渐慢缝合（ADR-0005）；尾部死寂→
本工具。ending_fix 治不了死寂——拉伸静音只得更长静音（2026-08-12 实证：
15.3s→15.9s、8.6s→9.45s 越治越糟）。

用法：python tail_trim.py <in.wav> <out.wav> --gap-start 79.7 [--buffer 2.5] [--fade 2.0] [--min-sec 75]
退出码：0=成功 2=错误 3=剪完不足 min-sec 下限（残品不交付，调用方放弃剪尾）。
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf


def tail_trim(wav_in: str | Path, wav_out: str | Path,
              gap_start_sec: float, buffer_sec: float = 2.5,
              fade_sec: float = 2.0, min_sec: float = 75.0) -> dict:
    """截断到死寂缝起点前 buffer_sec 处。返回留痕 dict（可进 decision_log）。"""
    if gap_start_sec <= 0:
        raise ValueError(f"gap_start_sec 必须为正：{gap_start_sec}")
    y, sr = sf.read(str(wav_in), always_2d=True)
    total = len(y) / sr
    cut_sec = gap_start_sec - buffer_sec
    if cut_sec <= 0:
        raise ValueError(f"缓冲后剪点非正（gap_start={gap_start_sec}s），不剪")
    if cut_sec < min_sec:
        raise _UnderFloor(cut_sec, min_sec)  # 退出码 3 由 CLI 层映射
    cut_frame = min(int(round(cut_sec * sr)), len(y))
    out = y[:cut_frame].copy()
    # 末尾渐弱（余弦淡出，比线性更贴自然衰减）：防截断咔哒
    fade_n = min(int(round(fade_sec * sr)), len(out))
    if fade_n > 0:
        ramp = np.cos(np.linspace(0, np.pi / 2, fade_n)) ** 2
        out[-fade_n:] *= ramp[:, None]
    sf.write(str(wav_out), out, sr)
    return {"trimmed_path": str(wav_out),
            "trim_from_sec": round(total, 2),
            "trim_to_sec": round(cut_frame / sr, 2),
            "gap_start_sec": round(gap_start_sec, 2),
            "buffer_sec": buffer_sec}


class _UnderFloor(Exception):
    """剪完不足时长下限（ADR-0011：<75s=残品不交付）。"""
    def __init__(self, cut_sec: float, min_sec: float):
        super().__init__(f"剪完仅 {cut_sec:.1f}s < {min_sec:.0f}s 下限")
        self.cut_sec = cut_sec
        self.min_sec = min_sec


def main() -> int:
    ap = argparse.ArgumentParser(description="尾寂剪尾（ADR-0011）")
    ap.add_argument("wav_in")
    ap.add_argument("wav_out")
    ap.add_argument("--gap-start", type=float, required=True)
    ap.add_argument("--buffer", type=float, default=2.5)
    ap.add_argument("--fade", type=float, default=2.0)
    ap.add_argument("--min-sec", type=float, default=75.0)
    a = ap.parse_args()
    try:
        info = tail_trim(a.wav_in, a.wav_out, a.gap_start,
                         buffer_sec=a.buffer, fade_sec=a.fade,
                         min_sec=a.min_sec)
    except _UnderFloor as e:
        print(json.dumps({"skip_reason": str(e), "cut_sec": round(e.cut_sec, 2)},
                         ensure_ascii=False), flush=True)
        return 3
    except Exception as e:  # noqa: BLE001
        print(f"tail_trim error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(info, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
