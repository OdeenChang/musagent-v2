# -*- coding: utf-8 -*-
"""牧童路线第二枪：极简主义渐变（作曲层词），钢琴五声，2 seeds。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\guofeng-piano-v2")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = ("solo grand piano, piano only, chinese pentatonic melody, "
          "minimalist, gradually evolving variations, slow build, "
          "sparse, no other instruments")

for seed in (4233, 4234):
    try:
        r = tools.generate(prompt=PROMPT, seed=seed, outdir=OUT / f"s{seed}")
        wav = r["audio_path"]
        m = tools.structure_metrics(wav)
        print(f"[s{seed}] copy%={m['copy_pct']:.3f} unique={m['unique_ratio']:.3f} "
              f"cuts={m['hard_cuts']}", flush=True)
        fixed = OUT / f"17_piano2_s{seed}_交付.wav"
        tools.loudness_fix(wav, fixed)
        print(f"[deliver] {fixed}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[s{seed}] FAILED: {e}", flush=True)
print("DONE", flush=True)
