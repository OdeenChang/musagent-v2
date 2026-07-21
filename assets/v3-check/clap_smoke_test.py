#!/usr/bin/env python3
"""clap_smoke_test.py — CLAP 冒烟测试：对 L1 生成音频做风格一致性打分与判别力验证。"""
import numpy as np, time, sys

t0 = time.time()
import laion_clap

from huggingface_hub import hf_hub_download

model = laion_clap.CLAP_Module(enable_fusion=False)
# 跨机器通用：hf_hub_download 自动命中本机缓存（A/B 机路径不同），无缓存时下载；
# 镜像环境设 HF_ENDPOINT=https://hf-mirror.com，离线用 HF_HUB_OFFLINE=1
model.load_ckpt(ckpt=hf_hub_download("lukewys/laion_clap", "630k-audioset-best.pt"))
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
