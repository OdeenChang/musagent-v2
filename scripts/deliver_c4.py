# -*- coding: utf-8 -*-
"""c4 十条全部过交付链（响度归一）。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

SRC = Path(r"E:\MusAgent-v2\assets\c4-acestep\c4-acestep")
OUT = Path(r"E:\MusAgent-v2\assets\c4-acestep\交付")
OUT.mkdir(parents=True, exist_ok=True)

for w in sorted(SRC.glob("*.wav")):
    dst = OUT / f"{w.stem}_交付.wav"
    try:
        info = tools.loudness_fix(w, dst)
        f = info["final"]
        print(f"[ok] {w.stem}: lufs={f['lufs']} tp={f['tp']}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[FAIL] {w.stem}: {e}", flush=True)
print("DONE", flush=True)
