# -*- coding: utf-8 -*-
"""M1 冒烟：brain 连通性 + tools 指标链（不生成音频）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from musagent.orchestrator.brain import Brain
from musagent.orchestrator import tools

b = Brain()
print("model =", b.model, "| base =", b.base_url)
r = b.think_json("你只输出一个 JSON 对象。", '回复 {"ping": "pong"}')
print("think_json OK:", r)

wav = r"E:\MusAgent-v2\outputs\m0-bakeoff\diffrhythm\04_孤琴怒潮.wav"
m = tools.structure_metrics(wav)
print("structure_metrics OK:", m)
p = tools.audio_probe(wav)
print("audio_probe OK:", p)
