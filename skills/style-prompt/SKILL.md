---
name: style-prompt
description: 把 brief.json 与 lyrics.json 编译为音乐生成器（Suno 类）可用的 style 提示词与生成参数 style_prompt.json，内置流行/国风/电子/嘻哈/City Pop 五种风格包（核心 tag、乐器 tag、BPM 参考、exclude tags、示例）。当创作管线进入生成器提示词工程环节时使用；也在 track-qa 归因 route_to=="style-prompt"（CLAP 风格分低、时长/响度不合格）时按 fix_suggestion 调整重出。
---

# style-prompt：简报+歌词 → 生成器提示词与参数

## 输入

- `brief.json`（必填）：music-brief 输出。关键字段：`genre`、`sub_genre`、`mood`、`bpm_range`、`key`、`structure`、`target_duration_sec`。
- `lyrics.json`（必填）：lyric-craft 输出。关键字段：`language`、`title`；歌词文本本身不进入 style 提示词，仅用于判断人声语言与题材。
- `fix_suggestion`（可选）：track-qa 回环时的修改建议。

## 输出

产出 `style_prompt.json`：

```json
{
  "brief_id": "brief-20250101-a1b2",
  "genre_pack": "city_pop",
  "style_prompt": "Japanese city pop, 80s funk groove, smooth electric piano, slap bass, muted guitar chops, nostalgic rainy night mood, warm female vocal, polished retro production",
  "exclude_tags": ["trap", "distorted guitar", "growl", "edm drop", "guofeng flute"],
  "negative_prompt": "noise, clipping, lo-fi artifacts, off-key vocal",
  "params": {
    "bpm": 105,
    "key": "A minor",
    "duration_sec": 180,
    "vocal_language": "zh",
    "instrumental": false,
    "candidates": 2,
    "seed": null
  },
  "char_count": 168
}
```

## 工作流程

1. **选风格包**（低自由度）：按 `brief.genre` 取对应风格包；`sub_genre` 中的融合风格只取 1–2 个 tag 混入，不得喧宾夺主。五包速查（完整版 Wave 2 见 `references/style_tags.md`）：

   | genre_pack | 核心 tag | 乐器 tag | BPM 参考 | exclude tags | 示例提示词 |
   |---|---|---|---|---|---|
   | pop | mandarin pop, emotional ballad | piano, strings, acoustic guitar | 90–125 | growl, edm drop, atonal | "Mandarin pop ballad, heartfelt piano, soaring strings, warm vocal" |
   | guofeng | chinese traditional, guofeng | guzheng, dizi, erhu, pipa | 65–95 | trap 808, edm synth, distorted guitar | "Guofeng ballad, guzheng and dizi lead, pentatonic melody, cinematic drums" |
   | electronic | electronic, synthwave/dance | analog synth, sidechain pads, drum machine | 120–135 | acoustic folk, live band | "Melodic electronic, analog synth arps, four-on-the-floor, wide pads" |
   | hiphop | hip hop, lo-fi boom bap / trap | 808 bass, vinyl crackle, Rhodes | 75–95 | orchestral ballad, metal | "Boom bap hip hop, dusty Rhodes, vinyl crackle, deep 808, laid-back flow" |
   | city_pop | japanese city pop, 80s funk | electric piano, slap bass, muted guitar | 95–115 | trap, growl, edm drop | "Japanese city pop, 80s funk groove, e-piano, slap bass, retro sheen" |

2. **组装 style_prompt**（低自由度模板 + 高自由度选词）：按顺序拼接——核心 tag → 乐器 tag（≤4 个）→ 情绪词（自 `brief.mood` 译/写 1–2 个英文短语）→ 人声描述（性别/质感/语言）→ 制作质感词（如 retro production, modern polish）。全英文书写（生成器对英文 tag 响应更稳定），总长 **≤ 500 字符**（记入 `char_count`），不含歌词、不含歌名、不含中文标点。
3. **填 exclude_tags**：以风格包 exclude 为底，追加与 `sub_genre` 融合风格冲突的 tag；写入生成器的排除项字段（无该字段则并入 `negative_prompt`）。
4. **填 params**（低自由度）：
   - `bpm`：取 `bpm_range` 中值，四舍五入为整数。
   - `key`：照抄 `brief.key`。
   - `duration_sec`：按 `structure` 段数估算，初值 180，必须落在 `[120, 240]` 内。
   - `vocal_language`：照抄 `lyrics.language`；`instrumental`：仅当 `structure` 全部为非唱段时为 true。
   - `candidates`：恒为 2（供 track-qa 多候选择优）；`seed`：首轮 null，回环重试时沿用失败轮 seed 之外的新值。
5. **回环调整**（存在 `fix_suggestion` 时）：CLAP 风格分低 → 强化核心 tag 权重（提前、重复 1 次或加强调词），删除疑似干扰 tag，更新 exclude；时长不合格 → 增减 `duration_sec` 与结构提示；响度/削波 → 不改 prompt，改在 `negative_prompt` 加 "clipping, over-compressed" 并交给 track-qa 后处理。
6. 输出 `style_prompt.json` 并自检。

## 质量标准与自检

直接服务 **M3（CLAP 风格分优于基线）** 与 **M2（时长/响度/削波）**：

- [ ] `style_prompt` 含对应风格包全部核心 tag，且风格关键词出现在前 1/3 位置（CLAP 对前置 tag 更敏感）。
- [ ] `char_count ≤ 500`，全英文，无歌词片段。
- [ ] `exclude_tags` 非空且不含本风格核心 tag（防止自我排除）。
- [ ] `params.bpm ∈ brief.bpm_range`；`params.duration_sec ∈ [120, 240]`；`params.candidates == 2`。
- [ ] `vocal_language` 与歌词语种一致，避免人声语种错乱导致 CLAP/评审失分。

## 与其他技能的衔接

- **输入 ← music-brief / lyric-craft**：`brief.json`、`lyrics.json`；`brief_id` 原样携带。
- **输出 → 音频生成器**：`style_prompt` + `exclude_tags`/`negative_prompt` + `params`（Wave 2 由 `scripts/run_generator.py` 调用）。
- **输出 → track-qa**：`style_prompt.json` 全量，作为 CLAP 打分的文本参照。
- **输入 ← track-qa**：`route_to == "style-prompt"` 时按 `fix_suggestion` 调整。

## Wave 2 交付状态（2026-07-21 骨架已实现并冒烟通过）

- ✅ `scripts/build_style_prompt.py`：从 brief + lyrics 自动组装并校验 style_prompt.json，五风格包内置（冒烟：city_pop 样例 char_count=169，全部自检通过）。
- ✅ `scripts/run_generator.py`：MusicGen 本地生成封装（候选循环、seed/耗时落 gen_log.json）。
- ✅ `references/style_tags.md`：五风格包完整 tag 库与融合禁忌。
- ✅ `references/generator_api.md`：MusicGen 参数映射、时长限制与拼接对策、限流约定。
