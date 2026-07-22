# 基线 CLAP 分数记录（baseline_clap）

> 用途：校准 `run_qa.py` 的 CLAP 阈值（初值 0.60），并验证 M3"实验组均值 ≥ 基线均值 + 1σ"。
> 数据来源：V1 基线（20 条裸提示词，assets/baseline/t3-results.json，B 机执行中）。

## 当前已观测值

| 来源 | 样本 | CLAP 目标均值 | 说明 |
|---|---|---|---|
| T2（2026-07-20，B 机） | 5 条（五风格各 1，**编译后英文提示词**） | 0.3242（σ=0.0680） | 非基线数据，仅供参考风格包表现；citypop 最低 0.1899 待查 |
| L1（2026-07-19，A 机） | 1 条（流行/雨夜） | 0.4598 | 单点冒烟，不计入统计 |

## 待回填（T3 完成后）

- 基线 20 条（裸中文提示词）：均值 **0.0991**（预填自 B 机反馈文档，标准差待 t3-results.json 核对）→ **M3 通过线 = 基线均值 + 1σ = 待算**
- `run_qa.py` 的 `CLAP_THRESHOLD` 按通过线调整并记录于此（阈值改动须留痕，见 evaluation.md 评测纪律）。
- 参照点：T2 英文编译提示词均值 0.3242 —— V2 管线的第一验证目标就是显著超过 0.0991。

## 判别力健康线

所有候选须满足 `clap_target > clap_anti`（反例：aggressive heavy metal 描述）。T2 实测 5/5 通过；若某条不满足，直接标记归因 prompt_weak。

### 已知局限（T3 #12 暴露，2026-07-21）

全局统一 metal 反例对**高能电子**失效：#12 运动燃脂 target 0.3265 < anti 0.4276（频谱特征重叠）。
→ **V2 行动项：每风格定制 anti 文本**（如电子改用 "slow acoustic folk ballad"，嘻哈改用 "classical orchestral"），落地在 `run_qa.py` 的 anti 参数与 `style_prompt.json` 中。
