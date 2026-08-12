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


def _venv_python(name: str) -> str:
    """venv 内 python 路径:Windows 是 Scripts/python.exe,POSIX 是 bin/python。"""
    win = REPO_ROOT / name / "Scripts" / "python.exe"
    if win.exists():
        return str(win)
    return str(REPO_ROOT / name / "bin" / "python")


DIFFRHYTHM_PYTHON = os.environ.get(
    "MUSAGENT_DIFFRHYTHM_PYTHON",
    _venv_python(".venv-diffrhythm"))
MUQ_PATH = os.environ.get(
    "MUSAGENT_MUQ_PATH", str(MODELS_DIR / "MuQ-MuLan-large"))
ACESTEP_PYTHON = os.environ.get(
    "MUSAGENT_ACESTEP_PYTHON", _venv_python(".venv"))  # 2026-08-09 后端复审：原直引 POSIX 常量，Windows 备胎引擎永不可用
ACESTEP_CHECKPOINT = os.environ.get(
    "MUSAGENT_ACESTEP_CHECKPOINT",
    str(MODELS_DIR / "ACE-Step-v1-3.5B"))


def muq_submodel_status() -> tuple[bool, str]:
    """MuQ 子模型在位检查（2026-08-09 审查实锤：最小包曾缺这两个目录，
    朋友机 HF_HUB_OFFLINE=1 下首次生成必崩在 prepare_model）。
    MuQMuLan.from_pretrained 会按 config.json 的 audio_model/text_model name
    分别加载 MuQ 音频编码器与 XLM-R 文本编码器——两个目录都必须在位。"""
    missing = []
    for name in ("MuQ-MuLan-large", "MuQ-large-msd-iter", "xlm-roberta-base"):
        if not (MODELS_DIR / name).exists():
            missing.append(name)
    if missing:
        return False, ("模型目录缺失：" + "、".join(missing) +
                      f"（应在 {MODELS_DIR}/ 下，找打包人补发）")
    return True, "ok"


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
