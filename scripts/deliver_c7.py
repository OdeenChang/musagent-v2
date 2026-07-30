# -*- coding: utf-8 -*-
"""c7 听判包：24 条响度归一到 -14 LUFS（公平听判），输出到 听判/ 目录。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

SRC = Path(r"E:\MusAgent-v2\assets\c7-rock-curation")
DST = SRC / "听判"
DST.mkdir(exist_ok=True)

for wav in sorted(SRC.glob("D*_s*.wav")):
    out = DST / wav.name
    if out.exists():
        print(f"跳过(已存在): {wav.name}", flush=True)
        continue
    tools.loudness_fix(wav, out)
    print(f"OK: {wav.name}", flush=True)
print("DONE", flush=True)
