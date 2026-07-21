# 第三方 AI 工具集（toolset）

> 状态标记：✅ 已确认可用 ｜ 🟡 待验证 ｜ ❓ 需要用户提供

## 1. 音乐生成（核心依赖，双通道设计）

| 工具 | 用途 | 状态 | 说明 / 需要用户提供 |
|---|---|---|---|
| MusicGen（Meta 开源，transformers 加载） | **主通道（L1+L2 已实测）** | ✅ | A 机：small CPU 10s/85s；B 机（Win/32GB）：small 39s、medium 30s 约 10min/首（07-20 实测） |
| DiffRhythm（开源全曲+人声） | 整曲主通道（L2 目标） | 🟡 | 16GB 内存偏紧，待试跑；对标 Suno 的全曲生成 |
| Suno（API 或网页版） | 听感对照参考 | ➖ | 用户已确认走开源方案（Q2）；如有账号可做对照，非必需 |
| "龙虾"智能体平台额度 | 备用算力 | ➖ | 开源方案已跑通，暂不依赖 |
| YuE（开源全曲生成） | 已排除 | ❌ | 16GB 内存不足 |

## 2. LLM（企划、歌词、评审）

| 工具 | 用途 | 状态 |
|---|---|---|
| Kimi | 创作简报生成（F1）、歌词创作与重写（F2）、歌词主题评审（M4）、归因分析（F4）、宣发文案（F5） | ✅ 本环境原生 |

## 3. 音频分析 / 质检（track-qa 依赖）

| 工具 | 用途 | 状态 | 说明 |
|---|---|---|---|
| ffmpeg | 时长、峰值/削波检测、转码、响度粗测（ebur128） | ✅ 8.1.2 | 2026-07-20 brew 安装并实测 |
| pyloudnorm | 精确 LUFS 综合响度 | ✅ 0.2.0 | 2026-07-20 安装并实测 |
| laion-clap | M3 风格一致性打分 | ✅ 1.1.7 | 权重经 hf-mirror 下载完成；实测判别力 0.4598/0.0865 |
| librosa | （可选）BPM/调性回检 | ✅ 0.11.0 | 2026-07-20 安装 |

**网络经验（已验证）**：A 机（Mac）HF 下载一律 `HF_ENDPOINT=https://hf-mirror.com`、pip 走清华镜像；laion_clap 的 urllib 直连会超时，须用 `hf_hub_download` 预取权重后 `load_ckpt(本地路径)`。**B 机（Windows）实测官方源直连正常，无需镜像**（07-20）。

**Windows / Python 3.13 兼容 pin（B 机踩坑结论）**：torch 2.13 + laion-clap 1.1.7 + numba 0.62.1 仅 **numpy 2.3.x** 三方兼容——1.26.x 在 Py3.13 下 torch import 崩溃（OverflowError: longdouble infinity），2.5.x 导致 numba ImportError。装依赖时先 `pip install numpy==2.3.5` 再装其余。

**CLAP 降级方案**（备用，当前已不需要）：若 CLAP 不可运行，M3 改为 LLM 文本侧评审 + 只对比基线的相对实验，并在文档中如实标注降级。

## 4. 封面与视觉（release-pack 依赖）

| 工具 | 用途 | 状态 |
|---|---|---|
| 图像生成（本环境插件） | 单曲封面：由创作简报生成封面描述 → 出图 | ✅ |
| 视频生成（本环境插件，可选） | 15s 歌词版预览视频，用于路演/传播 | ✅ 备用 |

## 5. 展示与交付

| 工具 | 用途 | 状态 |
|---|---|---|
| 自研作品展示网页 | Wave 3 交付物：单曲播放页 + 创作过程可视化（简报/歌词/质检报告） | ⬜ Wave 3 开发 |
| 第三方音乐平台（网易云音乐人等） | 最终发布渠道，路演加分项 | ❓ 需要用户确认是否有音乐人账号 |

## 6. 依赖安装清单（Wave 1 V3 时执行）

```bash
pip install pyloudnorm librosa        # 音频分析
pip install laion-clap                 # 风格一致性（验证后再决定是否保留）
ffmpeg -version                        # 确认本机 ffmpeg 可用
```

执行结果记录于 `docs/progress/wave1-log.md`。
