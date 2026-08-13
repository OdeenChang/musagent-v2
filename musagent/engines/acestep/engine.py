# -*- coding: utf-8 -*-
"""
engine.py — ACE-Step 引擎适配器（Engines ABC → 子进程调用 ace_step 环境）
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from ..base import Engine, GenRequest, GenResult
from ...paths import ACESTEP_CHECKPOINT, ACESTEP_PYTHON

ACE_STEP_PYTHON = ACESTEP_PYTHON  # 备胎引擎：acestep 依赖未装，启用时需补装
RUNNER = Path(__file__).parent / "run_acestep.py"
DEFAULT_CHECKPOINT = ACESTEP_CHECKPOINT
GEN_TIMEOUT_SEC = 900  # 2026-08-09 后端复审：照 diffrhythm 同款补齐（3.5B 更慢，给 15min）


class AceStepEngine(Engine):
    name = "ace-step-v1-3.5B"

    def available(self) -> tuple[bool, str]:
        if not Path(ACE_STEP_PYTHON).exists():
            return False, f"conda env python missing: {ACE_STEP_PYTHON}"
        ckpt = Path(DEFAULT_CHECKPOINT)
        if not (ckpt / "ace_step_transformer" / "diffusion_pytorch_model.safetensors").exists():
            return False, f"weights missing: {ckpt}"
        try:
            import torch  # 只查本机 CUDA，不依赖 ace_step 环境
            if not torch.cuda.is_available():
                return False, "CUDA unavailable"
        except ImportError:
            pass
        return True, "ok"

    def generate(self, req: GenRequest, outdir: Path) -> GenResult:
        outdir.mkdir(parents=True, exist_ok=True)
        out = outdir / "ace_step_out.wav"
        cmd = [
            ACE_STEP_PYTHON, str(RUNNER),
            "--prompt", req.prompt,
            "--out", str(out),
            "--duration", str(req.duration_sec),
        ]
        if req.seed is not None:
            cmd += ["--seed", str(req.seed)]
        for k, v in req.extra.items():
            cmd += [f"--{k.replace('_', '-')}", str(v)]

        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  timeout=GEN_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                f"ace-step 生成超时（>{GEN_TIMEOUT_SEC}s）：GPU 可能挂起") from None
        if proc.returncode != 0:
            raise RuntimeError(f"ace-step failed ({proc.returncode}):\n{proc.stderr[-2000:]}")
        # 最后一行 JSON（多行输出用正则兜底，v1 已知坑）
        m = re.search(r'\{[^{}]*"audio_path"[^{}]*\}', proc.stdout, re.S)
        if not m:
            raise RuntimeError(f"no result json in stdout:\n{proc.stdout[-2000:]}")
        payload = json.loads(m.group(0))
        return GenResult(
            audio_path=Path(payload["audio_path"]),
            engine=payload["engine"],
            gen_seconds=payload["gen_seconds"],
            seed=payload.get("seed"),
            request=req,
            meta=payload.get("meta", {}),
        )
