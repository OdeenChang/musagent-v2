# pop-fix-v2 微实验任务书（B 机 · 2026-07-26）

> 前置：pop-probe 负结果已归档（A/B/C 均值 0.0892/0.0875/0.0909 平局，"去 vocal"杠杆对 pop 无效、不固化，
> 见仓库 assets/baseline/pop-probe-results.json 与 wave1-log 2026-07-26 条目）。
> 幸存格反推定位真失效点：pop pack 核心 **ballad 单一化 + bpm 恒定 108**，与 target 语义/能量错位
> （#1 四轮全过 / #3 临界走高 / #2#4 四轮全灭）。
> 许旸拍板（2026-07-26）：**L1 能量分级核心 + L2 速度词注入组合**，判定标准先冻结再跑。

## 一、跑什么

```bash
python assets/baseline/pop_fix_v2_probe.py --outdir outputs/pop-fix-v2
```

- 矩阵（10 格 × 冻结 seed × 单候选 10s）：
  - **失效格 #2/#4 × {A 现版, L1, L12}**（6 格）——主证据；
  - **内控格 #1/#3 × {A, L12}**（4 格，附加条件二：只跑两档省算力）——防回归；
- 变体定义（文本手术，脚本内冻结，逐格 prompt 见 --plan-only）：
  - **A** = 现版对照（原样）；
  - **L1** = upbeat 档核心 "mandarin pop, emotional ballad" → "mandarin pop, danceable c-pop"，
    乐器 → "jangly guitar, bouncy bass, tight pop drums, handclaps"；ballad 档恒等；
  - **L12** = L1 + 核心后注入档级速度词（ballad "88 bpm" / upbeat "122 bpm"）。
    实现依据：run_generator 只读 style_prompt 文本，params.bpm 不进 MusicGen 条件，L2 必须文本注入；
- 预计耗时：10 格 × ≈3.5 分钟（pop-probe 实测 164–271s/格）≈ **35–45 分钟**；退回旧速度 ≈1.5h；
- 断点续跑：中断重跑同命令，已完成格子自动跳过；脚本按 #2→#4→#1→#3 顺序跑，中途叫停也保主证据。

## 二、判定标准（先冻结，跑前不得修改）

**通过**（→ 固化胜出档进编译器/pack）：
1. 失效格 #2/#4 在 L1 或 L12 档**至少一格 CLAP ≥ 0.29**；
2. 内控格 #1/#3 的 L12 vs 本轮 A：**不跌破 0.29 线且 |Δ| ≤ 0.05**（噪声带依据：同编译器同 seed 跨轮实测差 0.025）。

**不通过**：两档都不过 → 记负结果换道——说明 pop 的病不在文案层，升级到编译器/结构锚（L4 路线），如实归档。
（脚本不出 winner，判定由 A 机按本条执行；L1-only 档缺失是知情取舍，9–10 格预算下接受。）

## 三、跑前确认（1 分钟）

```bash
python assets/baseline/pop_fix_v2_probe.py --plan-only --outdir outputs/pop-fix-v2-plan
```

应输出 **10 格**（#2/#4 各 3 格、#1/#3 各 2 格）。A 机 2026-07-26 已实测通过，预期要点：
- #2/#4 的 L1/L12 核心为 `mandarin pop, danceable c-pop`，乐器为 jangly/bouncy/handclaps 组；
- #1/#3 的 L12 仅多 `88 bpm` 注入，其余逐字同 A；
- 全部格保留 `warm mandarin vocal`（vocal tag 本轮不动——pop-probe 已证其无增益也无大害，变量收敛）。

## 四、回传什么

打包 `outputs/pop-fix-v2/`：**pop-fix-v2-results.json + pop-fix-v2-run.log**（wav 不回传）。

## 五、诚实约定

1. **变体定义冻结**：A/L1/L12 变换函数已定稿并经 A 机 plan 实测，跑分期间不得改动或新增变体；
2. **判定标准冻结**：第二节标准跑前冻结，跑完照标准判，不事后挪线；
3. **10 格全回传**：负分/失败格子照实保留；
4. **不照抄 clap_target 改提示词**：L1  upbeat 文案已绕开 target 用词（#2 "bright acoustic guitar"/#4 "uplifting"），只用领域通用能量描述——这是防评测过拟合纪律，不得"优化"掉；
5. 某格卡死超 20 分钟：Ctrl+C 记下格子，重跑续跑，log 注明。

## 六、跑完 A 机做什么

按冻结标准判定 → 过：固化胜出档进 `GENRE_PACKS["pop"]`/编译器（能量档映射 + 速度词注入，**风格包改动，许旸确认后执行**）→ 全风格 plan 回归 → 组 M1-mini-v3 包（决策门 ≥60%）；不过：负结果归档，换道 L4（编译器/结构锚）。

## 七、排队与环境

- **排队：T5 R4 之后**（R4 跑完接本实验，≈0.5h 内收尾）；
- 环境同前：venv + `pip install -r requirements.txt`（锁版）；HF 镜像 `set HF_ENDPOINT=https://hf-mirror.com`；包根目录运行，路径全相对。
