# -*- coding: utf-8 -*-
"""
paths.py — 全仓库路径唯一事实源（2026-08-02 包装化：消除硬编码绝对路径）

所有路径从代码位置推导（__file__ 相对），包整体可搬动。
需要覆盖时设环境变量（如权重放在别处）：
  MUSAGENT_DIFFRHYTHM_PYTHON / MUSAGENT_MUQ_PATH / MUSAGENT_ACESTEP_CHECKPOINT /
  MUSAGENT_ACESTEP_PYTHON
"""
from __future__ import annotations

import json
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent          # MusAgent-v2/
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python"
DIFFRHYTHM_REPO = REPO_ROOT / "vendor" / "DiffRhythm"
MODELS_DIR = REPO_ROOT / "assets" / "models"

DIFFRHYTHM_PYTHON = os.environ.get(
    "MUSAGENT_DIFFRHYTHM_PYTHON",
    str(REPO_ROOT / ".venv-diffrhythm" / "bin" / "python"))
MUQ_PATH = os.environ.get(
    "MUSAGENT_MUQ_PATH", str(MODELS_DIR / "MuQ-MuLan-large"))
ACESTEP_PYTHON = os.environ.get(
    "MUSAGENT_ACESTEP_PYTHON", str(VENV_PYTHON))
ACESTEP_CHECKPOINT = os.environ.get(
    "MUSAGENT_ACESTEP_CHECKPOINT",
    str(MODELS_DIR / "ACE-Step-v1-3.5B"))


def ensure_muq_config() -> None:
    """MuQ config.json 里 audio_model/text_model 的 name 是绝对路径（迁移会失效），
    启动时重写为当前 MODELS_DIR 实际位置。幂等，引擎加载前调用。"""
    cfg_path = Path(MUQ_PATH) / "config.json"
    if not cfg_path.exists():
        return
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    want = {
        ("audio_model", "name"): str(MODELS_DIR / "MuQ-large-msd-iter"),
        ("text_model", "name"): str(MODELS_DIR / "xlm-roberta-base"),
    }
    dirty = False
    for (section, key), val in want.items():
        if cfg.get(section, {}).get(key) != val:
            cfg.setdefault(section, {})[key] = val
            dirty = True
    if dirty:
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                            encoding="utf-8")
