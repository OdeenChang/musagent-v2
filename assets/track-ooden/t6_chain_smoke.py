# -*- coding: utf-8 -*-
"""
t6_chain_smoke.py — 旋律接力链路冒烟（T6 开跑前必过，约 3-5 分钟 + 首次模型下载）

验证 facebook/musicgen-melody 的两条 API 路径（官方文档用法）：
  1. text-only 生成（段 0 走这条路）；
  2. 音频条件生成（段 i≥1 以前段末尾音频做 chromagram 条件）。
两段各 4 秒，产物 chain_smoke_seg0.wav / chain_smoke_seg1.wav。
退出码：0 = 两条路径都通；非 0 = 失败，把终端输出发回 A 机。
"""
import sys
import time

import soundfile as sf
import torch
from transformers import AutoProcessor, MusicgenMelodyForConditionalGeneration, set_seed

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MODEL = "facebook/musicgen-melody"
TOKENS_4S = 205  # 51.2 tokens/s × 4s
PROMPT0 = "japanese city pop, 80s funk, funky slap bass groove, electric piano, 105 bpm, soft intro"
PROMPT1 = "japanese city pop, 80s funk, funky slap bass groove, electric piano, 105 bpm, verse section, steady groove"

t0 = time.time()
print(f"[smoke] 加载 {MODEL}（首次约 6GB 下载）...", flush=True)
processor = AutoProcessor.from_pretrained(MODEL)
model = MusicgenMelodyForConditionalGeneration.from_pretrained(MODEL)
model.eval()
sr = model.config.audio_encoder.sampling_rate
print(f"[smoke] 就绪（{time.time()-t0:.0f}s, sr={sr}）", flush=True)

# 路径 1：text-only
set_seed(20260722)
inputs = processor(text=[PROMPT0], padding=True, return_tensors="pt")
t1 = time.time()
with torch.no_grad():
    a0 = model.generate(**inputs, do_sample=True, guidance_scale=3.0, max_new_tokens=TOKENS_4S)
seg0 = a0[0, 0].cpu().numpy()
sf.write("chain_smoke_seg0.wav", seg0, sr)
print(f"[smoke] text-only 段 OK：{len(seg0)/sr:.1f}s，{time.time()-t1:.0f}s", flush=True)

# 路径 2：音频条件（前段末尾 2s）
set_seed(20260723)
tail = seg0[-2 * sr:]
inputs = processor(text=[PROMPT1], audio=[tail], sampling_rate=sr,
                   padding=True, return_tensors="pt")
t1 = time.time()
with torch.no_grad():
    a1 = model.generate(**inputs, do_sample=True, guidance_scale=3.0, max_new_tokens=TOKENS_4S)
seg1 = a1[0, 0].cpu().numpy()
sf.write("chain_smoke_seg1.wav", seg1, sr)
print(f"[smoke] 音频条件段 OK：{len(seg1)/sr:.1f}s，{time.time()-t1:.0f}s", flush=True)

print("[smoke] PASS：两条路径均通，可以开跑 T6 整曲。", flush=True)
