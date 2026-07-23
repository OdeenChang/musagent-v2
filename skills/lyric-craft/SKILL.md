---
name: lyric-craft
description: 按 music-brief 产出的 brief.json 创作带结构标注的完整歌词，并对押韵率（≥60%）、重复度、主题一致性（LLM 评审 ≥4/5）做自检，不合格自动重写最多 2 次。当创作管线进入歌词创作环节、收到 brief.json 时使用；也在 track-qa 归因 route_to=="lyric-craft"（CLAP 风格分低归因于歌词）时按 fix_suggestion 重写。
---

# lyric-craft：创作简报 → 结构化歌词

## 输入

- `brief.json`（必填）：music-brief 的完整输出。关键字段：`theme`、`mood`、`genre`、`structure`、`language`、`title_candidates`。
- `fix_suggestion`（可选）：track-qa 回环时的 `failure_attribution.fix_suggestion`，指出歌词层面的具体问题（如"用词与 city_pop 风格不符，口语过多"）。

## 输出

产出 `lyrics.json`：

```json
{
  "brief_id": "brief-20250101-a1b2",
  "title": "午夜关东煮",
  "language": "zh",
  "lyrics_text": "[intro]\n（雨声，便利店门铃）\n\n[verse1]\n……\n\n[chorus1]\n……",
  "sections": [
    {"name": "verse1", "lines": ["暖黄灯牌亮到凌晨三点", "雨刷划过空荡的街"]},
    {"name": "chorus1", "lines": ["……"]}
  ],
  "metrics": {
    "rhyme_rate": 0.72,
    "repetition_rate": 0.08,
    "theme_score": 4.5
  },
  "self_check": {
    "rhyme_pass": true,
    "repetition_pass": true,
    "theme_pass": true,
    "structure_pass": true
  },
  "revision_count": 1,
  "status": "pass"
}
```

- `lyrics_text` 是交付给生成器的完整文本：每段以 `[段名]` 开头，段名必须与 `brief.structure` 逐项对应；纯音乐段（intro/outro/instrumental）可只保留段名加一句氛围提示。
- `title` 从 `brief.title_candidates` 中选定 1 个（可微调，需贴合歌词实际内容）。
- `status`：`pass` = 三项自检全过；`best_effort` = 重写 2 次后仍未全过，交付分数最高的一版；`fail` = 连结构都无法满足（极少）。

## 工作流程

1. **定韵脚与口吻**（高自由度）：按 `genre` 选韵式——pop/city_pop 用一韵到底或 ABAB；guofeng 用平水韵感的宽韵（ang/iang、ou/iu 通押）；hiphop 用多押与句内韵。口吻贴合 `mood` 与 `audience`，意象直接取自 `theme`，避免陈词（"月亮代表我的心"类）与生造词。
2. **逐段创作**（高自由度）：按 `brief.structure` 顺序写。verse 叙事推进，chorus 只承载 1 个核心记忆点（hook 句 ≤ 15 字，全曲重复不变），bridge 提供视角或情绪转折。行长控制在 5–14 字/句（中文），每段 2–8 行；按 `target_duration_sec` 估算总量：120–240s 歌曲对应正文约 25–60 行，不要超写。
3. **押韵率自检**（低自由度）：运行 `scripts/rhyme_check.py lyrics.json`（Wave 2 实现）。定义：对每段歌词，取各行末字拼音韵母（去声调），ang/iang/uang、an/uan、ou/iu、en/in/un 视为通押；相邻行或隔行构成韵脚即计为押韵行；`rhyme_rate = 押韵行数 / 总行数`（不计纯音乐段）。阈值 **≥ 0.60**。
4. **重复度自检**（低自由度）：`repetition_rate = 重复行数 / 总行数`，chorus 各次出现之间的正常重复不计入，其余完全重复的行计入。阈值 **≤ 0.15**。
5. **主题一致性评审**（低自由度调用、高自由度评审）：用 LLM-as-judge 提示词（Wave 2：`references/theme_judge_prompt.md`）对歌词 vs `theme`/`mood` 打 1–5 分，阈值 **≥ 4**。评审只输出分数 + 一句理由。
6. **重写循环**：任一项不过 → 定位最弱段落重写（韵差改韵脚、重复高改措辞、主题偏改意象），全曲最多重写 **2 次**（共 3 版）。每次重写更新 `revision_count` 与 `metrics`。
7. **回环重写**（存在 `fix_suggestion` 时）：只针对被点名问题修改，保留上一版韵脚体系，`revision_count` 从 0 重计。
8. 输出校验通过的 `lyrics.json`。

## 质量标准与自检

对应评测指标 **M4（押韵率 ≥ 60%、LLM 主题评审 ≥ 4/5、片段查重）**：

- [ ] `metrics.rhyme_rate ≥ 0.60` 且 `self_check.rhyme_pass == true`。
- [ ] `metrics.theme_score ≥ 4` 且 `self_check.theme_pass == true`。
- [ ] `metrics.repetition_rate ≤ 0.15`。
- [ ] `sections` 的段名集合与顺序 == `brief.structure`（`self_check.structure_pass`）。
- [ ] hook 句在所有 chorus 中逐字一致。
- [ ] 无 placeholder、无未展开的"……"行。
- [ ] **查重自检**：运行 `scripts/dedup_check.py lyrics.json`，对常见歌词语料做 8 字滑窗片段比对，`dup_rate ≤ 0.10`（暂定阈值，待 V2 全量校准）；命中知名歌曲片段时改写对应行，防无意复刻。

## 与其他技能的衔接

- **输入 ← music-brief**：`brief.json`；`brief_id` 原样携带到输出。
- **输出 → style-prompt**：`lyrics.json` 全量（`lyrics_text` 供生成器，`title`/`language` 供元数据）。
- **输出 → track-qa**：`lyrics.json` 全量（归因分析时对照歌词与风格）。
- **输入 ← track-qa**：`route_to == "lyric-craft"` 时按 `fix_suggestion` 重写并重新自检。

## Wave 2 交付状态（2026-07-21 骨架已实现并冒烟通过）

- ✅ `scripts/rhyme_check.py`：pypinyin 取韵母 + 十三辙通押表 + 逐行诊断（冒烟：差韵词 0.5 判 FAIL，改韵后 0.83 判 PASS，双向正确）。
- ✅ `scripts/repetition_check.py`：重复行统计，chorus/hook 正常重复豁免（冒烟：0.0 判 PASS）。
- ✅ `scripts/dedup_check.py`（2026-07-23）：8 字滑窗 n-gram 对常见歌词语料（`references/common_lyrics_corpus.txt`，60 条高传唱度片段，方法验证级小样本、可扩展）做片段查重，`dup_rate ≤ 0.10` 暂定阈值；双向冒烟：T5 真实歌词 0/203 字符命中 **PASS**，含「夜空中最亮的星」夹具 dup_rate=0.22 判 **FAIL** 且命中片段正确定位。
- ✅ `references/theme_judge_prompt.md`：LLM 主题评审提示词（1-5 分锚点 + 两行输出格式）。
- ✅ `references/rhyme_groups.md`：十三辙简化通押韵部表。
