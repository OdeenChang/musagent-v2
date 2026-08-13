# -*- coding: utf-8 -*-
"""牧童路线第四枪：公式化和弦进程（卡农 1-5-6-3-4-1-4-5）引导，2 seeds。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\guofeng-piano-v4")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = ("solo grand piano, piano only, chinese pentatonic melody, "
          "I-V-vi-iii-IV-I-IV-V chord progression, flowing arpeggios, "
          "moderate 100 bpm, no other instruments")

for seed in (4237, 4238):
    try:
        r = tools.generate(prompt=PROMPT, seed=seed, outdir=OUT / f"s{seed}")
        wav = r["audio_path"]
        m = tools.structure_metrics(wav)
        print(f"[s{seed}] copy%={m['copy_pct']:.3f} unique={m['unique_ratio']:.3f} "
              f"cuts={m['hard_cuts']}", flush=True)
        fixed = OUT / f"17_piano4_s{seed}_交付.wav"
        tools.loudness_fix(wav, fixed)
        print(f"[deliver] {fixed}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[s{seed}] FAILED: {e}", flush=True)
print("DONE", flush=True)
