# MusAgent 快速上手（开包即用指南）

> 面向第一次拿到这个包的人。目标：跟着本指南，从空目录到网页里生成第一首曲子。
> 评审向介绍看 [README.md](README.md)；本文只做"怎么跑起来"。

## 0. 你需要什么

| 项 | 要求 | 说明 |
|---|---|---|
| 系统 | Linux（Ubuntu 实测） | Windows 时代已迁移，Windows 未回测；macOS 未测 |
| GPU | NVIDIA ≥ 8GB 显存 | 8GB 能跑（已做显存优化：MuQ 用后卸载+VAE 延迟上卡），生成时尽量关掉吃显存的桌面应用 |
| CUDA | 驱动支持 cu130 | torch 2.11.0+cu130 实测 |
| Python | 3.13（uv 可自动装） | 包管理全程用 [uv](https://docs.astral.sh/uv/) |
| 系统依赖 | ffmpeg + ffprobe 在 PATH | `sudo apt install ffmpeg` |
| LLM 凭证 | Kimi（Anthropic 兼容 API）key | 大脑的草稿/复盘都靠它，[platform.moonshot.cn](https://platform.moonshot.cn) 申请 |
| 磁盘 | ~30GB 空余 | 权重 25GB + 环境 |

## 1. 仓库布局

```
MusAgent-v2/
├── musagent/            # 包本体（编排器/引擎/工具/UI）
├── vendor/DiffRhythm/   # 生成引擎（含 MusAgent 补丁，台账 docs/vendor-patches.md）
├── assets/models/       # 权重（需自行放置，见 §2）
├── outputs/             # 产出（会话/成品/提交包）
├── showcase/index.html  # 作品展示页（生成器 scripts/build_showcase.py）
└── docs/                # 决策记录/校准/台账
```

## 2. 放置权重（25GB，不在代码包里）

| 位置 | 大小 | 来源 |
|---|---|---|
| `vendor/DiffRhythm/pretrained/` | 7.8GB | HuggingFace `ASLP-lab/DiffRhythm-1_2` + `ASLP-lab/DiffRhythm-vae`（hf_hub_download 首次运行也可自动拉） |
| `assets/models/MuQ-MuLan-large/` | ~5GB | HF `OpenMuQ/MuQ-MuLan-large`（镜像 API 对该仓库 308，用 curl 直连 resolve URL 下载；config.json 的模型路径启动时会自动改写，不用手改） |
| `assets/models/MuQ-large-msd-iter/` | 含于上 | HF `OpenMuQ/MuQ-large-msd-iter` |
| `assets/models/xlm-roberta-base/` | 1.1GB | HF `FacebookAI/xlm-roberta-base` |
| `assets/models/laion_clap/630k-audioset-best.pt` | 1.9GB |（可选）仅原创性查重脚本用，生成不需要 |
| `assets/models/ACE-Step-v1-3.5B/` | 7.7GB |（可选）备胎引擎，未装依赖时留空即可 |

权重放别处也可以：设 `MUSAGENT_MUQ_PATH` / `MUSAGENT_ACESTEP_CHECKPOINT` 环境变量指向实际位置。

## 3. 建双 venv（uv）

架构原因：编排层要 transformers 5.x，DiffRhythm 的 vendor DiT **必须 transformers 4.49.0**
（5.x 的 RoPE cos/sin 维度约定变了会炸），所以两个隔离环境。

```bash
cd MusAgent-v2

# 编排层
uv venv .venv
uv pip install --python .venv/bin/python \
  numpy==2.3.5 torch==2.11.0 torchaudio==2.11.0 \
  --index-url <你的CUDA镜像或官方源>
uv pip install --python .venv/bin/python \
  transformers==5.14.1 librosa==0.11.0 numba==0.62.1 pyloudnorm==0.2.0 \
  soundfile gradio laion-clap==1.1.7 pypinyin pillow huggingface_hub

# 推理层（按 vendor 上游锁定，transformers 锁死 4.49.0）
uv venv .venv-diffrhythm
uv pip install --python .venv-diffrhythm/bin/python torch==2.11.0 torchaudio==2.11.0
uv pip install --python .venv-diffrhythm/bin/python -r vendor/DiffRhythm/requirements.txt
uv pip install --python .venv-diffrhythm/bin/python wandb  # trainer 间接依赖
```

镜像建议（国内）：uv 配 aliyun PyPI 镜像；HF 走 hf-mirror 或 curl 直连。细节与踩坑全记录在
[docs/vendor-patches.md](docs/vendor-patches.md) §B 机 Linux 重建实录。

## 4. 配 LLM 凭证（大脑）

**方式 A（推荐，界面配置）**：启动网页后展开顶部「🧠 大脑 API 设置」，填 base_url +
模型名 + API key，先「⚡ 测试连接」再「💾 保存并启用」。任何 Anthropic 兼容服务都行
（预设含 Kimi / 智谱 GLM / 自定义）。配置存 `~/.config/musagent/brain.json`（仓库外，
不进备份不进提交包，权限 600）。

**方式 B（环境变量）**：

```bash
export ANTHROPIC_BASE_URL="https://api.moonshot.cn/anthropic"
export KIMI_API_KEY="sk-..."        # 或 ANTHROPIC_AUTH_TOKEN
export ANTHROPIC_MODEL="k3"         # 可选，默认 k3（见 brain.py）
```

优先级：界面自定义 > 环境变量。命令行自治 loop 只读环境变量（界面配置对 CLI 不生效）。

## 5. 跑起来

**网页（推荐）**：

```bash
.venv/bin/python -m musagent.ui.app
# 浏览器自动打开 http://localhost:7860
# 一句话 → ①草拟简报 → ②确认开抽 → ③候选拍板 → ④生成物料包
```

**命令行自治 loop**：

```bash
.venv/bin/python -m musagent.orchestrator.loop "雨夜便利店里的孤独感，慢一点的钢琴" \
  --outdir outputs/my-first
```

**冒烟验证**：第一次生成应在 ~15-20s/首（8GB 卡）。产出在 `outputs/sessions/<时间戳>/`，
含 decision_log.jsonl 全程留痕。展示页重生成：` .venv/bin/python scripts/build_showcase.py`。

## 6. 常见问题

| 症状 | 解法 |
|---|---|
| `Unknown scheme for proxy URL socks://` | UI/引擎已自动剥离 ALL_PROXY；手动跑 vendor 脚本时 `env -u ALL_PROXY -u all_proxy` 前缀 |
| 生成时 CUDA OOM | 关掉浏览器/ Obsidian 等吃显存应用（桌面常驻可占 2GB+）；补丁 6 已把峰值压到 8GB 可跑 |
| `tensor a (32) must match tensor b (64)` | 推理层 transformers 不是 4.49.0，检查是否装错 venv |
| MuQ 加载报路径不存在 | config.json 会被自动改写（musagent/paths.py），若手动跑 infer.py 设 `MUSAGENT_MUQ_PATH` |
| 中文路径/目录名带中文 | 全链路实测可用（开发机就在中文目录下） |

## 7. 能力边界（诚实声明）

- 出 **95 秒纯音乐**（器乐），不出歌、不出词；120-240s 在路线图未攻关
- 半自动管线：机器初筛+人工拍板是**设计**（ADR-0004 机器永不作终审），不是缺陷
- ACE-Step 备胎引擎依赖未装，默认全走 DiffRhythm
- 生成质量有抽卡成分：评审团门槛帮你拦住机械重复/尾部死寂/高频炸麦，最终听感以人耳为准
