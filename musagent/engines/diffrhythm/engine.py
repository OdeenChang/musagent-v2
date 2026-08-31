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
                      ensure_muq_config, muq_submodel_status)

REPO_ROOT = DIFFRHYTHM_REPO
INFER_PY = REPO_ROOT / "infer" / "infer.py"

# 生成子进程硬超时（2026-08-09 审查：原无 timeout，GPU 挂起时 UI 后台线程
# 永久 spin、无取消手段。朋友机实测单首 ~40s，首次装模型 ~2min，600s 余量充足）
GEN_TIMEOUT_SEC = 600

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
        ok, why = muq_submodel_status()
        if not ok:
            return False, why
        return True, "ok"

    def generate(self, req: GenRequest, outdir: Path) -> GenResult:
        outdir.mkdir(parents=True, exist_ok=True)
        tier = LENGTH_TIERS.get(self.repo_id)
        if tier is None:
            raise ValueError(f"未知 repo_id（无时长档映射）：{self.repo_id}，"
                             f"已知：{list(LENGTH_TIERS)}")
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
        # MusAgent patch: torch cu130 的 NVRTC JIT 需要 libnvrtc-builtins.so.13.0，
        # 系统 CUDA 库抢先加载时按 soname 找不到它（2026-08-28 冒烟全灭=此因）。
        # 把 diffrhythm venv 内 nvidia/cu13/lib 前置进 LD_LIBRARY_PATH 兜底
        _sp_lib = Path(DIFFRHYTHM_PYTHON).parent.parent / "lib"
        for _cand in _sp_lib.glob("python*/site-packages/nvidia/cu13/lib"):
            env["LD_LIBRARY_PATH"] = str(_cand) + os.pathsep + env.get("LD_LIBRARY_PATH", "")
            break
        # 桌面环境（Wayland/浏览器）会占 1-2.5GB 显存，8GB 卡上余量紧张；
        # expandable_segments 防碎片，避免模型装载期假性 OOM
        env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
        try:
            proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  env=env, timeout=GEN_TIMEOUT_SEC)
        except subprocess.TimeoutExpired as te:
            tail = ((te.stdout or "") if isinstance(te.stdout, str) else "")[-500:]
            raise RuntimeError(
                f"生成超时（>{GEN_TIMEOUT_SEC}s）：GPU 可能挂起或被其他程序占满，"
                f"关闭吃显存的程序后重试\n超时前输出尾部：{tail}") from None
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
