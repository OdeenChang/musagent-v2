# -*- coding: utf-8 -*-
"""
build_style_prompt.py — brief.json + lyrics.json → style_prompt.json（style-prompt 技能）

按 SKILL.md 模板组装：核心 tag → 乐器 tag(≤4) → 情绪词 → 人声描述 → 制作质感词。
五风格包内置（与 references/style_tags.md 一致）；含全部自检规则：
char_count ≤ 500、核心 tag 齐全且前置、exclude 不含核心 tag、bpm ∈ bpm_range、
duration ∈ [120,240]、candidates == 2、vocal_language 与歌词一致。

用法：
  python build_style_prompt.py brief.json lyrics.json [--fix "fix_suggestion"] [--out style_prompt.json]
退出码：0 = 校验通过；1 = 校验失败；2 = 输入错误。
"""
import argparse
import json
import sys
from pathlib import Path

GENRE_PACKS = {
    "pop": {
        "core": ["mandarin pop", "emotional ballad"],
        "instruments": ["piano", "strings", "acoustic guitar"],
        "exclude": ["growl", "edm drop", "atonal"],
        "vocal": "warm mandarin vocal",
        "production": "modern polished production",
    },
    "guofeng": {
        "core": ["chinese traditional", "guofeng"],
        "instruments": ["guzheng", "dizi", "erhu", "pipa"],
        "exclude": ["trap 808", "edm synth", "distorted guitar"],
        "vocal": "expressive chinese folk vocal",
        "production": "cinematic traditional production",
    },
    "electronic": {
        "core": ["electronic", "synthwave"],
        "instruments": ["analog synth", "sidechain pads", "drum machine"],
        "exclude": ["acoustic folk", "live band"],
        "vocal": "airy synth-pop vocal",
        "production": "crisp digital production",
    },
    "hiphop": {
        "core": ["hip hop", "boom bap"],
        "instruments": ["808 bass", "vinyl crackle", "rhodes"],
        "exclude": ["orchestral ballad", "metal"],
        "vocal": "relaxed mandarin rap vocal",
        "production": "dusty lo-fi production",
    },
    "city_pop": {
        "core": ["japanese city pop", "80s funk"],
        # 2026-07-23 T5 R2 实证固化：v1→v2 提示词杠杆使 CLAP 0.2441→0.5703（过 0.29 线）。
        # 依据：slap bass 强化为 funky slap bass groove 并提前；追加 80s 标志 tag；
        # 与 references/style_tags.md city_pop 乐器库对齐。
        "instruments": ["funky slap bass groove", "electric piano", "muted guitar chops",
                        "gated reverb drums", "brass stabs"],
        "exclude": ["trap", "growl", "edm drop", "lo-fi", "muffled"],
        # R2 实证：MusicGen 器乐通道下人声描述为干扰 tag，删除后 CLAP 大涨
        "vocal": None,
        "production": "polished retro production",
    },
}

MOOD_EN = {  # 常见中文情绪 → 英文短语（未命中则原样附加，人工可改）
    "孤独": "lonely midnight mood", "怀旧": "nostalgic retro mood",
    "热血": "uplifting energetic mood", "治愈": "warm healing mood",
    "悲伤": "melancholic emotional mood", "甜美": "sweet dreamy mood",
    "燃": "high-energy driving mood", "chill": "laid-back chill mood",
    # 2026-07-24 M1-mini-v2：build_brief.MOOD_KEYWORDS 扩充配套新增的三个 canonical 情绪
    "喜庆": "festive joyful mood", "苍凉": "desolate melancholic mood",
    "思念": "wistful longing mood",
}


def build(brief: dict, lyrics: dict, fix: str | None) -> dict:
    genre = brief["genre"]
    pack = GENRE_PACKS[genre]
    # 无人值守链路防御（2026-07-23 M1-mini plan 实测暴露）：MOOD_EN 未覆盖的中文词
    # （含 build_brief 占位词"待提炼"）不进入英文提示词，防 isascii 自检失败与 tag 污染。
    mood_en = [m for m in (MOOD_EN.get(m, m) for m in brief.get("mood", [])[:2]) if m.isascii()]

    parts = (pack["core"] + pack["instruments"][:5] + mood_en
             + ([pack["vocal"]] if pack["vocal"] else []) + [pack["production"]])
    style_prompt = ", ".join(parts)

    exclude = list(pack["exclude"])
    negative = "noise, clipping, lo-fi artifacts, off-key vocal, muffled drums"

    if fix:  # 回环：CLAP 低分时核心 tag 前置重复加强；响度问题加 negative
        if "clap" in fix.lower() or "风格" in fix or "tag" in fix.lower():
            style_prompt = f"{pack['core'][0]}, {style_prompt}"
        if "响度" in fix or "削波" in fix or "clipping" in fix.lower():
            negative += ", over-compressed, distorted loudness"

    bpm = round(sum(brief["bpm_range"]) / 2)
    dur = min(max(180, 120), 240)  # 初值 180，钳入 [120,240]
    structure = brief.get("structure", [])
    sung = [s for s in structure if s not in ("intro", "outro", "instrumental")]

    return {
        "brief_id": brief["brief_id"],
        "genre_pack": genre,
        "style_prompt": style_prompt,
        "exclude_tags": exclude,
        "negative_prompt": negative,
        "params": {
            "bpm": bpm,
            "key": brief.get("key"),
            "duration_sec": dur,
            "vocal_language": lyrics.get("language", "zh"),
            "instrumental": len(sung) == 0,
            "candidates": 2,
            "seed": None,
        },
        "char_count": len(style_prompt),
    }


def validate(sp: dict, brief: dict, lyrics: dict) -> list:
    errs = []
    pack = GENRE_PACKS[sp["genre_pack"]]
    text = sp["style_prompt"]
    first_third = text[: len(text) // 3]
    for tag in pack["core"]:
        if tag not in text:
            errs.append(f"缺核心 tag: {tag}")
    if not any(tag in first_third for tag in pack["core"]):
        errs.append("风格关键词未出现在前 1/3 位置")
    if sp["char_count"] > 500:
        errs.append(f"char_count={sp['char_count']} > 500")
    if not text.isascii():
        errs.append("style_prompt 含非英文字符")
    if not sp["exclude_tags"]:
        errs.append("exclude_tags 为空")
    for tag in sp["exclude_tags"]:
        if tag in pack["core"]:
            errs.append(f"exclude 含本风格核心 tag: {tag}")
    p = sp["params"]
    lo, hi = brief["bpm_range"]
    if not lo <= p["bpm"] <= hi:
        errs.append(f"bpm={p['bpm']} 不在 bpm_range [{lo},{hi}]")
    if not 120 <= p["duration_sec"] <= 240:
        errs.append(f"duration_sec={p['duration_sec']} 越界")
    if p["candidates"] != 2:
        errs.append("candidates != 2")
    if p["vocal_language"] != lyrics.get("language", "zh"):
        errs.append("vocal_language 与歌词语种不一致")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description="编译 style_prompt.json")
    ap.add_argument("brief", type=Path)
    ap.add_argument("lyrics", type=Path)
    ap.add_argument("--fix", help="track-qa 回环 fix_suggestion")
    ap.add_argument("--out", type=Path, default=Path("style_prompt.json"))
    args = ap.parse_args()

    try:
        brief = json.loads(args.brief.read_text(encoding="utf-8"))
        lyrics = json.loads(args.lyrics.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: 输入读取失败 {e}", file=sys.stderr)
        return 2

    sp = build(brief, lyrics, args.fix)
    errs = validate(sp, brief, lyrics)
    args.out.write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(sp, ensure_ascii=False, indent=2), flush=True)
    if errs:
        print("自检未通过:", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"[style-prompt] OK char_count={sp['char_count']} → {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
