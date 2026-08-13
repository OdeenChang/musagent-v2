# M1 任务书 · C 机分工（给她的 Agent 看的）

> 交接日期：2026-07-28 ｜ 主线：B 机（技术主线）｜ 你：C 机（5080/16GB）
> 本文档自包含：你的 Agent 只看这一份 + 仓库内被点名的文件即可开工。

---

## 0. 一页纸背景

MusAgent v2.0：输入一句话 → 输出过检原创**纯音乐**单曲（95s，instrumental，无人声）。
M0（引擎选型）已收官，结论硬：

- **引擎定型 = DiffRhythm v1.2，95s 整曲直出**，推理 ~18s/首（5060 上），5080 更快
- ACE-Step 是备胎：能出 180s+ 长曲、结构健康，但情绪表达不及格，不当主力
- 120s/180s/285s 时长外推**全线判死**（泛音/噪点/糊墙），95s 是物理甜区，不要尝试拉长
- 提示词铁律：**稀疏纹理标签**；乐器约束放最前并显式排他（`piano only...no other instruments`）；**堆词密度与音质负相关**（长指令会把纹理压糊，实测）

M1 目标：LLM 编排器 MVP——一句话 → 95s 整曲 → QA → 自主迭代 ≤3 轮，全程 decision_log 留痕。
**分工**：编排器核心、契约、decision_log 格式 = 主线（不在你的范围）。
**你的任务 = C1（主）+ C2（次）+ C3（弹性）**，都是 M1/M2 的实证地基，全部批量生成类，吃 GPU 不吃架构。

---

## 0.5 这份文档怎么用（先读这个，比任何任务都重要）

**这不是一份照抄的说明书，是一份设计意图书。** v1 版本的项目死于一个愚蠢的信息差：A 机以为 B 机"没有独显"，于是全部任务在 CPU 上硬扛——实际上 B 机有 RTX 5060 8GB，启用后提速 13 倍，排期误判、引擎选项被错误排除，整个项目方向被这个假设带歪。**"我以为"三个字杀死了 v1。**

所以本任务的玩法是：

1. **先勘察，后开工**。动手装任何东西之前，先出一份《环境勘察报告》（见 §1.0）——你的机器是什么，就按什么配置打，不允许"按文档默认"。
2. **理解每个参数为什么存在**。本文档里每个关键配置都标注了它在 B 机（5060/8GB）上的取值和**原因**。你的 5080/16GB 是另一台机器：8GB 上必须的妥协（offload、chunked），在 16GB 上可能纯属浪费。**你的优势就是显存翻倍，不用就是犯罪。**
3. **适配裁决要留痕**。§1.6 有一张《适配裁决清单》，你对每个配置项做出"沿用/修改+理由"的裁决，填好随产出回传。这份清单会进项目共享记忆——你的实测发现（比如 5080 上 chunked 关掉快多少）是两边都受益的资产。
4. **发现文档与现实不符，以现实为准，并回传**。文档是 2026-07-28 在 B 机上写的世界；你的机器、你的网络、新版本库都可能不同。卡住时先勘察（看报错、看显存、看版本），再回传，不要硬抄硬试。

---

## 1. 环境搭建（先勘察，再冒烟，后开工）

### 1.0 《环境勘察报告》（开工前必交，随产出回传）

跑完以下勘察并如实记录——这份报告的意义：让主线确认"C 机的每个配置裁决都有实测依据"，也让未来的你不会被今天的假设骗到：

```powershell
nvidia-smi            # GPU 型号/显存/驱动 → 记下来
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.get_device_name(0), torch.cuda.get_device_properties(0).total_memory/2**30)"
```

报告内容：GPU 型号与显存、CUDA 版本、torch 版本、磁盘剩余（权重+产出约需 20GB）、网络通道实测（gitclone/hf-mirror/ModelScope 各试一次，哪个通用哪个）。**nvidia-smi 这一步如果 v1 做了，v1 就不会死。**

### 1.1 权重与 vendor（逐项给全命令+校验标准，下完对体积就知道没下残）

**① vendor/DiffRhythm（代码）**
```bash
git clone https://gitclone.com/github.com/ASLP-lab/DiffRhythm vendor/DiffRhythm
# github.com 直连必断，gitclone.com 是镜像；若 gitclone 也不通，试 ghproxy 类镜像或回传主线
```
校验：`vendor/DiffRhythm/infer/infer.py` 存在。

**② DiffRhythm cfm（v1.2，~2.1GB）+ vae（~300MB）**
不需要手动下：首次运行 `infer.py` 时自动拉。前提是 shell 里设了镜像端点：
```powershell
$env:HF_ENDPOINT='https://hf-mirror.com'   # 每个新 shell 都要设
```
校验：冒烟跑通后，`vendor/DiffRhythm/pretrained/` 下应有 `models--ASLP-lab--DiffRhythm-1_2` 和 `models--ASLP-lab--DiffRhythm-vae` 两个目录。**只拉 v1.2，不要拉 DiffRhythm-full。**

**③ MuQ 三件套（~1.5GB，向主线要成品 zip，不要自建）**
主线提供三个目录：`MuQ-MuLan-large`、`MuQ-large-msd-iter`、`xlm-roberta-base`，解压到 `assets/models/` 下，保持目录名不变。
校验（三件套各自的关键文件都在即完整）：
```
assets/models/MuQ-MuLan-large/model.safetensors   ← 注意是 safetensors 不是 .bin
assets/models/MuQ-MuLan-large/config.json          ← 主线已改好指向本地路径，别动
assets/models/MuQ-large-msd-iter/  （含权重文件）
assets/models/xlm-roberta-base/    （含权重文件）
```
⚠️ 这三个模型是 DiffRhythm 的"听音对齐"组件，缺一个就会在 prepare_model 阶段报 FileNotFoundError/LocalEntryNotFoundError。自建极坑（镜像 308 断流 + huggingface_hub 只认 safetensors），**不要尝试，直接要成品**。

**④ ACE-Step（仅 C2 需要，7.7GB，走 ModelScope）**
```bash
pip install modelscope
modelscope download --model ACE-Step/ACE-Step-v1-3.5B --local_dir assets/models/ACE-Step-v1-3.5B
```
校验：`assets/models/ACE-Step-v1-3.5B/` 总大小 ≈7.7GB，含 `ace_step_transformer/`、`music_dcae_f8c8/` 等子目录。ModelScope 国内直连稳定，不需要镜像；若慢，挂后台续传（支持断点）。

### 1.2 conda 环境（两个 env，先建 diffrhythm，C2 再建 ace_step）

```bash
conda create -n diffrhythm python=3.10 -y
conda activate diffrhythm
# torch 必须 cu128+（5080 是 Blackwell/sm_120，旧 CUDA 不认这块卡）；主线实测 2.13.0+cu130 可用
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu130
pip install -r vendor/DiffRhythm/requirements.txt  # numpy 版本若冲突以能跑为准
pip install soundfile librosa                       # 补丁与指标脚本依赖
```

C2 的 ACE-Step 环境（C1 不需要）：
```bash
git clone https://gitclone.com/github.com/ACE-Step/ACE-Step vendor/ACE-Step   # 同走镜像
conda create -n ace_step python=3.10 -y
conda activate ace_step
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu130
pip install -e vendor/ACE-Step       # 仓库自带 pyproject；或按其 README 装 requirements
pip install soundfile
# 可选：pip install triton-windows  （torch_compile 用，装不上就先不开 compile）
```

### 1.3 vendor 补丁（必打，否则必炸）

严格按仓库 `docs/vendor-patches.md` 台账逐条打：soundfile 直写 wav、`--seed` 参数、MuQ 本地路径、espeak 容忍、audio-length 放开。**重拉 vendor 后必须重打**。每条补丁台账里都写了"为什么"——理解后再打，打完对照冒烟验证。

### 1.4 冒烟（验收环境就绪的唯一标准）

```powershell
$env:PYTHONPATH='<repo>\vendor\DiffRhythm'; $env:PYTHONIOENCODING='utf-8'; $env:PYTHONUTF8='1'; $env:HF_HUB_OFFLINE='1'
cd vendor\DiffRhythm
python infer\infer.py --ref-prompt "warm nostalgic solo piano, gentle melody, soft and tender" --audio-length 95 --repo-id ASLP-lab/DiffRhythm-1_2 --output-dir <tmp> --chunked --seed 1
```

出一条 95s wav 不报错 = 环境 OK。**任何一步卡住先看 `docs/vendor-patches.md` 网络备忘，再不行回传报错给主线，不要自行改架构。**

### 1.6 《适配裁决清单》（填好随产出回传）

| 配置项 | B 机取值（5060/8GB） | 存在原因 | 你的裁决（沿用/改+实测依据） |
|---|---|---|---|
| DiffRhythm `--chunked` | 开 | 8GB 爆显存，分段解码保命 | 16GB 可能不需要——**关掉测一条，对比速度与音质，用数据裁决** |
| ACE-Step `cpu_offload` | 开 | 8GB 装不下 3.5B 模型 | C2 任务就是测这个，关 offload 是重点 |
| ACE-Step `torch_compile` | 开（triton-windows） | 短档提速 2x；但 180s 档被 5060 功耗墙吃掉 | 5080 功耗墙不同，compile 收益要重测 |
| 并行度 | 1（串行） | 8GB 只能单任务 | 16GB 也许能 2 任务并行——冒烟后自行实验，裁决留痕 |
| 生成时长 | 95s | 物理甜区，外推判死 | **此项无适配空间，沿用** |

原则：能实测的不用猜的；每个"改"都要有对比数字（速度/显存/指标），每个"沿用"都可以是"没测，默认信任主线"。

---

## 2. 任务 C1（主任务）：风格×prompt 配方库扫描

**为什么**：M1 编排器要自动生成 prompt，但"哪些稀疏纹理词在哪一格真的落地"目前只有孤证。你要产出一份**实证配方库**——这是编排器 prompt 模板的数据地基。

**规格**：

- 范围：5 个风格格（钢琴小品 / 律动电子 / 氛围 / 盯鞋 / 国风），格签名定义见 `assets/testset/testset-v2.json` 的 `style_signatures`
- 每格 **4 个 prompt 变体 × 2 个 seed（4201/4202）× 95s** = 8 条/格，共 40 条
- 变体设计原则（违反=白跑）：
  1. 英文、稀疏（≤12 个内容词），纹理/织体词优先，**禁止抽象情绪长句**
  2. 有主奏乐器的格，乐器约束放最前 + 显式排他（`X only, no other instruments`）
  3. 4 个变体要有**控制变量意识**：如"基准 / 换织体词 / 换制作词（lo-fi, tape, reverb）/ 换节奏词"，让人能看出哪个词在起作用
  4. 国风格主奏乐器必须点名（guzheng/dizi/guqin/xiao），盯鞋格必须含 wall of sound/distorted guitars
- 每条记录进 `manifest.json`：`{grid, variant_id, prompt, seed, wav_path, duration, structure_metrics{copy_pct, hard_cuts, max_z}, gen_seconds}`

**结构指标**：用仓库 `evaluation/structure_metrics.py`（base 环境 python 即可，依赖 librosa），逐条跑，结果填进 manifest。copy%>0.5 或 hard_cuts>0 的条目在 manifest 里标 `"flag": true`，**不要删 wav**——人评要看翻车样本长什么样。

**产出**：`outputs/c1-recipe/<格名>/v{1-4}_s{seed}.wav` + `outputs/c1-recipe/manifest.json`，zip 回传主线。

**验收**：40 条齐、manifest 字段无缺、指标全跑过。人评（盲听打分）由主线做，你不管。

## 3. 任务 C2（次任务）：ACE-Step @ 5080 速度基准 + 备胎复测

**为什么**：备胎在 5060/8GB 上被 cpu_offload 拖死（180s 要 62min）。16GB 可以关 offload，速度未知——这决定备胎在引擎层的最终定位。

- 环境：另建 `ace_step` env（py3.10，同 torch），装 `vendor/ACE-Step`（gitclone 镜像 clone），补丁按台账
- 跑 `musagent/engines/acestep/run_acestep.py`：`--duration 180 --seed 4201`，**分别测 cpu_offload true/false 两组**，记录 `gen_seconds` 与显存峰值
- 再用 `--duration 95` 生成 2 条（氛围、盯鞋各一，prompt 用 C1 对应格的基准变体），wav 随包回传
- 产出：`outputs/c2-acestep-5080/benchmark.json`（两组数字）+ 2 条 wav

**验收**：benchmark.json 有四项数字（offload on/off × gen_seconds/显存），wav 能播。

## 4. 任务 C3（弹性，前两项完成再做）：testset 全量资产池

`assets/testset/testset-v2.json` 全部 20 条，用其 `clap_target` 原样（不要改词），`seed` 字段照用，95s，DiffRhythm v1.2，每条的 wav + 结构指标进 `outputs/c3-testset-pool/manifest.json`。这是 M2 盲听的候选池，跑一次终身受益。

## 5. 协作纪律（违反=返工）

1. **全程 UTF-8**：每个 shell 先设 `PYTHONIOENCODING=utf-8`、`PYTHONUTF8=1`，中文文件名直接可用
2. **不碰契约**：`musagent/`、`evaluation/`、`assets/testset/` 下的文件只读不改；觉得有错，回传主线裁决
3. **不 git push**（远端只读）；产出 zip 回传
4. **时长只跑 95s**；不要在任何任务里尝试拉长
5. 翻车样本一律保留+标 flag，**如实记录失败是本项目传统**（v1 的功）
6. 删任何已有资产前先问主线
7. **《环境勘察报告》+《适配裁决清单》随产出一起回传**——它们和 wav 同等重要：下一次跨机协作时，它们就是防信息差的第一道墙

## 6. 工作量裁定

C1 ≈ 40 条生成（5080 上纯推理 ~15 分钟）+ prompt 变体设计（主战场，宁慢勿滥）+ manifest 整备；C2 ≈ 半天（含装环境）；C3 ≈ 1 小时纯跑腿。建议顺序：**冒烟 → C2 装 ACE-Step 时并行设计 C1 prompt → C1 → C3**。
