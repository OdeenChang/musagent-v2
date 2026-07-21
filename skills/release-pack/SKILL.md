---
name: release-pack
description: 在音频通过 track-qa 后产出发布物料包：封面图（由简报生成封面描述再出图）、作品元数据（标题/艺人名/简介/标签）、以及短视频平台/音乐平台/社交媒体三个版本的宣发文案，最终落盘 release_pack.json 与封面文件。当 track-qa verdict=="pass"、管线进入发布物料环节时使用。
---

# release-pack：合格音频 → 封面 + 元数据 + 三平台文案

## 输入

- `brief.json`（必填）：封面描述与元数据的主题来源。
- `lyrics.json`（必填）：`title`、歌词金句（文案取材）。
- `qa_report.json`（必填）：`selected_audio_path`、实测 `duration_sec`/`loudness_lufs`（写入元数据）；仅当 `verdict == "pass"` 时启动本技能，`fail` 时不产出物料。

## 输出

产出 `release_pack.json` + 封面图文件（保存于与音频相同的 `outputs/<brief_id>/` 目录）：

```json
{
  "brief_id": "brief-20250101-a1b2",
  "audio_path": "outputs/brief-20250101-a1b2/r1_c1.wav",
  "cover": {
    "cover_prompt": "a rainy midnight convenience store, neon glow on wet street, lonely figure with umbrella, 80s Japanese city pop album art, retro anime illustration style, no text",
    "cover_path": "outputs/brief-20250101-a1b2/cover.png",
    "width_px": 3000,
    "height_px": 3000
  },
  "metadata": {
    "title": "午夜关东煮",
    "artist": "MusAgent",
    "description": "一首关于雨夜便利店孤独感的 City Pop。暖黄灯牌、雨刷与凌晨三点的心跳，写给每个深夜未眠的人。",
    "tags": ["City Pop", "华语流行", "雨夜", "孤独", "深夜歌单"],
    "genre": "city_pop",
    "language": "zh",
    "duration_sec": 183,
    "loudness_lufs": -14.2,
    "explicit": false
  },
  "copy": {
    "short_video": "凌晨三点的便利店，关东煮还热着，你的城市睡了吗？🌧️ BGM《午夜关东煮》已上线，评论区留下你的深夜坐标。#深夜emo #citypop #原创音乐",
    "music_platform": "《午夜关东煮》—— 把 80 年代日系 City Pop 的霓虹，兑进华语雨夜的孤独。电钢琴与 sl bass 铺出凌晨三点的街道，人声像一杯温过的清酒。适合：独处、通勤、不想说话的第 N 个夜晚。",
    "social_media": "新歌上线｜《午夜关东煮》\n\n写这首歌时一直在想：便利店大概是城市里最温柔的孤岛。\n\nCity Pop × 华语雨夜，欢迎来听 → [链接]\n\n你凌晨三点去过便利店吗？"
  }
}
```

## 工作流程

1. **封面描述**（高自由度）：从 `brief.theme`/`mood` 提取 1 个核心画面（具象场景优先，不要抽象情绪词堆砌），拼接：场景 + 光线/色调 + 主体 + 风格锚点（对齐 `genre`，如 city_pop→retro anime illustration，guofeng→ink painting，electronic→neon 3D render）+ 构图词 + 固定尾缀 `"no text, no watermark"`。全英文，≤ 100 词。
2. **封面生成**（低自由度）：运行 `scripts/gen_cover.py --prompt "<cover_prompt>" --out cover.png --size 3000`（Wave 2 实现，封装图像生成模型）。生成后运行 `scripts/check_cover.py` 校验：正方形、边长 ∈ [1400, 3000]px、文件存在且非空。校验不过则调 prompt 重生成，最多 2 次。
3. **元数据组装**（低自由度）：
   - `title` 照抄 `lyrics.title`；`artist` 默认 `"MusAgent"`，用户有指定则用指定名。
   - `description` 模板：一句话点题（主题+风格）+ 一句场景/情绪 + 一句目标听众，40–120 字，不堆砌形容词。
   - `tags`：5–8 个，构成 = `genre` 中文名 + 1–2 个风格相关 + 1–2 个 `mood` + 1–2 个 `scenario`。
   - `duration_sec`/`loudness_lufs` 照抄 `qa_report` 实测值；`explicit` 默认 false（歌词含敏感内容时置 true）。
4. **三平台文案**（高自由度，按模板要点写）：
   - `short_video`（抖音/快手）：钩子句（提问或画面冲击，≤ 30 字）+ 歌名引导 + 互动指令 + 3–5 个 hashtag，全文 ≤ 100 字。
   - `music_platform`（网易云/QQ 音乐）：走心简介，点出风格与制作细节（可从 `style_prompt` 取乐器词翻成中文），100–200 字，不用 hashtag。
   - `social_media`（微博/小红书/X）：话题引入 + 创作小故事一句 + 试听引导 + 互动提问，≤ 200 字。
   - 共通要求：歌词金句最多引用 1 句且须原样取自 `lyrics.lyrics_text`；不出现"AI 生成"字样（平台限流风险）；不含外链占位符以外的任何 URL。
5. **落盘与校验**：运行 `scripts/validate_pack.py`（Wave 2）检查 release_pack.json 字段完整、封面文件存在、文案长度在区间内；通过后输出。

## 质量标准与自检

- [ ] 仅依据 `qa_report.verdict == "pass"` 启动；`audio_path` 与 `qa_report.selected_audio_path` 一致。
- [ ] 封面为正方形且边长 ∈ [1400, 3000]px，`cover_prompt` 含风格锚点与 "no text"。
- [ ] `metadata.duration_sec ∈ [120, 240]`、`loudness_lufs ∈ [-15, -13]`（与实测一致，不倒填目标值）。
- [ ] 三个 `copy` 版本齐全且长度分别 ≤ 100 / ≤ 200 / ≤ 200 字；金句引用与歌词原文逐字一致。
- [ ] 全文无 "AI 生成"、"由人工智能" 等字样。

## 与其他技能的衔接

- **输入 ← music-brief / lyric-craft / track-qa**：三份 JSON，`brief_id` 原样携带。
- **管线终点**：无下游；产出物（`release_pack.json` + 封面 + 音频）即为交付包。发布上传动作不在本技能范围（Wave 2 如有需要另立技能）。

## Wave 2 交付状态（2026-07-21 骨架已实现并冒烟通过）

- ✅ `scripts/gen_cover.py`：封面封装，当前支持 `--from-file` 后端（裁剪缩放 + 自动调 check_cover）；远程 API 后端待接入。
- ✅ `scripts/check_cover.py`：Pillow 校验正方形/边长 [1400,3000]/非空（冒烟：3000px 通过、800px 拦截）。
- ✅ `scripts/validate_pack.py`：字段/文案长度/违禁字样（"AI 生成"等）校验（冒烟通过）。
- ✅ `references/platform_copy_guide.md`：三平台文案细则与禁忌词表。
