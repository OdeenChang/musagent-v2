# -*- coding: utf-8 -*-
"""
structure_metrics.py — 结构指标 v1（MusAgent v2.0）

针对 v1 人评两大病灶的可计算度量：
1. 段间连续性（boundary discontinuity）
   v1 病灶："每隔 13~14 秒就有一次生硬的转换"
   方法：log-mel 帧间余弦距离 → 平滑 → 基于 MAD 的稳健 z 分数找硬切峰。
   产出：硬切次数、硬切时刻、最大跳变量、硬切间隔的周期性（CV）。
   缝合产物的指纹 = 硬切间隔高度周期化（CV 很小）。

2. 段内重复度（mechanical repetition）
   v1 病灶："13 秒内的音乐是纯粹的机械重复，没有渐变和复变"
   方法：chroma 自相似滞后分析。滞后范围限定 [4s, 30s]——短滞后（<4s）的
   高相似只是和声延续，无罪；长滞后高相似才是整段复制粘贴。
   产出：最坏长滞后相似度、复制粘贴帧占比、独有素材率（与 4s 外所有帧
   都不雷同的时间占比）。
   机械重复的指纹 = 在某个固定长滞后上长期保持极高相似度。
   校准（2026-07-28，calib-t3-all.json / calib-t5r3.json）：
   T3 30s 直出 copy% 范围 0.22~0.89，R3 三分钟缝合 0.67——30s 短曲
   高相似部分源于采样天然循环性，故本指标必须与时长联读，禁止单独当门。

用法：
    python structure_metrics.py song.wav
    python structure_metrics.py song.wav --json out.json
    python structure_metrics.py dir_of_wavs/ --json batch.json

注意：本指标是过程指标（入场券级别），不作终审。终审是盲听（立项书 §3）。
校准口径见 evaluation/README.md——用 v1 缝合产物（应得差分）与
T3 单次直出（参照组）标定阈值，禁止拍脑袋定阈值。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np


def _load(path: str, sr: int = 22050):
    import librosa
    y, sr = librosa.load(path, sr=sr, mono=True)
    return y, sr


def _robust_z(x: np.ndarray) -> np.ndarray:
    med = np.median(x)
    mad = np.median(np.abs(x - med)) + 1e-9
    return (x - med) / (1.4826 * mad)


def boundary_metrics(y, sr, hop: int = 512, smooth_sec: float = 0.5,
                     z_thresh: float = 6.0, min_dist_sec: float = 2.0) -> dict:
    """段间连续性：硬切检测。"""
    import librosa
    from scipy.signal import find_peaks

    S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128, hop_length=hop, power=2.0)
    X = librosa.power_to_db(S, ref=np.max)
    X = X / (np.linalg.norm(X, axis=0, keepdims=True) + 1e-9)
    # 相邻帧余弦距离
    d = 1.0 - np.sum(X[:, :-1] * X[:, 1:], axis=0)
    # 平滑，抑制单帧噪声
    win = max(1, int(round(smooth_sec * sr / hop)))
    kernel = np.ones(win) / win
    ds = np.convolve(d, kernel, mode="same")
    z = _robust_z(ds)
    fps = sr / hop
    peaks, props = find_peaks(z, height=z_thresh, distance=int(min_dist_sec * fps))
    cut_times = [round(float(p) / fps, 2) for p in peaks]

    out = {
        "hard_cut_count": int(len(peaks)),
        "hard_cut_times_sec": cut_times,
        "max_jump_z": round(float(z.max()), 2),
        "z_thresh": z_thresh,
    }
    if len(peaks) >= 3:
        intervals = np.diff(peaks) / fps
        cv = float(np.std(intervals) / (np.mean(intervals) + 1e-9))
        out["cut_interval_mean_sec"] = round(float(np.mean(intervals)), 2)
        out["cut_interval_cv"] = round(cv, 3)
        # 周期性硬切 = 缝合指纹。CV<0.25 判为"节拍器式硬切"
        out["periodic_cuts_flag"] = bool(cv < 0.25)
    else:
        out["cut_interval_mean_sec"] = None
        out["cut_interval_cv"] = None
        out["periodic_cuts_flag"] = False
    return out


def repetition_metrics(y, sr, hop: int = 2205, min_lag_sec: float = 4.0,
                       max_lag_sec: float = 30.0, copy_thresh: float = 0.95) -> dict:
    """段内重复度：chroma 自相似长滞后分析。hop≈100ms，够刻画和声级重复。"""
    import librosa

    C = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    C = C / (np.linalg.norm(C, axis=0, keepdims=True) + 1e-9)
    n = C.shape[1]
    fps = sr / hop
    min_lag = max(1, int(min_lag_sec * fps))
    max_lag = int(min(max_lag_sec * fps, n // 2))
    if max_lag <= min_lag:  # 曲太短，长滞后分析无意义
        return {"error": "track too short for long-lag analysis",
                "min_lag_sec": min_lag_sec}

    best = {"lag": 0, "median_sim": -1.0, "pct_copy": 0.0}
    lag_curve = {}
    width = n - min_lag  # 统一右对齐补齐到这个宽度
    sim_stack = []
    for lag in range(min_lag, max_lag + 1):
        sim = np.sum(C[:, :-lag] * C[:, lag:], axis=0)  # 每个起点的滞后相似度
        sim_stack.append(np.pad(sim, (0, width - len(sim)), constant_values=np.nan))
        med = float(np.median(sim))
        pct_copy = float(np.mean(sim > copy_thresh))
        lag_sec = lag / fps
        lag_curve[round(lag_sec, 1)] = round(med, 4)
        if med > best["median_sim"]:
            best = {"lag": lag_sec, "median_sim": med, "pct_copy": pct_copy}

    # 独有素材率：每一帧与所有 ≥4s 外的帧的最大相似度 < copy_thresh 的时间占比
    S = np.stack(sim_stack)  # [n_lag, width]，尾部 NaN 为不可比对区域
    max_sim_any_lag = np.nanmax(S, axis=0)
    unique_ratio = float(np.nanmean(max_sim_any_lag < copy_thresh))

    return {
        "best_lag_sec": round(best["lag"], 2),
        "median_sim_at_best_lag": round(best["median_sim"], 4),
        "pct_frames_copypaste": round(best["pct_copy"], 4),
        "unique_material_ratio": round(unique_ratio, 4),
        "lag_median_curve": lag_curve,
        # 校准解读（2026-07-28）：
        # R3 缝合轨（被人评骂机械重复）: lag=4.6s med=0.966 copy%=0.67
        # T3 对照组: copy% 0.22~0.89（30s 短曲偏高有天然循环成分）
        # → 必须与时长联读；3min 曲 copy%>0.5 基本可判机械重复投诉区
    }


def analyze(path: str) -> dict:
    y, sr = _load(path)
    dur = float(len(y) / sr)
    res = {
        "file": str(path),
        "duration_sec": round(dur, 2),
        "boundary": boundary_metrics(y, sr),
        "repetition": repetition_metrics(y, sr),
    }
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="结构指标 v1：段间连续性 + 段内重复度")
    ap.add_argument("input", help="wav 文件或目录")
    ap.add_argument("--json", dest="json_out", default=None, help="结果落盘路径")
    args = ap.parse_args()

    p = Path(args.input)
    files = sorted(p.glob("*.wav")) if p.is_dir() else [p]
    if not files:
        print(f"no wav found: {p}", file=sys.stderr)
        return 1

    results = []
    for f in files:
        try:
            r = analyze(str(f))
        except Exception as e:  # 单文件失败不拖死整批
            r = {"file": str(f), "error": repr(e)}
        results.append(r)
        b = r.get("boundary", {})
        rep = r.get("repetition", {})
        print(f"{f.name}: dur={r.get('duration_sec')}s "
              f"cuts={b.get('hard_cut_count')} (maxZ={b.get('max_jump_z')}, "
              f"periodic={b.get('periodic_cuts_flag')}) "
              f"rep(lag={rep.get('best_lag_sec')}s med={rep.get('median_sim_at_best_lag')} "
              f"copy%={rep.get('pct_frames_copypaste')})")

    payload = results[0] if len(results) == 1 else results
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
        print(f"json -> {args.json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
