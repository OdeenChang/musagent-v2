# -*- coding: utf-8 -*-
"""国风四场景按"合奏顺势"配方重跑（DiffRhythm，2 seeds/条，交付最优）。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\guofeng-final")
OUT.mkdir(parents=True, exist_ok=True)

SCENES = {
    "17_jiangnan": ("guzheng lead, flowing pentatonic arpeggios, airy xiao flute, "
                    "sparse, misty", [4217, 4227]),
    "18_jieri": ("chinese traditional instrumental, festive percussion, "
                 "joyful folk melody, guzheng and dizi, lively", [4218, 4228]),
    "19_gusi": ("guqin lead, zen chinese instrumental, xiao flute, temple bell accent, "
                "meditative, sparse", [4219, 4229]),
    "20_chama": ("guzheng lead, chinese folk instrumental, caravan bells accent, "
                 "pentatonic, sparse, resilient", [4220, 4230]),
}

for name, (prompt, seeds) in SCENES.items():
    best = None
    for seed in seeds:
        try:
            r = tools.generate(prompt=prompt, seed=seed, outdir=OUT / f"{name}_s{seed}")
            wav = r["audio_path"]
            m = tools.structure_metrics(wav)
            print(f"[{name}] seed={seed} copy%={m['copy_pct']:.3f} "
                  f"unique={m['unique_ratio']:.3f} cuts={m['hard_cuts']}", flush=True)
            if best is None or m["copy_pct"] < best[1]["copy_pct"]:
                best = (wav, m, seed)
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] seed={seed} FAILED: {e}", flush=True)
    if best:
        wav, m, seed = best
        fixed = OUT / f"{name}_交付.wav"
        tools.loudness_fix(wav, fixed)
        print(f"[deliver] {name} <- seed {seed} (copy%={m['copy_pct']:.3f})", flush=True)
print("DONE", flush=True)
