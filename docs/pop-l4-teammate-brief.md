# pop L4 微实验任务书（B 机 · 2026-07-27 冻结版）

> 前置：文案层杠杆两连败（均归档）——pop-probe"去 vocal"平局（07-26）、
> pop-fix-v2"能量分级文案+速度词"双条件不过且拖垮内控（07-27，assets/baseline/pop-fix-v2-results.json）。
> 结论：pop 的病不在文案层。许旸授权 K3 选型（07-27）：**S1 候选选优 + S3 采样参数扫描**。
> 单变量声明：**全程不动任何文案**（style_prompt 均为现版 A 逐字），只动采样参数与候选数。

## 一、跑什么

```bash
python assets/baseline/pop_l4_probe.py --outdir outputs/pop-l4
```

- 矩阵（16 格 × 冻结 seed 链 × 10s）：
  - **失效格 #2/#4 × {A, P1, P2, P3} × n=4 候选**（8 格 = 32 次生成）——主证据；
  - **内控格 #1/#3 × {A, P1, P2, P3} × n=2 候选**（8 格 = 16 次生成）——防回归；
- 参数组（冻结，作用于 run_generator 新增 CLI flag）：
  | 组 | flag | 机制 |
  |---|---|---|
  | A | （不传，现版默认） | 对照 |
  | P1 | `--guidance-scale 4.5` | 强文本贴合——CLAP 风格分最直联杠杆 |
  | P2 | `--temperature 0.8` | 锐化采样 |
  | P3 | `--top-p 0.9` | 核采样截尾 |
- seed 链：run_generator 现版约定 base+i（n=4 → seed…seed+3），跨参数组 seed 链一致（组间可比）；
- 预计耗时：48 次生成 + 48 次打分 ≈ **3–3.5h**（按 pop-fix-v2 实测 ≈4min/格）；
- 断点续跑：中断重跑同命令，已完成格子自动跳过；跑序 #2→#4→#1→#3。

## 二、判定标准（先冻结，跑前不得修改）

**通过**（→ 固化胜出参数组进编译器/run_generator 默认）：
1. 失效格 #2/#4 任一参数组 **选优后（n=4 取 max）CLAP ≥ 0.29**；
2. 内控格 #1/#3 该参数组（n=2 max）vs 本轮 A 组（n=2 max）：**不跌破 0.29 线且 |Δ| ≤ 0.05**。

**不通过**：记负结果——pop 失效在 M1-mini 10s 评测切面内不可修，
升级 S2（结构锚整曲轮）或 S4（评测切面论证），连同五轮证据写入 Wave 2 结题陈词（诚实留痕也是评审分）。

分析口径（A 机执行）：A-n4-max vs 历史 A-n1 ≈ 选优（S1）效应；P*-n4-max vs A-n4-max ≈ 参数（S3）效应。

## 三、跑前确认（1 分钟）

```bash
python assets/baseline/pop_l4_probe.py --plan-only --outdir outputs/pop-l4-plan
```

应输出 **16 格**。A 机 2026-07-27 已实测通过，预期要点：
- #2/#4 各 4 格 n=4，seed 链 [4202..4205] / [4204..4207]；#1/#3 各 4 格 n=2，seed 链 [4201,4202] / [4203,4204]；
- 全部 16 格的 style_prompt 与现版 A **逐字一致**（单变量纪律，A 机已校验：每条目唯一文案）；
- P1/P2/P3 格 gen_flags 分别为 `--guidance-scale 4.5` / `--temperature 0.8` / `--top-p 0.9`。

## 四、环境前置（本轮新增）

本包内 `skills/style-prompt/scripts/run_generator.py` 为**修改版**（新增 4 个采样参数 flag，
不传参时行为与现版逐字一致——A 机 py_compile + 干跑校验过）。**必须覆盖旧版**，否则 P1–P3 格 flag 无法生效。
覆盖后自检：`python skills/style-prompt/scripts/run_generator.py --help` 应列出 `--temperature` 等 4 个新 flag。

## 五、回传什么

打包 `outputs/pop-l4/`：**pop-l4-results.json + pop-l4-run.log**（wav 不回传），命名 `回传-pop-l4-<日期>.zip`。

## 六、诚实约定

1. **参数组冻结**：A/P1/P2/P3 定义与 flag 值跑前冻结，不得改动或新增；
2. **判定标准冻结**：第二节标准跑前冻结，跑完照标准判，不事后挪线；
3. **16 格全回传**：负分/失败格子照实保留；clap_scores 数组逐候选保留，不许只报 max；
4. 某格卡死超 20 分钟：Ctrl+C 记下格子，重跑续跑，log 注明；
5. 本实验不动任何文案——发现 style_prompt 与现版不一致立即停跑报 A 机。

## 七、跑完 A 机做什么

按冻结标准判定 → 过：固化胜出参数组（**默认行为改动，许旸确认后执行**）→ 全风格 plan 回归 → 组 M1-mini-v3 包（决策门 ≥60%）；
不过：负结果归档，S2/S4 升级议题连同五轮证据进 Wave 2 结题陈词。

## 八、排队与环境

- **排队：T5 R4 之后**（R4 跑完接本实验）；
- 环境同前：venv + `pip install -r requirements.txt`（锁版）；HF 镜像 `set HF_ENDPOINT=https://hf-mirror.com`；包根目录运行，路径全相对。
