---
name: music-brief
description: 将用户的一句话音乐创作需求（主题、情绪、风格暗示，如"雨夜便利店的孤独感，日系 City Pop"）解析为结构化创作简报 brief.json，作为 MusAgent 管线所有下游技能的统一输入。当收到任何自然语言歌曲创作请求、需要启动创作管线时使用；也在 track-qa 归因 route_to=="music-brief"（主题理解偏差）时用于修订简报。
---

# music-brief：一句话 → 结构化创作简报

## 输入

- `raw_input`（必填，string）：用户的一句话创作需求，可能包含主题、情绪、场景、风格、语言、时长等线索，也可能只有模糊意象。
- `fix_suggestion`（可选，string）：track-qa 回环时给出的修改建议（`failure_attribution.fix_suggestion`），仅在返工时存在。

## 输出

产出且仅产出一份 `brief.json`。schema 如下（字段名全管线通用，禁止改名）：

```json
{
  "brief_id": "brief-YYYYMMDD-xxxx",
  "raw_input": "雨夜便利店的孤独感，日系 City Pop",
  "title_candidates": ["午夜关东煮", "便利店蓝调", "24:00 的霓虹"],
  "genre": "city_pop",
  "sub_genre": "80s Japanese city pop / funk",
  "mood": ["孤独", "都市", "怀旧"],
  "theme": "雨夜便利店里一个人的孤独与城市温度",
  "bpm_range": [95, 115],
  "key": "A minor",
  "structure": ["intro", "verse1", "chorus1", "verse2", "chorus2", "bridge", "chorus3", "outro"],
  "target_duration_sec": [120, 240],
  "target_loudness_lufs": -14,
  "target_peak_dbtp": -1,
  "language": "zh",
  "audience": "20-35 岁都市青年，深夜听歌人群",
  "scenario": "深夜独处、通勤、情绪歌单"
}
```

## 工作流程

1. **抽取要素**：从 `raw_input` 中抽取主题意象、情绪词、风格词、语言、显式参数（时长、BPM、语种）。意象照抄保留，不要美化改写。
2. **归一化 genre**：映射到五类枚举之一：`pop` | `guofeng` | `electronic` | `hiphop` | `city_pop`。
   - 出现多种风格（如"国风+电子"）：取主导风格为 `genre`，另一风格写入 `sub_genre` 供 style-prompt 融合。
   - 无法判断：默认 `pop`，并在 `sub_genre` 中注明原话线索。
3. **填充默认值**：用户未指定的字段按默认值表填，不要留空：

   | genre | bpm_range | key 常见选择 | structure 参考 |
   |---|---|---|---|
   | pop | [90, 125] | C / G / F 大小调 | intro-verse-chorus-verse-chorus-bridge-chorus-outro |
   | guofeng | [65, 95] | D / G 五声调式 | intro-verse-chorus-verse-chorus-instrumental-chorus-outro |
   | electronic | [120, 135] | A / F# 小调 | intro-buildup-drop-breakdown-drop-outro |
   | hiphop | [75, 95] | C / D 小调 | intro-verse-hook-verse-hook-bridge-hook-outro |
   | city_pop | [95, 115] | A / E 大小调 | intro-verse-chorus-verse-chorus-bridge-chorus-outro |

   `key` 按情绪选：明亮→大调，忧郁/孤独→小调；`language` 默认 `zh`，仅在用户明确要求其他语种时改。
4. **硬指标固定写死**：`target_duration_sec` 恒为 `[120, 240]`，`target_loudness_lufs` 恒为 `-14`，`target_peak_dbtp` 恒为 `-1`。用户给出冲突要求（如"要 5 分钟"）时，以评测指标为准，并在 `scenario` 中备注原始诉求。
5. **生成歌名候选**：恰好 3 个，风格贴合主题，避免生僻字与英文堆砌，每个 ≤ 12 字。
6. **回环修订**（存在 `fix_suggestion` 时）：只改被点名的字段，其余字段沿用上一版，`brief_id` 保持不变。
7. **校验并输出**：运行 `scripts/validate_brief.py brief.json`（Wave 2 实现）做 schema 校验；校验不过则修正后重跑，校验通过的 JSON 原文即本技能唯一输出。

## 质量标准与自检

输出前逐项确认（对应 M1 端到端成功率：简报缺字段是下游连锁失败的首因）：

- [ ] 所有字段存在且类型正确；`genre` ∈ 五类枚举。
- [ ] `bpm_range` 为 [低, 高] 两元素数组且低 < 高；落在该 genre 默认区间内或用户显式指定。
- [ ] `structure` 各段名只从 `intro/verse1-2/chorus1-3/bridge/hook/buildup/drop/breakdown/instrumental/outro` 中选取，段序合理（chorus/hook 至少出现 2 次）。
- [ ] `target_duration_sec == [120, 240]`、`target_loudness_lufs == -14`、`target_peak_dbtp == -1`，逐值核对。
- [ ] `title_candidates` 恰好 3 个。
- [ ] JSON 可被标准解析器解析，无注释、无尾逗号。

## 与其他技能的衔接

- **输出 → lyric-craft**：全量 `brief.json`（歌词结构对齐 `structure`，主题对齐 `theme`）。
- **输出 → style-prompt**：全量 `brief.json`（`genre`/`bpm_range`/`key`/`mood` 直接决定风格包选择与参数）。
- **输入 ← track-qa**：当 `qa_report.failure_attribution.route_to == "music-brief"` 时，按 `fix_suggestion` 修订简报后重新下发。
- `brief_id` 是全管线的关联键，所有下游产物必须原样携带。

## Wave 2 TODO

- `scripts/validate_brief.py`：brief.json 的 JSON Schema 校验器（字段、枚举、取值区间），退出码 0/1 + 可读错误信息。
- `scripts/build_brief.py`：从 `raw_input` 半自动生成简报草稿的辅助脚本（正则抽显式参数 + 默认值表填充）。
- `references/genre_defaults.md`：五类风格的完整默认参数表（BPM、调式、结构变体、典型场景），本文件表格的扩展版。
