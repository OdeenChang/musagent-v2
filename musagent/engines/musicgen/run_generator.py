# -*- coding: utf-8 -*-
"""
run_generator.py — 本地生成器封装（style-prompt 技能 → MusicGen）

读取 style_prompt.json，调用 facebook/musicgen-medium 生成 params.candidates 个
音频候选，落盘 outputs/<brief_id>/r<round>_c<n>.wav，并写 gen_log.json
（记录 seed 与耗时，供 M6 统计）。

用法：
  python run_generator.py style_prompt.json --round 1 --outdir outputs/<brief_id>
      [--model facebook/musicgen-medium] [--max-new-tokens 1536]
注意：30s/1536 tokens 为当前默认；duration_sec ≥120 的整曲由 Wave 2 拼接管线
（多段生成+交叉淡化）承担，见 references/generator_api.md。
"""
import argparse
import json
import time
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description="MusicGen 本地生成器封装")
    ap.add_argument("style", type=Path)
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--outdir", type=Path, required=True)
    ap.add_argument("--model", default="facebook/musicgen-medium")
    ap.add_argument("--max-new-tokens", type=int, default=1536)
    args = ap.parse_args()

    sp = json.loads(args.style.read_text(encoding="utf-8"))
    p = sp["params"]
    args.outdir.mkdir(parents=True, exist_ok=True)

    import torch
    import soundfile as sf
    from transformers import AutoProcessor, MusicgenForConditionalGeneration, set_seed

    print(f"[gen] 加载 {args.model} ...", flush=True)
    t0 = time.time()
    # GPU 适配（2026-07-28，RTX 5060 实测）：CUDA 可用时 fp16 上显卡，CPU 环境行为不变
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    processor = AutoProcessor.from_pretrained(args.model)
    model = MusicgenForConditionalGeneration.from_pretrained(args.model, torch_dtype=dtype)
    model.eval().to(device)
    print(f"[gen] 加载完成 {time.time() - t0:.0f}s（device={device}, dtype={dtype}）", flush=True)

    prompt = sp["style_prompt"]
    if sp.get("negative_prompt"):
        prompt = prompt  # MusicGen 无 negative 通道，negative 仅记录于 gen_log
    log_path = args.outdir / "gen_log.json"
    gen_log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []

    base_seed = p.get("seed")
    for i in range(p.get("candidates", 2)):
        seed = (base_seed + i) if base_seed is not None else int(time.time()) % 100000 + i
        set_seed(seed)
        inputs = processor(text=[prompt], padding=True, return_tensors="pt").to(device)
        t1 = time.time()
        with torch.no_grad():
            audio = model.generate(**inputs, max_new_tokens=args.max_new_tokens)
        sr = model.config.audio_encoder.sampling_rate
        out = args.outdir / f"r{args.round}_c{i + 1}.wav"
        sf.write(out, audio[0, 0].cpu().float().numpy(), sr)  # float(): fp16 输出需转 float32 才能写 wav
        secs = time.time() - t1
        gen_log.append({"round": args.round, "candidate": i + 1, "seed": seed,
                        "audio_path": str(out), "gen_seconds": round(secs, 1),
                        "prompt": prompt, "negative_prompt": sp.get("negative_prompt"),
                        "model": args.model, "max_new_tokens": args.max_new_tokens,
                        "device": device, "dtype": str(dtype)})
        print(f"[gen] {out.name} 完成，{secs:.0f}s，seed={seed}", flush=True)

    log_path.write_text(json.dumps(gen_log, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[gen] 全部候选完成，日志 → {log_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
