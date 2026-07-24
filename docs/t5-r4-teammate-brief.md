# T5 R4 任务书（B 机 · 2026-07-24）——分级织体锚单变量实验

> 前置：R3 已收敛（人评"很流畅，换音点被盖过"，七接缝能量全 ≤±1.6dB，CLAP 0.4586 过线）。
> 唯一残留：**"无法做到循序渐进"**——R3 统一锚 `consistent instrumentation throughout` 压平了能量弧线。
> R4 目标：保接缝流畅的同时，恢复 intro→verse→chorus→bridge→outro 的渐进感。

## 〇、与 R3 的差异（仅此一处）

`--groove-lock`（uniform）→ `--groove-lock arc`：

- 保留同一律动核心锚 `same drum groove and bass line throughout`（全段一致，接缝连续性不动）；
- "配器一致"替换为**按段落分级密度词**：intro 极简 / verse 稳健 / chorus 满编抬升 / bridge 抽离 / outro 渐稀。

其余全同：同 v2 提示词、同 seed 链 20260722–29、同 8 段计划（179.9s）、同拼接命令。A 机三模式 plan 回归已过（arc 分级词逐段命中；uniform 与 R3 逐字一致；无锚纯净）。

## 一、跑什么

```bash
python skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt_v2.json \
  --brief assets/track-ooden/brief.json \
  --outdir outputs/brief-20260721-oden-r4 \
  --target-sec 180 --groove-lock arc
python skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt_v2.json \
  --brief assets/track-ooden/brief.json \
  --outdir outputs/brief-20260721-oden-r4 \
  --restitch-from outputs/brief-20260721-oden-r4 \
  --trim-silence --beat-align
python skills/track-qa/scripts/run_qa.py outputs/brief-20260721-oden-r4/full_track_loudfix.wav \
  --brief assets/track-ooden/brief.json --out outputs/brief-20260721-oden-r4/qa_report.json
```

与 R3 完全同流程，仅第一条命令的 `--groove-lock` 换成 `--groove-lock arc`。预计 ≈3h（8 段 CPU 生成）。

跑前 1 分钟确认（应输出 8 段、179.9s，每段 prompt 尾部含 `same drum groove and bass line throughout` + 分段密度词）：

```bash
python skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt_v2.json \
  --brief assets/track-ooden/brief.json --plan-only --groove-lock arc
```

## 二、回传什么

打包 `outputs/brief-20260721-oden-r4/`：**全部 8 段 seg_*.wav + full_track 三件（raw/拼接/loudfix）+ stitch_report.json + qa_report.json**。

## 三、诚实约定（同 R3，重申）

1. seed 链、提示词、段计划一律不改；生成失败/爆音的段**照实回传不重生**，失败归因是数据；
2. stitch_report 里 groove_lock.mode 应为 `"arc"`，回传前可自查；
3. 中途卡死超 30 分钟：Ctrl+C 记下段号，重跑命令断点续跑，log 注明。

## 四、判定（A 机 + 用户人评）

- **护栏**：CLAP ≥ 0.29 + 硬指标全过（R3 为 0.4586，arc 模式继续观测是否回落）；
- **终审（人评）**：听"渐进感是否恢复"（verse→chorus 有抬升、bridge 有抽离）且"接缝仍流畅"；
- **分支**：双达标 → arc 锁入 V2 全量默认命令；渐进恢复但接缝退步 → 回退 uniform 进 V2（接缝有三件套工艺兜底）；渐进未恢复 → 归因锚强度/引擎上限，如实记录进 V2 风险清单。

## 五、环境

同 R3 包：venv + `pip install -r requirements.txt`（锁版）；HF 镜像 `set HF_ENDPOINT=https://hf-mirror.com`；包根目录运行，路径全相对。

## 六、排队说明

本任务排在 **M1-mini-v2 之后**（B 机顺序：m1-mini-v2 ≈6.5h → 本任务 ≈3h → V2 全量）。原因：m1-mini-v2 决定编译器是否还要改（40–60% 分支会触发 A 机改代码），R4 结果只决定 V2 用哪个 groove-lock 模式，不阻塞编译器线。
