# 队友上手文档（写给接手的 AI / 开发者）

> 你是本项目的第二位开发者（Windows 机器，32GB 内存）。本文档是你的上手说明 + 后期任务规划。请先完整读一遍，再按"读取顺序"深入。

## 0. 项目 60 秒速览

- **MusAgent · 音乐工坊**：输入一句话 → 输出通过客观质检、带封面与发布物料的原创单曲的 AI 智能体。
- 赛事：AIGC 技术赛道 · 音乐大模型子赛道，方向一（AI 智能体工具）。赛制：Wave 1（方案）→ Wave 2（Skills+原型）→ Wave 3（可交互 Agent）→ 黑客松路演。
- 核心思路：把 AI 音乐从"黑盒抽卡"变成"工程化创作"——生成可控、质量可测（响度/削波/CLAP）、失败可自动迭代、成果可交付。
- **仓库**：`https://www.synnovator.com/xuxuyang/1.git`（main 分支）。没有账号权限就先向队友要 zip 包或仓库权限。

## 1. 读取顺序（接力规范）

1. `README.md` —— Specs 提案（评审主文档，含"提交要求对照表"）
2. `PLAN.md` —— 总体规划、阶段计划、风险、开放问题、决策记录
3. `docs/progress/wave1-log.md` —— 全部工作记录（只追加不改写）
4. 按需：`docs/evaluation.md`（20 条测试集 + M1–M6 指标）、`docs/toolset.md`、`docs/collab-workflow.md`、`skills/`（五个 SKILL.md 设计稿）

## 2. 已完成且验证过的（不要重做）

| 项 | 状态 | 证据位置 |
|---|---|---|
| Specs 提案 + 评审对照表 | ✅ 已提交 | README.md |
| 评测体系（20 测试集 / M1–M6 / 基线方案） | ✅ 已设计 | docs/evaluation.md |
| 五个 SKILL.md 设计稿 | ✅ Wave 2 交付物超前完成 | skills/ |
| 音频硬指标质检链（ffmpeg+pyloudnorm） | ✅ 实测通过 | assets/v3-check/audio_probe.py + qa-report-sample.json |
| CLAP 风格打分 | ✅ 实测通过（0.4598 vs 0.0865） | assets/v3-check/clap_smoke_test.py |
| L1 开源生成闭环（MusicGen-small→质检→打分） | ✅ 实测通过（CPU 10s 音频 85s） | assets/v3-check/l1_musicgen_test.py + qa-report-l1.json |

你的机器（32GB）比开发机（16GB Mac）更适合跑生成类重活，因此**你的主战场是 L2 整曲与基线批量生成**（见第 4 节）。

## 3. Windows 环境搭建（约 30–60 分钟，一次性）

```powershell
# 1) Python 3.12（python.org 安装，勾选 Add to PATH），然后：
py -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple pyloudnorm soundfile librosa
py -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple torch torchvision laion-clap

# 2) HuggingFace 走镜像（直连会超时，必须设置；setx 后重开终端生效）
setx HF_ENDPOINT https://hf-mirror.com

# 3) ffmpeg：任选其一，装完确认 ffmpeg/ffprobe 在 PATH
winget install ffmpeg
# 或从 gyan.dev 下载 release 包解压，把 bin 加入 PATH

# 4) git clone 仓库，或解压 zip 包
```

验证（在仓库 `assets/v3-check/` 下）：

```powershell
python audio_probe.py --make-test-tone test_tone.wav   # 应输出 JSON 质检报告
python l1_musicgen_test.py                              # 下载 MusicGen-small(~1.2GB) 并生成 10s 音频
python audio_probe.py l1_musicgen_test.wav              # 对生成音频出质检报告
python clap_smoke_test.py                               # CLAP 打分（权重见下）
```

CLAP 权重（约 2GB）：脚本已用 `hf_hub_download` 自动下载/命中缓存，无需手填路径。网络慢时先设镜像：

```powershell
$env:HF_ENDPOINT='https://hf-mirror.com'
python clap_smoke_test.py                               # CLAP 打分（权重自动下载）
```

**Windows 注意**（B 机 T1–T3 实测踩坑全集）：① 脚本均用 pathlib/正斜杠，天然兼容；② 终端编码若为 GBK，加 `set PYTHONIOENCODING=utf-8`（新版脚本已内置强制 UTF-8）；③ 若你有 NVIDIA 显卡，改装 CUDA 版 torch 可大幅提速（`pip install torch --index-url https://download.pytorch.org/whl/cu124`），否则 CPU 也能跑只是慢；④ 不要提交 `*.wav`（.gitignore 已排除）；⑤ **numpy 必须 2.3.5**——Anaconda 默认 1.26.x 会让 torch import 崩溃（Py3.13 longdouble 问题），2.5.x 会让 numba 崩溃，仓库根 `requirements.txt` 已锁定；⑥ HF 下载刷 symlink 警告是无害的（未开开发者模式），`setx HF_HUB_DISABLE_SYMLINKS_WARNING 1` 可关；⑦ 挂机生成前执行 `powercfg /change standby-timeout-ac 0` 防休眠中断；⑧ MusicGen-medium 推理占 ~8.4GB 内存，确保 8GB+ 空闲；⑨ 每批次首条约 2x 耗时（PyTorch warmup），新版脚本已自动 dummy 预热，看到 18 分钟的首条不要杀进程。

## 4. 你的任务队列（按优先级，含验收标准）

### T1｜L2 整曲验证：DiffRhythm（当前最高优先级）

- 目标：跑通开源全曲+人声生成，产出**第一首完整歌曲**（120–240s）。
- 步骤：克隆 `ASLP-lab/DiffRhythm` → 按 README 下载权重（数 GB，走 hf-mirror）→ 用 `docs/evaluation.md` 测试集第 1 条（雨夜便利店/中文流行）试跑 → 过 `audio_probe.py` + CLAP。
- 验收：产出 1 首完整歌曲 + 质检 JSON + CLAP 分数，全部数值记入 `docs/progress/wave1-log.md` 新条目。
- 若 32GB/CPU 跑不动：记录报错与资源占用，降级为 MusicGen-medium 长片段方案，并在 PLAN.md 决策记录注明。

### T2｜V1 基线实验（20 条测试集）

- 用 L2 打通的生成通道，把 `docs/evaluation.md` 的 20 条**原始句子直接**喂生成器（不做任何加工，每条 1 次不挑选）；
- 每条产出：音频 + 质检 JSON + CLAP 分数（对原始句）；
- 汇总填 `assets/baseline/baseline-report.md`（表格模板在 evaluation.md 第 4 节），音频存 `assets/baseline/`（wav 不入库）。
- 验收：baseline-report.md 20 行全满，M2/M3 数据齐全。

### T3｜V2 A/B 验证

- 同样 20 条，经 `skills/music-brief` + `skills/style-prompt` 的设计（手动按 SKILL.md 流程执行即可，Wave 2 才自动化）编译提示词再生成；
- 对比 T2 的 CLAP 分数，验证"结构化简报优于裸提示词"；
- 验收：A/B 对比表 + 结论记入日志。

### T4｜Wave 2 技能实现（T1–T3 完成后）

- 五个 SKILL.md 末尾的 Wave 2 TODO 共 17 个脚本/参考文件，`assets/v3-check/audio_probe.py` 已是 track-qa 的雏形；
- 实现顺序建议：track-qa 脚本化（run_qa.py）→ style-prompt 的 references/style_tags.md → lyric-craft 的 rhyme_check.py → 串闭环。

## 5. 协作纪律（务必遵守）

1. **干活前先 `git pull`**，里程碑完成即 commit + push；推送方式见 `docs/handoff.md` git 信息节（需要令牌，向队友索取或在 设置→应用 自建）。
2. **日志只追加**：`docs/progress/wave1-log.md` 追加你的记录（做了什么/产出/数值/问题/下一步），不改历史。
3. **决策留痕**：任何方案变更（如降级）写进 `PLAN.md` 决策记录表。
4. **测试集冻结**：evaluation.md 的 20 条只可新增不可改。
5. **文件分区**（避免冲突）：你主要负责 `assets/`（生成产物、baseline）与 L2 相关脚本；提案/评审文档（README、docs 其他）由队友维护，要改先打招呼。
6. 网络口诀：**HF 用 hf-mirror、pip 用清华镜像、urllib 直连换 hf_hub_download**。

## 6. 后期规划全景（队友侧预计节奏）

```
L2 整曲（你） → V1 基线 20 条（你） → V2 A/B（你主跑，队友复核）
   → Wave 2：五技能脚本化 + 原型闭环（两人并行，评测 M1≥70%）
   → Wave 3：对话式交互层 + release-pack + 3 首发布级单曲 + 展示网页
   → 黑客松：现场"一句话生成一首歌"路演
```

有问题先查 `docs/progress/wave1-log.md`（前人踩过的坑都记在里面），再同步给队友。
