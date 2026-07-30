# -*- coding: utf-8 -*-
"""
tools.py — 编排器确定性工具集（MusAgent v2.0 · M1）

大脑（brain.py）只做决策；所有"动手"都走这里的注册工具。
每个工具：确定性、可独立复测、返回 dict（可 JSON 序列化，直接进 decision_log）。

工具清单：
  generate          DiffRhythm 生成 95s 整曲
  structure_metrics 结构指标（重复度/切割）— evaluation/structure_metrics.py
  audio_probe       硬指标三合一（响度/削波/时长）— v1 幸存工具
  loudness_fix      响度归一到 -14 LUFS — v1 幸存工具
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from musagent.engines.base import GenRequest           # noqa: E402
from musagent.engines.diffrhythm.engine import DiffRhythmEngine  # noqa: E402

BASE_PYTHON = sys.executable  # 跑本模块的解释器（应为 base env，带 librosa）
AUDIO_PROBE = REPO / "musagent" / "tools" / "audio_probe.py"
LOUDNESS_FIX = REPO / "musagent" / "tools" / "loudness_fix.py"

_engine = None


def _get_engine() -> DiffRhythmEngine:
    global _engine
    if _engine is None:
        _engine = DiffRhythmEngine()  # 定型：DiffRhythm-1_2 @ 95s
    return _engine


def generate(prompt: str, seed: int, outdir: str | Path) -> dict:
    """生成一首 95s 整曲。返回 {audio_path, engine, gen_seconds, seed}。"""
    ok, why = _get_engine().available()
    if not ok:
        raise RuntimeError(f"引擎不可用：{why}")
    req = GenRequest(prompt=prompt, duration_sec=95, seed=seed, instrumental=True)
    result = _get_engine().generate(req, Path(outdir))
    return {
        "audio_path": str(result.audio_path),
        "engine": result.engine,
        "gen_seconds": result.gen_seconds,
        "seed": result.seed,
        "meta": result.meta,
    }


def structure_metrics(wav: str | Path) -> dict:
    """结构指标。返回 {copy_pct, hard_cuts, max_z, duration_sec, periodic}。
    口径见 evaluation/README.md：copy%>0.5 或独有素材率<0.1 进机械重复区；
    boundary 只作 flag。指标盲区（不管线音色崩坏/演奏表现力）由人评兜底。"""
    import librosa
    from evaluation.structure_metrics import boundary_metrics, repetition_metrics
    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    b = boundary_metrics(y, sr)
    r = repetition_metrics(y, sr)
    return {
        "duration_sec": round(float(len(y) / sr), 2),
        "hard_cuts": b["hard_cut_count"],
        "max_z": round(float(b["max_jump_z"]), 2),
        "periodic_cuts": bool(b["periodic_cuts_flag"]),
        "copy_pct": round(float(r["pct_frames_copypaste"]), 4),
        "unique_ratio": round(float(r["unique_material_ratio"]), 4),
    }


def audio_probe(wav: str | Path) -> dict:
    """硬指标三合一（v1 幸存工具，子进程调用）。"""
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        tmp = tf.name
    proc = subprocess.run(
        [BASE_PYTHON, str(AUDIO_PROBE), str(wav), "--json", tmp],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    # 退出码 1 = 存在不合格项（这是数据不是崩溃），0 = 全过，2 = 真错误
    if proc.returncode == 2:
        raise RuntimeError(f"audio_probe error: {proc.stderr[-800:]}")
    return json.loads(Path(tmp).read_text(encoding="utf-8"))


def loudness_fix(wav_in: str | Path, wav_out: str | Path) -> dict:
    """响度归一（M2 入场券：-14±1 LUFS，true peak < -1 dBTP）。"""
    proc = subprocess.run(
        [BASE_PYTHON, str(LOUDNESS_FIX), str(wav_in), str(wav_out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"loudness_fix failed: {proc.stderr[-800:]}")
    return {"fixed_path": str(wav_out)}


def ear_jury(wav: str | Path) -> dict:
    """机器耳朵评审团（M1.5，观察模式：只记录不拦截）。
    静默缝+高频能量比两个确定性检测器，阈值待 c7 校准后转强制。"""
    from evaluation.ear_jury import analyze
    return analyze(wav)


ENDING_FIX = REPO / "musagent" / "tools" / "ending_fix.py"


def ending_fix(wav_in: str | Path, wav_out: str | Path,
               rit_sec: float = 8.0, rit_factor: float = 1.2,
               fade_sec: float = 3.5, rit: bool = True) -> dict:
    """尾奏手术（治戛然而止）：结尾渐慢+渐弱，随后重新响度归一。
    首例 09_s6141 用户验收定格（2026-07-30）：此类缺陷先手术后重抽。"""
    args = [BASE_PYTHON, str(ENDING_FIX), str(wav_in), str(wav_out),
            "--rit-sec", str(rit_sec), "--rit-factor", str(rit_factor),
            "--fade-sec", str(fade_sec)]
    if not rit:
        args.append("--no-rit")
    proc = subprocess.run(args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"ending_fix failed: {proc.stderr[-800:]}")
    fixed = loudness_fix(wav_out, wav_out)
    return {"fixed_path": str(wav_out), **fixed}


REGISTRY = {
    "generate": generate,
    "structure_metrics": structure_metrics,
    "audio_probe": audio_probe,
    "loudness_fix": loudness_fix,
    "ear_jury": ear_jury,
    "ending_fix": ending_fix,
}
