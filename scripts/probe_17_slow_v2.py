# -*- coding: utf-8 -*-
"""17_slow 第二轮探针：同 prompt 换 2 个 seed（前 30s 劣化是种子彩票）+ 强降噪对照。"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\m1-batch\17_slow_v2")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = ("guzheng only, very slow 60 bpm, sparse plucked notes, "
          "one note at a time, long pauses between phrases, high register, "
          "bright crisp ringing tone, pentatonic, no other instruments")

for seed in (4218, 4219):
    try:
        r = tools.generate(prompt=PROMPT, seed=seed, outdir=OUT / f"s{seed}")
        print(f"[gen] seed={seed} -> {r['audio_path']} ({r['gen_seconds']}s)", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[gen] seed={seed} FAILED: {e}", flush=True)

# 强降噪对照：对 v1 文件试 anlmdn（非局部均值，保高频泛音比 afftdn 好）
src = r"E:\MusAgent-v2\outputs\m1-batch\17_slow\17_慢速锁bpm.wav"
dn = OUT / "17_slow_v1_anlmdn.wav"
r = subprocess.run(
    ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", src,
     "-af", "anlmdn=strength=0.002:patch=0.004", str(dn)],
    capture_output=True, text=True)
print(f"[anlmdn] exit={r.returncode} -> {dn}", flush=True)
print("DONE", flush=True)
