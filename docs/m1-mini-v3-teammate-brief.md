# M1-mini-v3 任务书（B 机 · 草案 2026-07-25）——pop 包固化后全量复测，决策门 ≥60%

> **状态：草案，前置输入未齐不生效**（见第〇节）。本草稿按 v2 已验证链路预置命令与估算，
> pop-probe 回传后 A 机固化 `GENRE_PACKS["pop"]` + 全风格 plan 回归，出正式版并随包附冻结编译器。
>
> 前置：M1-mini 两轮对照 v1 30% → v2c1 45% → v2 选优 55%（分析见 docs/progress/m1-mini-v2-analysis.md），
> 未过 60% 决策门，落"先修短板"分支；W1 流行包经 pop-probe 微实验（2026-07-26，负结果不固化）+ 幸存格反推定位为 ballad 核心单一化 + bpm 错位 → **组包推迟至 pop-fix-v2 微实验之后**（许旸 2026-07-26 拍板）。

## 〇、前置输入（草案冻结点，正式版逐项打勾）

1. **pop 包修复版（`__POPFIX__`）**：pop-probe 已完结（2026-07-26 负结果：A/B/C 均值 0.0892/0.0875/0.0909 平局，
   "去 vocal"杠杆无效，不固化）；失效点经幸存格反推定位为 pack 核心 ballad 单一化 + bpm 恒定 108 与 target 错位。
   待许旸选定 **pop-fix-v2 杠杆**（候选：结构/能量分级锚、bpm 联动、参考曲目式描述、编译器侧约束）→
   微实验验证 → 固化进 `GENRE_PACKS["pop"]`（或编译器对应位置）→ 全风格 plan 回归通过后冻结进本包，
   正文以 `__POPFIX__` 记录修复版留痕；
2. **groove-lock 模式（记录性占位 `__GLMODE__`）**：R4 人评终审后定（arc / uniform）。
   ⚠️ 经 A 机核实：`m1_mini_run.py` 无 `--groove-lock` 参数（10s 单段走 run_generator，
   不经 run_fulltrack 分段管线），**本轮命令不受 GLMODE 影响**；此占位仅为 v3 过门后
   V2 全量任务书（docs/v2-fullrun-teammate-brief.md）填 `__GLMODE__` 做衔接记录；
3. **R4 / pop-probe 双回传均已核验归档**（A 机侧动作，B 机无感）。

## 一、与 v2 的差异（仅此一项，其他全同）

1. **pop 修复版 `__POPFIX__` 生效**（pop-fix-v2 杠杆固化进编译器/pack，命令行不变，具体杠杆待许旸选型后填）。

受控变量：同 20 条冻结测试集、同 seed 链（c1=测试集 seed 与 v1/v2 逐轮可比，c2=seed+1）、
同 10s 时长、同 `--candidates 2` 选优口径、同 0.29 判定线。
A 机 plan 回归（正式版附实测记录）：仅 pop 类目条目 prompt 变化，非 pop 条目逐字不变。

## 二、跑什么

```bash
python assets/baseline/m1_mini_run.py --outdir outputs/m1-mini-v3
```

注意 **outdir 必须是 `outputs/m1-mini-v3`**，不要复用 v1/v2 目录（断点续跑机制会跳过已有条目）。

- **判定**：每条取 2 候选中 CLAP 高分者，≥0.29 判 item_pass（线不变）；
- **预计耗时**：按 B 机新速度 165s/候选 ≈ **1.8 小时**；若退回旧速度（≈9.2min/候选）≈ 6 小时
  （可中途 Ctrl+C，重跑同命令断点续跑）；
- 建议先 `python assets/baseline/m1_mini_run.py --outdir outputs/m1-mini-v3 --limit 2` 跑 2 条确认链路，再跑全量。

## 三、跑前确认（2 分钟）

```bash
python assets/baseline/m1_mini_run.py --plan-only --outdir outputs/m1-mini-v3-plan
```

应输出 20 条 planned。预期（正式版按 pop 固化版 plan 回归结果逐项填写）：

- pop 类目条目 prompt 与 `__POPFIX__` 版本定义一致（v2 口径 vs v3 口径差异点列明）；
- 全部 20 条 prompt 含 "mood" 词，genre 分布与 v2 相同（编译器其余部分未动）。

## 四、回传什么

打包 `outputs/m1-mini-v3/` 下**全部 JSON + log**（wav 不回传）：

- `m1-mini-results.json`（逐条含 candidates 明细 + summary，summary 里有 pass_rate 和 c1_pass_rate 两个口径）
- `m1-mini-run.log`
- `item_*/brief.json`、`item_*/style_prompt.json`、`item_*/probe_c*.json`

## 五、诚实约定（同 v1/v2，重申关键点）

1. **编译器已切换 pop 固化版，不许再动**：跑分期间发现任何误判照实记录、不改代码；
2. **seed 冻结**：c1 用测试集 seed（与 v1/v2 完全同 seed，c1 分数可直接对比前轮），c2=seed+1；
3. **失败条目不删不重抽**，全部原样回传；
4. 中途卡死超 30 分钟的条目：Ctrl+C 记下条目号，重跑命令继续，log 里注明。

## 六、跑完 A 机做什么

对照四口径分析：v1 30%（基线）→ v2c1 45% → v2 选优 55% → **v3**；
用 v3 c1_pass_rate vs v2 c1_pass_rate 隔离"pop 包固化"单变量增益。
**≥60% 直接排 V2 全量整曲**（填 v2-fullrun 任务书 `__GLMODE__` 与 pop 包占位，出正式包分 4 批）；
**40–60% 继续修短板**（次短板 W2 电子子类错配——注意"去 vocal"杠杆已被 pop-probe 证伪，W2 修复需独立选型）；
**<40% 回炉**——如实升级，不删不瞒。结果更新 evaluation.md M1 节与 README 导航表。

## 七、环境（Windows 提醒）

- venv 激活后 `pip install -r requirements.txt`（锁版，勿升级）；
- HF 镜像：`set HF_ENDPOINT=https://hf-mirror.com`（PowerShell `$env:HF_ENDPOINT=...`）；
- 包目录结构即仓库结构，在包根目录运行命令即可，路径全相对。
