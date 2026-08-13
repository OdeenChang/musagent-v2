# -*- coding: utf-8 -*-
"""17_slow 第六轮：音色过矫正回调。v6a 去 high register；v6b 换 wooden resonance。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\m1-batch\17_slow_v6")
OUT.mkdir(parents=True, exist_ok=True)

VARIANTS = {
    "a": ("guzheng only, slow 65 bpm, lyrical flowing melody, "
          "plucked, bright crisp ringing tone, no other instruments"),
    "b": ("guzheng only, slow 65 bpm, lyrical flowing melody, "
          "plucked, wooden resonance, no other instruments"),
}

for tag, prompt in VARIANTS.items():
    for i, seed in enumerate((4226, 4227)):
        try:
            r = tools.generate(prompt=prompt, seed=seed + (0 if tag == "a" else 2),
                               outdir=OUT / f"{tag}{i}")
            wav = r["audio_path"]
            m = tools.structure_metrics(wav)
            print(f"[{tag}{i}] seed={seed + (0 if tag == 'a' else 2)} "
                  f"copy%={m['copy_pct']:.3f} unique={m['unique_ratio']:.3f}", flush=True)
            fixed = OUT / f"17_v6{tag}{i}_交付.wav"
            tools.loudness_fix(wav, fixed)
            print(f"[deliver] {fixed}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[{tag}{i}] FAILED: {e}", flush=True)
print("DONE", flush=True)
