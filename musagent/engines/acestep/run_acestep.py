# -*- coding: utf-8 -*-
"""
run_acestep.py — ACE-Step 引擎 CLI runner（MusAgent v2.0）

在 ace_step conda 环境中运行：
    /path/to/python run_acestep.py \
        --prompt "..." --out out.wav --duration 180 --seed 4204

契约（engines/base.py 的子进程实现）：
  输入：--prompt 英文风格提示词 / --duration 秒 / --seed 可复现 / --out 落盘路径
  输出：最后一行打印 JSON：{audio_path, engine, gen_seconds, seed, meta}
纯音乐定死：lyrics 恒为 "[inst]"。整曲直出，无分段缝合。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

DEFAULT_CHECKPOINT = os.environ.get(
    "MUSAGENT_ACESTEP_CHECKPOINT",
    str(Path(__file__).resolve().parents[3] / "assets" / "models" / "ACE-Step-v1-3.5B"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--duration", type=float, default=180.0)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--infer-steps", type=int, default=60)
    ap.add_argument("--guidance-scale", type=float, default=15.0)
    ap.add_argument("--checkpoint", default=DEFAULT_CHECKPOINT)
    ap.add_argument("--bf16", type=bool, default=True)
    ap.add_argument("--cpu-offload", type=bool, default=True, help="8GB 显存推荐 true")
    ap.add_argument("--overlapped-decode", type=bool, default=True)
    ap.add_argument("--torch-compile", type=bool, default=True, help="实测 2x 加速（8.8→4.5s/it），需 triton-windows")
    ap.add_argument("--lora", default="none")
    args = ap.parse_args()

    from acestep.pipeline_ace_step import ACEStepPipeline

    pipe = ACEStepPipeline(
        checkpoint_dir=args.checkpoint,
        dtype="bfloat16" if args.bf16 else "float32",
        torch_compile=args.torch_compile,
        cpu_offload=args.cpu_offload,
        overlapped_decode=args.overlapped_decode,
    )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    seeds = [args.seed] if args.seed is not None else None

    t0 = time.perf_counter()
    pipe(
        format="wav",
        audio_duration=args.duration,
        prompt=args.prompt,
        lyrics="[inst]",  # 纯音乐定死（立项书 §4.5）
        infer_step=args.infer_steps,
        guidance_scale=args.guidance_scale,
        manual_seeds=seeds,
        lora_name_or_path=args.lora,
        save_path=str(out),
    )
    gen_seconds = time.perf_counter() - t0

    # ACE-Step 会在 save_path 旁写 input_params.json 等伴随文件，只认 wav
    produced = sorted(out.parent.glob(out.stem + "*.wav"), key=lambda p: p.stat().st_mtime)
    actual = produced[-1] if produced else out
    if actual != out and actual.suffix == ".wav" and not out.exists():
        actual.rename(out)
        actual = out

    print(json.dumps({
        "audio_path": str(actual),
        "engine": "ace-step-v1-3.5B",
        "gen_seconds": round(gen_seconds, 2),
        "seed": args.seed,
        "meta": {
            "duration_req": args.duration,
            "infer_steps": args.infer_steps,
            "guidance_scale": args.guidance_scale,
            "bf16": args.bf16,
            "cpu_offload": args.cpu_offload,
            "lora": args.lora,
        },
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
