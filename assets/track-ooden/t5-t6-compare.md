# T5/T6 三轮对照分析：提示词杠杆收敛 pass，旋律接力杠杆失败留痕

> 日期：2026-07-23 ｜ 数据：B 机回传 t5_handoff_20260723_1434（R2）、t5_handoff_20260723_1757（T6），断点客观检测 A 机本机复跑
> 单变量实验链：R1（v1 提示词 × 独立引擎）→ R2（v2 提示词 × 独立引擎）→ T6（v2 提示词 × 旋律接力引擎）；seed 链 20260722–29 三轮一致，段计划一致（8 段 184.1s）

## 一、三轮结果总表

| 维度 | R1（round 1/3） | R2（round 2/3） | T6（round 3/3） |
|---|---|---|---|
| 引擎 | musicgen-medium 独立段 | musicgen-medium 独立段 | musicgen-melody 旋律接力（前段尾 8s chromagram 条件） |
| 提示词 | v1 | v2（单变量） | v2（与 R2 同） |
| **CLAP（线 0.29）** | 0.2441 ❌ | **0.5703 ✅（+0.3262）** | 0.0061 ❌ |
| 时长 184.1s | ✅ | ✅ | ✅ |
| true peak | -1.5 dBTP ✅ | -1.5 dBTP ✅ | -3.0 dBTP ✅ |
| 响度 | -14.5 LUFS ✅（补救后） | -14.6 LUFS ✅ | -14.0 LUFS ✅ |
| 断点爆音（clicks 合计） | 30 | 55 | **8040** |
| 断点能量异常 | 7 接缝跳变 0.7–3.8 dB | 94.8s 近静默缺口（55.1 dB 阶跃）+ 169.6s 7.2 dB | 40.0s 19.9 dB 阶跃 |
| **verdict** | fail（归因 prompt_weak） | **pass** ✅ | 候选 fail（B 机合并报告以 R2 为最终交付，verdict=pass） |
| 人评 | 断点割裂如游戏切场景（主因：内容级不连续） | **待用户试听** | 待试听（客观双指标已失败） |

## 二、结论

1. **归因回环真实收敛（Wave 2 核心证据，缺口 G3 关闭）**：R1 fail → 归因 prompt_weak → v2 提示词（slap bass 强化前置 + gated reverb drums/brass stabs + 删人声干扰 tag + exclude 追加 lo-fi/muffled）→ R2 CLAP 0.2441→0.5703 大幅过线，硬指标保持全过。`fix_suggestion` 指哪打哪，闭环不是摆设。
2. **v2 杠杆已固化回编译器**（2026-07-23）：`build_style_prompt.py` city_pop 包更新，重编译输出与手工 v2 逐字一致（exclude/negative 同步），四风格回归 exit 0；`references/style_tags.md` 同步留痕。后续 M1/V2 全量直接产出 v2 级提示词。
3. **旋律接力杠杆双指标失败（T6，诚实留痕）**：CLAP 0.0061 近零——chromagram 条件大幅冲淡风格表达，音频与 city_pop 目标文本几乎不相关；爆音 8040 clicks（R1 的 268 倍）——接力条件引入的采样级不连续反而恶化断点。**该方向在当前形态下不可行**，不再追加轮次。
4. **断点主矛盾未变，仍是内容级**：R2 在 94.8s 出现近静默缺口（chorus2 段起始静默约 1s 被淡化区暴露）、169.6s 能量阶跃 7.2 dB；但 R2 clicks 与 R1 同量级，内容连续性感知需人评确认 v2 提示词是否有附带改善。**待人评后决定断点下一杠杆**（候选：加长交叉淡化 2s→4–6s / 段首静默裁剪 / 段落级后缀杠杆）。
5. G7 解锁：首个 verdict=pass 的 qa_report（R2）在库，release-pack 全流程可用真实数据端到端演练。

## 三、T6 失败归因（备查）

- 直接证据：CLAP 0.0061 ≈ 随机水平；官方已知边界（条件音频含鼓/贝斯低频降质量）叠加 chromagram 只传旋律轮廓不传音色，medium→melody 模型切换也改变了风格响应特性；
- 结构原因：接力只解决"和声/旋律连续"，但本曲主要断点矛盾若为音色/律动切换（R1 人评"像切场景"），旋律条件本就不对症；
- 留痕价值：引擎杠杆与提示词杠杆效果被单变量分离——证明 R2 的 +0.3262 完全来自提示词，引擎变量影响为负。

## 四、文件索引

- R2：`t5-round2/`（stitch_report / qa_report / boundary_check）
- T6：`t6-chain/`（同三件套；qa_report 为 B 机合并版——候选为 T6 且 fail，最终交付指向 R2，verdict=pass，原样归档未改动）
- R1：`t5-round1/`（含人评 human_review.md）
- 断点检测脚本：`t5-round1/t5_boundary_check.py`（A 机复跑 R2/T6 原始整曲）

## 五、下一步

1. **用户人评 R2**（重点：94.8s 缺口、整体断点感 vs R1 是否改善）→ 补 human_review.md（t5-round2/）；
2. G7：用 R2 qa_report 驱动 release-pack 全流程（封面→物料→validate_pack）；
3. M1-mini：20 条 × 10s 片段摸底（固化后编译器），为 V2 全量排期提供决策数据；
4. V2 全量 20 条整曲（M1 正式值，压轴）。
