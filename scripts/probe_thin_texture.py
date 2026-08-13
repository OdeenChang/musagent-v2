# -*- coding: utf-8 -*-
"""织体稀薄检测器验证：s5301/s5302 应命中人评窗口，s5303/s5304 不应误报 + 全批扫描。"""
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from evaluation.ear_jury import thin_texture, _load

SRC = Path(r"E:\MusAgent-v2\assets\c7-rock-curation\听判")

for wav in sorted(SRC.glob("D*_s*.wav")):
    y, sr = _load(wav)
    r = thin_texture(y, sr)
    print(f"{wav.stem}: {r['thin_spans'] or '无'}", flush=True)
print("DONE", flush=True)
