# -*- coding: utf-8 -*-
"""
clap_score.py — CLAP 风格一致性打分（track-qa 技能，对应评测 M3）

音频 embedding 与目标风格文本 embedding 的余弦相似度；可选给反例文本
同时出分，验证判别力（目标分须高于反例分）。

用法：
  python clap_score.py <audio.wav> --text "Japanese city pop, 80s funk groove"
  python clap_score.py <audio.wav> --text "..." --anti "aggressive heavy metal ..."
输出：JSON {"clap_style_score": ..., "clap_anti_score": ..., "clap_ok": ...}
退出码：0 正常；2 环境/文件错误。
权重：经 huggingface_hub.hf_hub_download 获取（镜像设 HF_ENDPOINT=https://hf-mirror.com）。
"""
import argparse
import json
import sys
from pathlib import Path


def cosine(a, b) -> float:
    import numpy as np
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def main() -> int:
    ap = argparse.ArgumentParser(description="CLAP 风格一致性打分")
    ap.add_argument("audio", help="音频文件路径")
    ap.add_argument("--text", required=True, help="目标风格描述（英文，取自 style_prompt.json.style_prompt）")
    ap.add_argument("--anti", help="反例风格描述（可选，用于判别力验证）")
    args = ap.parse_args()

    path = Path(args.audio)
    if not path.exists():
        print(f"ERROR: 文件不存在 {path}", file=sys.stderr)
        return 2
    try:
        from huggingface_hub import hf_hub_download
        from laion_clap import CLAP_Module
        ckpt = hf_hub_download("lukewys/laion_clap", "630k-audioset-best.pt")
        model = CLAP_Module(enable_fusion=False)
        model.load_ckpt(ckpt)

        a_emb = model.get_audio_embedding_from_filelist([str(path)], use_tensor=False)
        texts = [args.text] + ([args.anti] if args.anti else [])
        t_emb = model.get_text_embedding(texts, use_tensor=False)

        result = {"audio_path": str(path),
                  "clap_style_score": round(cosine(a_emb[0], t_emb[0]), 4)}
        if args.anti:
            anti = round(cosine(a_emb[0], t_emb[1]), 4)
            result["clap_anti_score"] = anti
            result["clap_ok"] = result["clap_style_score"] > anti
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
