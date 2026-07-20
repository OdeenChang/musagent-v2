#!/usr/bin/env python3
"""clap_smoke_test.py — 验证 CLAP 本机可用性：加载模型并对测试音做文本-音频相似度打分。"""
import numpy as np, time, sys

t0 = time.time()
import laion_clap

model = laion_clap.CLAP_Module(enable_fusion=False)
model.load_ckpt()  # 首次自动下载权重
print(f"model loaded in {time.time()-t0:.0f}s", file=sys.stderr)

audio = model.get_audio_embedding_from_filelist(["test_tone.wav"], use_tensor=False)
texts = ["pure electronic sine wave tone", "rock band live performance with drums and vocals"]
text = model.get_text_embedding(texts, use_tensor=False)

a = audio[0] / np.linalg.norm(audio[0])
sims = [float(np.dot(a, t / np.linalg.norm(t))) for t in text]
print({"texts": texts, "cosine_scores": [round(s, 4) for s in sims],
       "discrimination_ok": sims[0] > sims[1]})
