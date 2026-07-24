# T5 R3 人评记录（groove-lock 单变量实验）

## 实验设计（对照 R2）

严格单变量：同 v2 提示词、同 seed 链（20260722–29）、同 8 段计划；**唯一变更** = 段后缀追加织体锚
`same drum groove and bass line, consistent instrumentation throughout`（`--groove-lock`）。
拼接工艺同 R2 终审版：`--trim-silence --beat-align`（joints 微调 -0.096~+0.288s，与 R2 同量级）。

## 客观指标（2026-07-24，B 机回传 + A 机复算）

| 项 | R2 | R3 | 判定 |
|---|---|---|---|
| CLAP 风格分（护栏 ≥0.29） | 0.5703 | 0.4586 | ✅ 过线（回落 0.11，仍在合格域） |
| 时长 | 184.1s | 183.5s | ✅ |
| 响度 / 峰值 | -14.6 LUFS / -1.5 dBTP | -14.5 LUFS / -1.5 dBTP | ✅ |
| 七接缝能量阶跃 | 最大 **7.8 dB**（bridge→chorus3，标"可闻跳变"） | **全部 ≤±1.6 dB**（bridge→chorus3 仅 +0.3） | ✅ 客观大幅改善 |

注意：能量连续 ≠ 织体/律动一致——groove-lock 的核心目标（鼓组律动与贝斯线跨段连贯）只能人评仲裁。

## 人评终审（第四轮，2026-07-24 用户结论）

- [x] **groove-lock 终审通过**："很流畅，加上环境音确实盖过了我们的换音点"——R2 终审残留的"风格不一样听得出接缝"已消除，织体锚杠杆有效，**锁入 V2 全量默认命令（uniform 模式）**；
- [x] **新发现（R4 立项依据）**："无法做到循序渐进"——统一织体锚 `consistent instrumentation throughout` 把全段配器密度压平，intro→verse→chorus→bridge 的能量弧线消失；
- [x] 结论：通过 ✅；残留问题归因=**锚文案过强**（"配器一致"抑制了段后缀能量弧线词），非工艺/引擎上限；
- [x] 下一杠杆：**R4 分级织体锚**（`--groove-lock arc`）——保留同一律动核心（鼓组/bass 跨段连续），"配器一致"替换为按段落分级密度词（intro 极简 → chorus 满编抬升 → bridge 抽离 → outro 渐稀），与 R3 仅锚文案差异，seed 链不动（[t5-r4-teammate-brief.md](../../../docs/t5-r4-teammate-brief.md)）。

R4 通过判定：人评"有渐进感且接缝仍流畅" + CLAP≥0.29 护栏（注意 R3 CLAP 0.4586 较 R2 0.5703 回落 0.11，arc 模式继续观测该项）；若 R4 渐进感恢复但接缝退步，回退 uniform 模式进 V2（接缝问题已有三件套工艺兜底）。
