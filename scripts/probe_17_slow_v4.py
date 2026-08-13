# -*- coding: utf-8 -*-
"""17_slow 第四轮：去掉 folk（疑为民乐合奏联想源），排他词点名禁鼓/笛，2 seeds + 交付链。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\m1-batch\17_slow_v4")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = ("solo guzheng, guzheng only, slow 65 bpm, lyrical flowing melody, "
          "plucked, bright crisp ringing tone, high register, "
          "no drums, no flute, no other instruments")

for seed in (4222, 4223):
    try:
        r = tools.generate(prompt=PROMPT, seed=seed, outdir=OUT / f"s{seed}")
        wav = r["audio_path"]
        print(f"[gen] seed={seed} -> {wav} ({r['gen_seconds']}s)", flush=True)
        m = tools.structure_metrics(wav)
        print(f"[metrics] seed={seed} copy%={m['copy_pct']:.3f} "
              f"unique={m['unique_ratio']:.3f}", flush=True)
        fixed = OUT / f"17_v4_s{seed}_交付.wav"
        tools.loudness_fix(wav, fixed)
        print(f"[deliver] seed={seed} -> {fixed}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[gen] seed={seed} FAILED: {e}", flush=True)
print("DONE", flush=True)
