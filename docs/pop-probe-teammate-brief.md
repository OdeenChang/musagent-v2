# pop 包实证固化微实验任务书（B 机 · 2026-07-24）

> 前置：M1-mini-v2 通过率 55%（v1 30% → v2c1 45% → 选优 55%），未过 60% 决策门，落入"先修短板"分支。
> 最大短板=流行包（1/4，#2/#3/#4 两轮全 seed 近 0 分，系统性失效）。
> 本实验：3 条目 × 3 变体 × 冻结 seed，CLAP 快判，胜出版本将固化进编译器。

## 一、跑什么

```bash
python assets/baseline/pop_pack_probe.py --outdir outputs/pop-probe
```

- 矩阵：测试集 #2/#3/#4 × 变体 A（现版对照）/ B（去 vocal tag）/ C（去 vocal + c-pop 核心），单候选 10s，共 9 次生成；
- 变体 B 的依据：city_pop R2 删人声 tag 后 CLAP 0.2441→0.5703（器乐通道下人声描述是干扰）；
- 预计耗时：按 v2 实测速度 ≈25–30 分钟；若退回 v1 速度 ≈80 分钟；
- 断点续跑：中断重跑同命令，已完成格子自动跳过；
- 脚本自动汇总：按"3 条均值最高者胜出，平局取改动小者"给出 winner。

## 二、跑前确认（1 分钟）

```bash
python assets/baseline/pop_pack_probe.py --plan-only --outdir outputs/pop-probe-plan
```

应输出 9 个格子：A 含 `warm mandarin vocal`、B 不含、C 核心词为 `mandarin pop, c-pop`。A 机 2026-07-24 已实测通过。

## 三、回传什么

打包 `outputs/pop-probe/`：**pop-probe-results.json + pop-probe-run.log**（wav 不回传）。

## 四、诚实约定

1. **变体定义冻结**：A/B/C 变换函数已定稿，跑分期间不得改动或新增变体；
2. **9 格全回传**：负分/失败格子照实保留——A 组（现版对照）低分是预期内基线，不是事故；
3. **不照抄 clap_target 改提示词**：评测文本只用于打分，凭据它调 prompt=过拟合评测集，本轮不做；
4. 某格卡死超 20 分钟：Ctrl+C 记下格子，重跑续跑，log 注明。

## 五、跑完 A 机做什么

胜出版本回写 `GENRE_PACKS["pop"]` + 全风格 plan 回归 → 组 M1-mini-v3 任务包（全 20 条同 seed 复测，决策门 ≥60% 排 V2 全量）；若"去 vocal"杠杆验证有效，同法推广电子包子类变体（W2）；City Pop（W3）不追加 10s 实验，随 V2 全量整曲验证。

## 六、排队与环境

- **排队：T5 R4 之后**（R4 ≈3h 跑完再跑本实验，≈0.5h）；
- 环境同前：venv + `pip install -r requirements.txt`（锁版）；HF 镜像 `set HF_ENDPOINT=https://hf-mirror.com`；包根目录运行，路径全相对。
