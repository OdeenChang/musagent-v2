#!/usr/bin/env python3
"""l1_musicgen_test.py — L1 验证：开源 MusicGen-small 生成测试音频（transformers 版，无需 audiocraft）。

生成 10 秒器乐片段，验证"开源生成 → 自动质检"链路。输出 l1_musicgen_test.wav。
"""
import time, soundfile as sf
from transformers import AutoProcessor, MusicgenForConditionalGeneration

PROMPT = "slow emotional Chinese pop ballad instrumental, gentle piano and strings, rainy night mood, 80 bpm"
OUT = "l1_musicgen_test.wav"

t0 = time.time()
processor = AutoProcessor.from_pretrained("facebook/musicgen-small")
model = MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-small")
print(f"model ready in {time.time()-t0:.0f}s")

inputs = processor(text=[PROMPT], padding=True, return_tensors="pt")
t1 = time.time()
# 50 tokens/s → 10 秒音频需 512 tokens
audio = model.generate(**inputs, max_new_tokens=512)
sr = model.config.audio_encoder.sampling_rate
sf.write(OUT, audio[0, 0].numpy(), sr)
print(f"generated {OUT} sr={sr} in {time.time()-t1:.0f}s")
