# -*- coding: utf-8 -*-
"""
engine.py — DiffRhythm 引擎适配器（Engines ABC → 子进程调用 diffrhythm 环境）

纯音乐模式：不传 --lrc-path（infer.py 留空即 instrumental）。
时长档位受上游限制：95s（DiffRhythm-1_2）或 285s（DiffRhythm-full），
GenRequest.duration_sec 映射到最近档位并在 meta 留痕。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from ..base import Engine, GenRequest, GenResult
from ...paths import (DIFFRHYTHM_REPO, DIFFRHYTHM_PYTHON, MUQ_PATH,
                      ensure_muq_config)

REPO_ROOT = DIFFRHYTHM_REPO
INFER_PY = REPO_ROOT / "infer" / "infer.py"

# 时长档：repo-id → (秒, max_frames)
LENGTH_TIERS = {
    "ASLP-lab/DiffRhythm-1_2": 95,
    "ASLP-lab/DiffRhythm-full": 285,
}


class DiffRhythmEngine(Engine):
    name = "diffrhythm-1.2"

    def __init__(self, repo_id: str = "ASLP-lab/DiffRhythm-1_2"):
        self.repo_id = repo_id
        self.name = repo_id.split("/")[-1].lower()

    def available(self) -> tuple[bool, str]:
        if not Path(DIFFRHYTHM_PYTHON).exists():
            return False, f"conda env python missing: {DIFFRHYTHM_PYTHON}"
        ckpt = REPO_ROOT / "pretrained"
        if not ckpt.exists():
            return False, "pretrained weights not downloaded"
        return True, "ok"

    def generate(self, req: GenRequest, outdir: Path) -> GenResult:
        outdir.mkdir(parents=True, exist_ok=True)
        tier = LENGTH_TIERS[self.repo_id]
        cmd = [
            DIFFRHYTHM_PYTHON, str(INFER_PY),
            "--ref-prompt", req.prompt,
            "--audio-length", str(tier),
            "--repo-id", self.repo_id,
            "--output-dir", str(outdir),
            "--chunked",  # 8GB 显存必须
        ]
        if req.seed is not None:
            cmd += ["--seed", str(req.seed)]
        # 纯音乐定死：不传 --lrc-path（立项书 §4.5）

        import os
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        env["MUSAGENT_MUQ_PATH"] = str(MUQ_PATH)  # infer_utils 补丁：MuQ 路径随包走
        ensure_muq_config()  # config.json 绝对路径迁移后自动改写
        # MusAgent patch: ALL_PROXY 的 socks:// scheme 会让 huggingface_hub 的 httpx
        # 直接抛 ValueError（httpx 只认 socks5://），子进程剥离之（https_proxy 已够用）
        for k in ("ALL_PROXY", "all_proxy", "FTP_PROXY", "ftp_proxy"):
            env.pop(k, None)
        # 桌面环境（Wayland/浏览器）会占 1-2.5GB 显存，8GB 卡上余量紧张；
        # expandable_segments 防碎片，避免模型装载期假性 OOM
        env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              env=env)
        if proc.returncode != 0:
            raise RuntimeError(f"diffrhythm failed ({proc.returncode}):\n{proc.stderr[-2000:]}")
        m = re.search(r"inference cost ([\d.]+) seconds", proc.stdout)
        gen_seconds = float(m.group(1)) if m else -1.0
        wav = outdir / "output.wav"
        if not wav.exists():
            raise RuntimeError(f"output.wav missing:\n{proc.stdout[-1500:]}")
        return GenResult(
            audio_path=wav,
            engine=self.name,
            gen_seconds=gen_seconds,
            seed=req.seed,
            request=req,
            meta={"length_tier_sec": tier, "duration_req": req.duration_sec,
                  "repo_id": self.repo_id, "chunked": True},
        )
