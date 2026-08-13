# -*- coding: utf-8 -*-
"""
clap_audio_distance.py — 语义级相似度查重（原创性自证第二层）

方法：CLAP 音频 embedding 余弦距离。成品×参考轨逐一比对，
用名作-名作配对（同库异曲）做"不同录音"基线分布校准，
用同曲全曲/剪辑对做阳性对照（应 ≈1.0）。
判定：成品-参考轨相似度若超出基线分布上界（mean+3σ）才需人工复核。
输出：outputs/submission-pack/clap相似度.json + 终端汇总。

用法：HF_ENDPOINT=https://hf-mirror.com .venv/bin/python scripts/clap_audio_distance.py
"""
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FINALS = ROOT / "outputs/submission-pack/01-成品20首"
REFS = ROOT / "assets/reference-tracks/disco"
OUT = ROOT / "outputs/submission-pack/clap相似度.json"


def cosine(a, b) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def main() -> int:
    from laion_clap import CLAP_Module
    ckpt = str(ROOT / "assets/models/laion_clap/630k-audioset-best.pt")  # 本地权重（hf-mirror 308 失效，curl 直连下载）
    model = CLAP_Module(enable_fusion=False)
    model.load_ckpt(ckpt)
    print("CLAP 权重就绪", flush=True)

    finals = sorted(FINALS.glob("*.wav"))
    refs = sorted(REFS.glob("*.wav"))
    emb_f = model.get_audio_embedding_from_filelist([str(f) for f in finals], use_tensor=False)
    print(f"成品 embedding {len(finals)} 条", flush=True)
    emb_r = model.get_audio_embedding_from_filelist([str(f) for f in refs], use_tensor=False)
    print(f"参考轨 embedding {len(refs)} 条", flush=True)

    # 基线分布：名作-名作（异曲）。同曲全曲/剪辑对单独做阳性对照
    baseline = []
    for i, j in combinations(range(len(refs)), 2):
        ni, nj = refs[i].stem, refs[j].stem
        same_song = ni.split(" (")[0] == nj.split(" (")[0]
        sim = cosine(emb_r[i], emb_r[j])
        if not same_song:
            baseline.append(sim)
    baseline = np.array(baseline)
    mu, sigma = float(baseline.mean()), float(baseline.std())
    gate = mu + 3 * sigma
    print(f"基线（异曲名作对 n={len(baseline)}）: mean={mu:.3f} σ={sigma:.3f} 复核线=mean+3σ={gate:.3f}", flush=True)

    # 阳性对照
    pos = []
    for i, j in combinations(range(len(refs)), 2):
        ni, nj = refs[i].stem, refs[j].stem
        if ni.split(" (")[0] == nj.split(" (")[0] and ("_95s" in ni) != ("_95s" in nj):
            pos.append((ni[:30], nj[:30], round(cosine(emb_r[i], emb_r[j]), 3)))
    for a, b, s in pos:
        print(f"阳性对照（同曲剪辑）: {a} ↔ {b}  sim={s}", flush=True)

    # 成品 × 参考轨
    report = {"baseline": {"mean": round(mu, 4), "std": round(sigma, 4), "gate": round(gate, 4)},
              "positive_control": pos, "finals": {}}
    for k, f in enumerate(finals):
        sims = {refs[j].stem: round(cosine(emb_f[k], emb_r[j]), 4) for j in range(len(refs))}
        top_ref, top_sim = max(sims.items(), key=lambda kv: kv[1])
        flag = "⚠️ 复核" if top_sim > gate else "✓"
        report["finals"][f.stem] = {"closest": top_ref, "sim": top_sim, "flag": flag, "detail": sims}
        print(f"{flag} {f.stem}  最近={top_ref[:38]}  sim={top_sim:.3f}", flush=True)

    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"明细 → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
