#!/usr/bin/env python3
"""clap_smoke_test.py — CLAP 冒烟测试：对 L1 生成音频做风格一致性打分与判别力验证。"""
import numpy as np, time, sys

t0 = time.time()
import laion_clap

model = laion_clap.CLAP_Module(enable_fusion=False)
model.load_ckpt(ckpt="/Users/Admin/.cache/huggingface/hub/models--lukewys--laion_clap/snapshots/b3708341862f581175dba5c356a4ebf74a9b6651/630k-audioset-best.pt")  # 本地权重（经 hf-mirror 手动下载）
print(f"model loaded in {time.time()-t0:.0f}s", file=sys.stderr)

audio = model.get_audio_embedding_from_filelist(["l1_musicgen_test.wav"], use_tensor=False)
texts = ["slow emotional Chinese pop ballad instrumental with piano and strings",
         "aggressive heavy metal with distorted guitars and fast drums"]
text = model.get_text_embedding(texts, use_tensor=False)

a = audio[0] / np.linalg.norm(audio[0])
sims = [float(np.dot(a, t / np.linalg.norm(t))) for t in text]
print({"audio": "l1_musicgen_test.wav", "texts": texts,
       "cosine_scores": [round(s, 4) for s in sims],
       "discrimination_ok": sims[0] > sims[1]})
