# -*- coding: utf-8 -*-
"""17_slow 第三轮：保 BPM 锁速 + 旋律连贯词替代切碎词，2 seeds + 交付链。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\m1-batch\17_slow_v3")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = ("guzheng only, slow 65 bpm, lyrical flowing folk melody, "
          "plucked, bright crisp ringing tone, high register, "
          "no other instruments")

for seed in (4220, 4221):
    try:
        r = tools.generate(prompt=PROMPT, seed=seed, outdir=OUT / f"s{seed}")
        wav = r["audio_path"]
        print(f"[gen] seed={seed} -> {wav} ({r['gen_seconds']}s)", flush=True)
        m = tools.structure_metrics(wav)
        print(f"[metrics] seed={seed} copy%={m['copy_pct']:.3f} "
              f"unique={m['unique_ratio']:.3f}", flush=True)
        fixed = OUT / f"17_v3_s{seed}_交付.wav"
        tools.loudness_fix(wav, fixed)
        print(f"[deliver] seed={seed} -> {fixed}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[gen] seed={seed} FAILED: {e}", flush=True)
print("DONE", flush=True)
