# -*- coding: utf-8 -*-
"""
ear_jury.py — 机器耳朵评审团（MusAgent v2.0 · M1.5）

把 2026-07-29 用户全天听判转化为可自动检测的门槛。
当前实现（确定性检测器，观察模式）：
  ① 静默缝：RMS < -45dBFS 持续 >2s（尾部 8s 渐弱豁免）
     —— 针对"80% 处 3-5s 近静音"（歌曲结构 breakdown 先验）
  ② 高频能量比：≥6kHz 频带能量占比（全局+分段）
     —— 针对"高音哑/水晶蛇"（ACE-Step 高频塌陷、DiffRhythm 底噪高频堆积）
  ③ 织体坍缩：HPSS 和声占比分段，段 < 全曲中位数×0.5 且非静默 → 命中
     —— 针对"80% 只剩鼓点"。已洗冤：c5-D13 初判"80% 只有鼓点"，
     2026-07-29 用户专注复听翻案（"有吉他声，是主体，听感不错"），
     与信号一致（70-90s 和声占比 0.84+）——初判为鼓抢耳的注意力偏差，
     本检测器无漏报；"主奏失踪"检测器判定无需单建。
  ④ 底噪：≥6kHz 高通 + 真停顿帧（全曲最静 20% 且 <-30dBFS）HF 电平中位数
     —— 针对"全是底噪/噪点"（DiffRhythm VAE 嘶声）；密集编曲无真停顿时 n/a
  ⑤ 分段质量方差：响度/高频比分段变异系数（观察期只记录）

  存疑已结：c7（24 条带标签）回来后统一定阈。

后续（校准后接入）：分段乐器占比（CLAP，漂移/串味）。

用法：python ear_jury.py <wav> [--json]
退出码：0=全过 1=有命中 2=错误。观察模式阈值=暂定，c7 校准后转强制。
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

# 暂定阈值（观察模式，c7 校准后修订）
SILENCE_DB = -45.0        # 静默判定电平
SILENCE_MIN_SEC = 2.0     # 静默缝最短判定时长
TAIL_EXEMPT_SEC = 4.0     # 尾部渐弱豁免（c7 校准：s5313 尾 5s / s5332 尾 10s 死寂均被人评抓到，8s 偏宽收 4s）
HF_CUTOFF_HZ = 6000.0     # 高频带起点
SEGMENT_SEC = 10.0        # 分段长度（段落彩票/分段高频用）
COLLAPSE_RATIO = 0.5      # 织体坍缩：段和声占比 < 全曲中位数 × 此值
MIN_HARMONIC_SHARE = 0.3  # 全曲和声占比中位数低于此值=无拍氛围格，不判坍缩
QUIET_GATE_DB = -30.0     # 底噪检测门：停顿帧中位电平须低于此值才算"真停顿"
THIN_HIBAND_HZ = 1000.0   # 织体稀薄：高频带起点
THIN_RATIO = 0.4          # 型①：高频带占比 < 全曲中位 × 此值
THIN_LOUD_DROP_DB = 4.5   # 型②：中段 RMS 低于全曲中位这么多 dB
THIN_MIN_SEC = 8.0        # 稀薄段最短判定时长
EDGE_EXEMPT_SEC = 10.0    # 首尾豁免（前奏/尾奏合法稀薄）


def _load(path: Path):
    import soundfile as sf
    y, sr = sf.read(str(path), always_2d=True)
    return y.astype("float64"), sr


def silence_gaps(y: np.ndarray, sr: int) -> list[dict]:
    """返回所有超阈静默缝 [{start_sec, end_sec, dur_sec}]，尾部豁免。"""
    mono = y.mean(axis=1)
    frame = int(0.05 * sr)  # 50ms 帧
    n_frames = len(mono) // frame
    if n_frames == 0:
        return []
    rms = np.sqrt(np.mean(mono[: n_frames * frame].reshape(n_frames, frame) ** 2, axis=1))
    db = 20 * np.log10(np.maximum(rms, 1e-12))
    silent = db < SILENCE_DB
    dur_total = len(mono) / sr
    gaps = []
    i = 0
    while i < n_frames:
        if silent[i]:
            j = i
            while j < n_frames and silent[j]:
                j += 1
            start, end = i * 0.05, j * 0.05
            if (end - start) >= SILENCE_MIN_SEC and start < dur_total - TAIL_EXEMPT_SEC:
                gaps.append({"start_sec": round(start, 2), "end_sec": round(end, 2),
                             "dur_sec": round(end - start, 2)})
            i = j
        else:
            i += 1
    return gaps


def hf_energy(y: np.ndarray, sr: int) -> dict:
    """高频能量比：全局 + 10s 分段。返回 {global, segments[], seg_min, seg_max}。"""
    mono = y.mean(axis=1)
    seg_len = int(SEGMENT_SEC * sr)
    ratios = []
    for s in range(0, len(mono) - seg_len + 1, seg_len):
        seg = mono[s: s + seg_len]
        sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
        freqs = np.fft.rfftfreq(len(seg), 1 / sr)
        hi = sp[freqs >= HF_CUTOFF_HZ].sum()
        tot = sp.sum()
        ratios.append(float(hi / tot) if tot > 0 else 0.0)
    # 全局（2026-08-09 后端复审 #16：静音输入 tot=0 除零出 NaN，decision_log
    # 写入非法 JSON 字面量——与分段同款防护）
    sp = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
    freqs = np.fft.rfftfreq(len(mono), 1 / sr)
    tot_g = sp.sum()
    g = float(sp[freqs >= HF_CUTOFF_HZ].sum() / tot_g) if tot_g > 0 else 0.0
    return {"global": round(g, 5),
            "segments": [round(r, 5) for r in ratios],
            "seg_min": round(min(ratios), 5) if ratios else None,
            "seg_max": round(max(ratios), 5) if ratios else None}


def texture_collapse(y: np.ndarray, sr: int) -> dict:
    """织体坍缩检测（治"80% 处只剩鼓点"）。

    和声/打击乐分离（HPSS），按 10s 分段算和声能量占比。
    若某段和声占比 < 全曲中位数 × COLLAPSE_RATIO 且该段非静默 → 命中。
    只对本就有和声内容的曲子判定（中位数 < MIN_HARMONIC_SHARE 的无拍氛围格跳过）。
    """
    import librosa
    mono = y.mean(axis=1)
    y_harm, y_perc = librosa.effects.hpss(mono)
    seg_len = int(SEGMENT_SEC * sr)
    shares, rms_db = [], []
    for s in range(0, len(mono) - seg_len + 1, seg_len):
        h = float(np.sum(y_harm[s: s + seg_len] ** 2))
        p = float(np.sum(y_perc[s: s + seg_len] ** 2))
        shares.append(h / (h + p) if (h + p) > 0 else 0.0)
        seg_rms = float(np.sqrt(np.mean(mono[s: s + seg_len] ** 2)))
        rms_db.append(20 * np.log10(max(seg_rms, 1e-12)))
    if not shares:
        return {"applicable": False, "reason": "track too short"}
    median_share = float(np.median(shares))
    if median_share < MIN_HARMONIC_SHARE:
        return {"applicable": False, "reason": "beatless/ambient style",
                "median_harmonic_share": round(median_share, 4)}
    hits = [{"segment": i, "start_sec": round(i * SEGMENT_SEC, 1),
             "harmonic_share": round(sh, 4), "median_share": round(median_share, 4)}
            for i, (sh, db) in enumerate(zip(shares, rms_db))
            if sh < median_share * COLLAPSE_RATIO and db > SILENCE_DB]
    return {"applicable": True,
            "median_harmonic_share": round(median_share, 4),
            "segment_shares": [round(s, 4) for s in shares],
            "collapsed_segments": hits,
            "collapse_hit": len(hits) > 0}


def segment_variance(y: np.ndarray, sr: int, hf: dict) -> dict:
    """分段质量方差（治"段落彩票"）。观察期只记录变异系数，不定阈。"""
    mono = y.mean(axis=1)
    seg_len = int(SEGMENT_SEC * sr)
    rms_db = []
    for s in range(0, len(mono) - seg_len + 1, seg_len):
        rms = float(np.sqrt(np.mean(mono[s: s + seg_len] ** 2)))
        rms_db.append(20 * np.log10(max(rms, 1e-12)))
    segs = hf["segments"]

    def _cv(xs: list[float]) -> float | None:
        if len(xs) < 2:
            return None
        m = float(np.mean(xs))
        return round(float(np.std(xs)) / abs(m), 4) if m != 0 else None

    return {"loudness_db_segments": [round(v, 2) for v in rms_db],
            "loudness_cv": _cv(rms_db),
            "hf_ratio_cv": _cv(segs)}


def noise_floor(y: np.ndarray, sr: int) -> dict:
    """底噪检测（治"全是底噪/噪点"——DiffRhythm VAE 嘶声）。

    方法：6kHz 高通滤波 → 取全曲响度最低 20% 的帧（排除 <-60dBFS 的数字静音）
    → 这些"停顿帧"的高频电平中位数即底噪估计。ACE-Step 无 VAE 底噪作阴性对照。
    """
    from scipy import signal
    mono = y.mean(axis=1)
    sos = signal.butter(4, HF_CUTOFF_HZ, btype="high", fs=sr, output="sos")
    hi = signal.sosfilt(sos, mono)
    frame = int(0.05 * sr)
    n = len(mono) // frame
    if n == 0:
        return {"floor_hf_dbfs": None}
    full_rms = np.sqrt(np.mean(mono[: n * frame].reshape(n, frame) ** 2, axis=1))
    hi_rms = np.sqrt(np.mean(hi[: n * frame].reshape(n, frame) ** 2, axis=1))
    full_db = 20 * np.log10(np.maximum(full_rms, 1e-12))
    hi_db = 20 * np.log10(np.maximum(hi_rms, 1e-12))
    quiet_cut = np.percentile(full_db, 20)
    mask = (full_db <= quiet_cut) & (full_db > -60.0)
    if mask.sum() < 5:
        return {"applicable": False, "reason": "quiet frames too few",
                "floor_hf_dbfs": None}
    quiet_med = float(np.median(full_db[mask]))
    if quiet_med > QUIET_GATE_DB:
        # 密集编曲没有真停顿，"底噪"会被音乐自身高频污染，判不适用
        return {"applicable": False, "reason": "no true pauses (dense arrangement)",
                "floor_hf_dbfs": None,
                "quiet_frame_dbfs": round(quiet_med, 2)}
    return {"applicable": True,
            "floor_hf_dbfs": round(float(np.median(hi_db[mask])), 2),
            "quiet_frame_dbfs": round(quiet_med, 2),
            "quiet_frames": int(mask.sum())}


def thin_texture(y: np.ndarray, sr: int) -> dict:
    """织体稀薄检测（治"只剩底鼓+贝斯/几乎只有底鼓"——HPSS 盲区补丁）。

    人评标签驱动的两种声学形态（c7-D13 校准）：
      型① 高频带占比塌陷：≥1kHz 能量占比 < 全曲中位 × THIN_RATIO
           （s5301 型：底鼓+贝斯，能量退到低频，响度不降）
      型② 中段 RMS 骤降：窗响度 < 全曲中位 - THIN_LOUD_DROP_DB
           （s5302 型：乐器全撤只留底鼓，音量跳水）
    5s 窗，连续 ≥THIN_MIN_SEC 成段才算；首尾 EDGE_EXEMPT_SEC 豁免（前奏尾奏合法）。
    """
    mono = y.mean(axis=1)
    hop = int(5 * sr)
    n = len(mono) // hop
    if n < 4:
        return {"thin_spans": [], "thin_hit": False}
    hi_shares, rms_db = [], []
    for i in range(n):
        seg = mono[i * hop:(i + 1) * hop]
        sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
        fr = np.fft.rfftfreq(len(seg), 1 / sr)
        tot = sp.sum()
        hi_shares.append(float(sp[fr >= THIN_HIBAND_HZ].sum() / tot) if tot > 0 else 0.0)
        rms_db.append(20 * np.log10(max(float(np.sqrt(np.mean(seg ** 2))), 1e-12)))
    med_hi = float(np.median(hi_shares))
    med_db = float(np.median(rms_db))
    dur = len(mono) / sr
    flags = []
    for i in range(n):
        t = i * 5.0
        if t < EDGE_EXEMPT_SEC or t > dur - EDGE_EXEMPT_SEC:
            flags.append(False)
            continue
        type1 = hi_shares[i] < med_hi * THIN_RATIO and rms_db[i] > SILENCE_DB
        type2 = rms_db[i] < med_db - THIN_LOUD_DROP_DB and rms_db[i] > SILENCE_DB
        flags.append(type1 or type2)
    spans = []
    i = 0
    while i < n:
        if flags[i]:
            j = i
            while j < n and flags[j]:
                j += 1
            if (j - i) * 5.0 >= THIN_MIN_SEC:
                spans.append({"start_sec": round(i * 5.0, 1), "end_sec": round(j * 5.0, 1),
                              "dur_sec": round((j - i) * 5.0, 1)})
            i = j
        else:
            i += 1
    return {"thin_spans": spans, "thin_hit": len(spans) > 0,
            "median_hi1k_share": round(med_hi, 4),
            "median_rms_db": round(med_db, 2)}


def analyze(path: str | Path) -> dict:
    y, sr = _load(Path(path))
    gaps = silence_gaps(y, sr)
    hf = hf_energy(y, sr)
    tex = texture_collapse(y, sr)
    thin = thin_texture(y, sr)
    var = segment_variance(y, sr, hf)
    noise = noise_floor(y, sr)
    return {
        "audio_path": str(path),
        "duration_sec": round(len(y) / sr, 2),
        "silence_gaps": gaps,
        "silence_gap_hit": len(gaps) > 0,
        "hf_energy_ratio": hf,
        "texture_collapse": tex,
        "thin_texture": thin,
        "segment_variance": var,
        "noise_floor": noise,
        "verdict_observe": {
            "silence_gap": "FAIL" if gaps else "pass",
            "texture_collapse": ("FAIL" if tex.get("collapse_hit")
                                 else "pass" if tex.get("applicable") else "n/a"),
            "thin_texture": "FAIL" if thin["thin_hit"] else "pass",
            "hf_note": "观察模式不设阈，c7 校准后定",
            "noise_note": "观察模式不设阈，c7 校准后定",
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="机器耳朵评审团（M1.5 观察模式）")
    ap.add_argument("audio")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        r = analyze(args.audio)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2), flush=True)
    else:
        print(f"静默缝: {r['silence_gaps'] or '无'}")
        hf = r["hf_energy_ratio"]
        print(f"高频能量比: 全局 {hf['global']} 分段 [{hf['seg_min']} ~ {hf['seg_max']}]")
        tex = r["texture_collapse"]
        if tex.get("applicable"):
            print(f"织体坍缩: {tex['collapsed_segments'] or '无'} "
                  f"(中位和声占比 {tex['median_harmonic_share']})")
        else:
            print(f"织体坍缩: 不适用（{tex.get('reason')}）")
        var = r["segment_variance"]
        print(f"分段方差: 响度CV {var['loudness_cv']} 高频CV {var['hf_ratio_cv']}")
    return 1 if (r["silence_gap_hit"] or r["texture_collapse"].get("collapse_hit")) else 0


if __name__ == "__main__":
    sys.exit(main())
