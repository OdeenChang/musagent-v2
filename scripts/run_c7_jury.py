# -*- coding: utf-8 -*-
"""c7 摇滚精选批次：24 条全量机器耳朵+结构指标扫描 → c7-jury-report.json"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from evaluation.ear_jury import analyze
from evaluation.structure_metrics import boundary_metrics, repetition_metrics
import librosa

SRC = Path(r"E:\MusAgent-v2\assets\c7-rock-curation")
OUT = SRC / "c7-jury-report.json"

report = []
for wav in sorted(SRC.glob("D*_s*.wav")):
    name = wav.stem
    r = analyze(wav)
    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    b = boundary_metrics(y, sr)
    rep = repetition_metrics(y, sr)
    hf = r["hf_energy_ratio"]
    tex = r["texture_collapse"]
    row = {
        "track": name,
        "copy_pct": round(float(rep["pct_frames_copypaste"]), 4),
        "hard_cuts": b["hard_cut_count"],
        "hf_global": hf["global"],
        "hf_seg_max": hf["seg_max"],
        "silence_gaps": r["silence_gaps"],
        "collapse": tex.get("collapsed_segments") if tex.get("applicable") else "n/a",
        "loudness_cv": r["segment_variance"]["loudness_cv"],
        "hf_cv": r["segment_variance"]["hf_ratio_cv"],
        "noise_floor": (r["noise_floor"].get("floor_hf_dbfs")
                        if r["noise_floor"].get("applicable") else "n/a"),
    }
    report.append(row)
    print(f"{name}: copy={row['copy_pct']:.3f} hf={row['hf_global']:.4f}/"
          f"{row['hf_seg_max']:.4f} 缝={len(row['silence_gaps'])} "
          f"坍={row['collapse'] if row['collapse'] != [] else '无'} "
          f"loudCV={row['loudness_cv']}", flush=True)

OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n报告: {OUT}", flush=True)
print("DONE", flush=True)
