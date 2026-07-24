# M1-mini-v2 任务书（B 机 · 2026-07-24）

> 前置：v1 摸底已完成（pass_rate 30%，分析见仓库 docs/progress/m1-mini-analysis.md），触发"<40% 修复"分支。
> 目标：**v2 对照复测**——同 20 条冻结测试集、同 seed 链、同 10s 时长，仅三项变更，验证修复是否把通过率拉过 60% 决策门。

## 〇、与 v1 的差异（仅此三项，其他全同）

1. **genre 关键词表扩充**（build_brief.py）：以 v1 五条误判（#7/#8/#12/#18/#20）为证据补词；
2. **mood 抽取扩充**（build_brief.py + build_style_prompt.py MOOD_EN）：v1 仅 7/20 注入 mood，v2 目标 ≥80%（A 机 plan 实测 20/20）；
3. **n=2 候选 + CLAP 选优**（m1_mini_run.py）：每条生成 2 候选（c1=冻结 seed、c2=seed+1），取 CLAP 高分者判 item_pass。

A 机 plan 回归（2026-07-24）：genre 20/20（v1 为 15/20）、mood 20/20、v1 已正确的 5 条内控条目（#1/#2/#15/#17/#19）prompt 逐字不变——受控变量成立。

## 一、跑什么

```bash
python assets/baseline/m1_mini_run.py --outdir outputs/m1-mini-v2
```

注意 **outdir 必须是 `outputs/m1-mini-v2`**，不要复用 v1 目录（断点续跑机制会跳过已有条目）。

- **判定**：每条取 2 候选中 CLAP 高分者，≥0.29 判 item_pass（线不变）；
- **预计耗时**：20 条 × 2 候选 × 约 9 分钟 ≈ **6–6.5 小时**（可中途 Ctrl+C，重跑同命令断点续跑）；
- 建议先 `python assets/baseline/m1_mini_run.py --outdir outputs/m1-mini-v2 --limit 2` 跑 2 条确认链路，再跑全量。

## 二、跑前确认（2 分钟）

```bash
python assets/baseline/m1_mini_run.py --plan-only --outdir outputs/m1-mini-v2-plan
```

应输出 20 条 planned。预期：#7/#8 应编译为 guofeng、#12 为 electronic、#18/#20 为 city_pop（v1 这 5 条全误判为 pop）；全部 20 条 prompt 应含 "mood" 词。

## 三、回传什么

打包 `outputs/m1-mini-v2/` 下**全部 JSON + log**（wav 不回传）：

- `m1-mini-results.json`（逐条含 candidates 明细 + summary，summary 里有 pass_rate 和 c1_pass_rate 两个口径）
- `m1-mini-run.log`
- `item_*/brief.json`、`item_*/style_prompt.json`、`item_*/probe_c*.json`

## 四、诚实约定（同 v1，重申关键点）

1. **编译器已切换 v2，不许再动**：关键词表/MOOD_EN 本轮已按证据清单改定并回归，跑分期间发现任何误判都照实记录、不改代码；
2. **seed 冻结**：c1 用测试集 seed（与 v1 完全同 seed，c1 分数可直接对比 v1），c2=seed+1；
3. **失败条目不删不重抽**，全部原样回传；
4. 中途卡死超 30 分钟的条目：Ctrl+C 记下条目号，重跑命令继续，log 里注明。

## 五、跑完 A 机做什么

对照三口径分析：v1 pass_rate 30%（基线）→ v2 c1_pass_rate（隔离"编译器修复"增益）→ v2 pass_rate（再叠加"双候选选优"增益）。**≥60% 直接排 V2 全量整曲；40–60% 修短板风格；<40% 回炉编译器整体策略**，并更新 evaluation.md M1 节。

## 六、环境（Windows 提醒）

- venv 激活后 `pip install -r requirements.txt`（锁版，勿升级）；
- HF 镜像：`set HF_ENDPOINT=https://hf-mirror.com`（PowerShell `$env:HF_ENDPOINT=...`）；
- 包目录结构即仓库结构，在包根目录运行命令即可，路径全相对。
