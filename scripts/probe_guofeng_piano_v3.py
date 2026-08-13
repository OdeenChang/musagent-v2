# -*- coding: utf-8 -*-
"""牧童路线第三枪：极简渐变 + 流动中速（盖住力道均匀），2 seeds。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\guofeng-piano-v3")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = ("solo grand piano, piano only, chinese pentatonic melody, "
          "minimalist, gradually evolving variations, flowing arpeggios, "
          "steady 105 bpm, no other instruments")

for seed in (4235, 4236):
    try:
        r = tools.generate(prompt=PROMPT, seed=seed, outdir=OUT / f"s{seed}")
        wav = r["audio_path"]
        m = tools.structure_metrics(wav)
        print(f"[s{seed}] copy%={m['copy_pct']:.3f} unique={m['unique_ratio']:.3f} "
              f"cuts={m['hard_cuts']}", flush=True)
        fixed = OUT / f"17_piano3_s{seed}_交付.wav"
        tools.loudness_fix(wav, fixed)
        print(f"[deliver] {fixed}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[s{seed}] FAILED: {e}", flush=True)
print("DONE", flush=True)
