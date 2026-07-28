# MusAgent v2.0 · 音乐工坊

一句话 → 过检原创**纯音乐**单曲。真 Agent 架构：LLM 编排器在环 + 确定性工具集 + 可插拔引擎层。

> 本项目为重新立项（2026-07-28）。立项依据、旧资产处置、里程碑见 [docs/立项书-v2.0.md](docs/立项书-v2.0.md)。

## 目录结构

```
musagent/
  orchestrator/   # LLM 编排器（M1 交付）
  tools/          # 确定性工具集（v1 技能脚本降级迁移）
  engines/        # 引擎抽象层
    base.py       # 引擎接口
    musicgen/     # MusicGen 后端（GPU 版，兜底引擎）
evaluation/       # 结构指标 / 盲听辅助（M0 交付）
assets/
  testset/        # 20 条测试集（seed 4201-4220）
  baseline-wavs/  # T3 基线 wav×20（盲听对照组）
outputs/          # 生成产物（wav 不入 git）
docs/             # 立项书、历史档案
```

## 环境

- Python `E:\Anaconda\python.exe`（3.13.9），numpy 必须 2.3.5
- torch 2.13.0+cu130（RTX 5060 8GB，fp16）
- PowerShell 跑脚本前必设：`$env:PYTHONIOENCODING='utf-8'; $env:PYTHONUTF8='1'; $env:HF_HUB_OFFLINE='1'`
