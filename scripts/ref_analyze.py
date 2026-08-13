# -*- coding: utf-8 -*-
"""ref_analyze.py — 名作参照标定（2026-07-30 用户提议）：
对 assets/reference-tracks/ 下的名作跑 ear_jury + structure_metrics，
回答"名作是否也违反我们的强制线"——违反了=指标问题，不是名作问题。
每首跑全曲 + 前 95s 截段（与产品形态同尺对照）。
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation import ear_jury  # noqa: E402
from evaluation import structure_metrics  # noqa: E402

REF = ROOT / "assets" / "reference-tracks"
OUT = REF / "ref-metrics-report.json"


def analyze_one(wav: Path, tag: str) -> dict:
    j = ear_jury.analyze(wav)
    sm = structure_metrics.analyze(str(wav))
    rep = sm.get("repetition", {})
    return {
        "file": wav.name, "clip": tag,
        "duration_sec": j["duration_sec"],
        "copy_pct": rep.get("pct_frames_copypaste"),
        "unique_ratio": rep.get("unique_material_ratio"),
        "hf_global": j["hf_energy_ratio"]["global"],
        "hf_seg_max": j["hf_energy_ratio"]["seg_max"],
        "silence_gaps": len(j["silence_gaps"]),
        "thin_hit": j["thin_texture"]["thin_hit"],
    }


def main() -> int:
    results = []
    for wav in sorted(REF.rglob("*.wav")):
        if "95s" in wav.stem:
            continue  # 跳过自己生成的截段
        try:
            r = analyze_one(wav, "full")
            results.append(r)
            print(f"[full] {wav.name}: dur={r['duration_sec']} copy={r['copy_pct']} "
                  f"unique={r['unique_ratio']} hf_seg={r['hf_seg_max']}", flush=True)
            # 前 95s 截段（与产品同尺）
            y, sr = sf.read(str(wav), always_2d=True)
            if len(y) > 96 * sr:
                clip = wav.with_name(wav.stem + "_95s.wav")
                sf.write(str(clip), y[: int(95.11 * sr)], sr)
                r95 = analyze_one(clip, "95s")
                results.append(r95)
                print(f" [95s] copy={r95['copy_pct']} unique={r95['unique_ratio']} "
                      f"hf_seg={r95['hf_seg_max']}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[ERROR] {wav.name}: {e}", flush=True)
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"报告: {OUT}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
