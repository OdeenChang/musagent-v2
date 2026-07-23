# M1-mini 任务书（B 机 · 2026-07-23）

> 前置：本包基于 R2 收敛后的固化编译器（city_pop v2 杠杆已入库，重编译与手工 v2 逐字一致）。
> 目标：**M1 摸底**——20 条冻结测试集 × 10s 片段 × 1 候选，估计端到端成功率，为 V2 全量整曲（每条约 1–1.5h）排期提供决策数据。

## 一、跑什么

```bash
python assets/baseline/m1_mini_run.py --outdir outputs/m1-mini
```

链路（全自动无人工干预，M1 口径）：instruction → build_brief（风格/情绪关键词检测）→ build_style_prompt（v2 固化编译器）→ run_generator（musicgen-medium，10s≈512 tokens）→ audio_probe → clap_score（vs 测试集 clap_target）。

- **判定**：CLAP ≥ 0.29（T3 基线校准线，均值 0.0991+1σ）为 item_pass；片段硬指标只记录不判定；
- **断点续跑**：中断后重跑同命令，已完成条目自动跳过；
- **预计耗时**：CPU 每条约 8–12 分钟，全量约 3–4 小时；模型 musicgen-medium 本机已有（T5 用过），CLAP 权重已有；
- 可选 `--limit 2` 先跑 2 条确认链路通了再跑全量（推荐）。

## 二、跑前确认（2 分钟）

```bash
python assets/baseline/m1_mini_run.py --plan-only --outdir outputs/m1-mini-plan
```

应输出 20 条 planned、无"编译失败"。A 机 2026-07-23 已实测 20/20 编译通过。

## 三、回传什么

打包 `outputs/m1-mini/` 下 **全部 JSON + log**（wav 不回传，本地留底即可）：

- `m1-mini-results.json`（逐条 + summary，每跑完一条自动写入）
- `m1-mini-run.log`
- `item_*/brief.json`、`item_*/style_prompt.json`、`item_*/probe.json`

## 四、诚实约定（重要）

1. **关键词表冻结**：build_brief 的风格/情绪关键词表在 M1-mini 前已冻结，**不得根据测试结果回头调表**——测试集是冻结评测集，调表=过拟合。风格误判（如国风条目落入 pop）是合法发现并如实记录，V2 阶段再改；
2. **seed 冻结**：每条用测试集自带 seed（4201 起），逐轮可比；
3. **失败条目不删不重抽**：results 里 error/fail 条目原样保留回传，失败归因是评测数据的一部分；
4. 中途若某条卡死超 30 分钟，Ctrl+C 记下条目号，重跑命令继续，并在 log 里注明。

## 五、跑完 A 机做什么

分析 pass_rate 与风格分布 → 决定 V2 全量排期（若 mini ≥60% 直接排整曲；40–60% 先修短板风格；<40% 回炉提示词杠杆），并更新 evaluation.md M1 节。

## 六、环境（Windows 提醒）

- venv 激活后 `pip install -r requirements.txt`（锁版，勿升级）；
- HF 镜像：`set HF_ENDPOINT=https://hf-mirror.com`（PowerShell `$env:HF_ENDPOINT=...`）；
- 包目录结构即仓库结构，在包根目录运行命令即可，路径全相对。
