# -*- coding: utf-8 -*-
"""
build_brief.py — 从一句话需求半自动生成 brief.json 草稿（music-brief 技能辅助）

做的事：风格关键词归一化（五类枚举）、默认值表填充、brief_id 生成、硬指标写死。
不做的：主题/情绪的歌味提炼、歌名创意——草稿供 AI 审改后再 validate_brief.py。

用法：
  python build_brief.py "雨夜便利店里的孤独感，慢一点的中文流行歌" [--out brief.json]
退出码：0 正常（草稿必过 validate_brief.py 才算可用，脚本末尾自动校验）。
"""
import argparse
import json
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path

GENRE_KEYWORDS = {
    # 2026-07-24 M1-mini-v2 扩充：以 v1 实测误判清单（#7春节团圆/#8大漠边塞/#12健身房/#18 funk贝斯/#20敞篷沿海，
    # 见 docs/progress/m1-mini-analysis.md L1）为证据补词；实验期词表冻结，本批为 V2 合法迭代。
    "guofeng": ["国风", "古风", "戏腔", "古筝", "民乐", "江湖", "江南",
                "春节", "团圆", "年味", "大漠", "边塞", "烟雨", "婉约"],
    "electronic": ["电子", "电音", "edm", "赛博", "合成器", "蹦迪", "synthwave", "氛围电子",
                   "健身", "跑步", "音乐节"],
    "hiphop": ["嘻哈", "说唱", "rap", "trap", "boom bap", "hip hop", "hiphop"],
    "city_pop": ["city pop", "citypop", "都市", "霓虹", "80年代", "复古", "迪斯科",
                 "funk", "贝斯", "敞篷", "沿海", "海岸", "公路", "度假"],
    "pop": ["流行", "情歌", "ballad", "流行歌"],
}
DEFAULTS = {
    "pop": {"bpm_range": [90, 125], "key": "C major",
            "structure": ["intro", "verse1", "chorus1", "verse2", "chorus2", "bridge", "chorus3", "outro"]},
    "guofeng": {"bpm_range": [65, 95], "key": "D major pentatonic",
                "structure": ["intro", "verse1", "chorus1", "verse2", "chorus2", "instrumental", "chorus3", "outro"]},
    "electronic": {"bpm_range": [120, 135], "key": "A minor",
                   # 2026-07-23 修复（M1-mini plan 实测暴露）：原结构无 chorus/hook，过不了 validate_brief
                   "structure": ["intro", "buildup", "hook1", "drop", "breakdown", "hook2", "drop", "outro"]},
    "hiphop": {"bpm_range": [75, 95], "key": "C minor",
               "structure": ["intro", "verse1", "hook1", "verse2", "hook2", "bridge", "hook3", "outro"]},
    "city_pop": {"bpm_range": [95, 115], "key": "A major",
                 "structure": ["intro", "verse1", "chorus1", "verse2", "chorus2", "bridge", "chorus3", "outro"]},
}

# 2026-07-23 新增（M1-mini 无人值守链路实测）：关键词情绪抽取，命中即填入；未命中保持占位待 AI 审改。
# value 须为 build_style_prompt.MOOD_EN 已收录的中文 key，保证下游可映射为英文短语。
MOOD_KEYWORDS = {
    "孤独": "孤独", "怀旧": "怀旧", "复古": "怀旧", "热血": "热血", "狂欢": "热血",
    "治愈": "治愈", "悲伤": "悲伤", "失恋": "悲伤", "伤感": "悲伤", "emo": "悲伤",
    "甜": "甜美", "初恋": "甜美", "梦境": "甜美", "燃": "燃",
    "chill": "chill", "慵懒": "chill", "松弛": "chill", "夜驾": "chill",
    # 2026-07-24 M1-mini-v2 扩充（证据：v1 仅 7/20 注入 mood，见 m1-mini-analysis.md L2）。
    # 新 canonical 词"喜庆/苍凉/思念"须同步收录于 build_style_prompt.MOOD_EN，否则被下游 ascii 防御丢弃。
    "不舍": "悲伤", "祝福": "治愈", "温暖": "治愈", "打气": "燃",
    "豪情": "热血", "思念": "思念", "喜庆": "喜庆", "热闹": "喜庆", "年味": "喜庆",
    "苍凉": "苍凉", "乡愁": "怀旧", "飙车": "燃", "蹦迪": "燃",
    "漂浮": "chill", "失重": "chill", "再聚": "怀旧", "老家": "怀旧", "县城": "怀旧",
    "轻松": "chill", "明亮": "治愈", "整顿": "燃",
}


def detect_mood(text: str) -> list:
    t = text.lower()
    out = []
    for k, m in MOOD_KEYWORDS.items():
        if k.lower() in t and m not in out:
            out.append(m)
        if len(out) == 2:
            break
    return out or ["待提炼"]


def detect_genre(text: str) -> tuple:
    t = text.lower()
    hits = {g: sum(1 for k in kws if k in t) for g, kws in GENRE_KEYWORDS.items()}
    best = max(hits, key=hits.get)
    if hits[best] == 0:
        return "pop", f"未命中风格词，默认 pop；原话线索：{text[:30]}"
    second = sorted((v, k) for k, v in hits.items() if k != best and v > 0)
    sub = f"融合 {second[-1][1]}" if second else ""
    return best, sub


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 brief.json 草稿")
    ap.add_argument("raw_input")
    ap.add_argument("--out", type=Path, default=Path("brief.json"))
    args = ap.parse_args()

    genre, sub = detect_genre(args.raw_input)
    d = DEFAULTS[genre]
    brief = {
        "brief_id": f"brief-{datetime.now():%Y%m%d}-{uuid.uuid4().hex[:4]}",
        "raw_input": args.raw_input,
        "title_candidates": ["待定1", "待定2", "待定3"],  # AI 审改时替换
        "genre": genre,
        "sub_genre": sub or genre,
        "mood": detect_mood(args.raw_input),
        "theme": args.raw_input,
        "bpm_range": d["bpm_range"],
        "key": d["key"],
        "structure": d["structure"],
        "target_duration_sec": [120, 240],
        "target_loudness_lufs": -14,
        "target_peak_dbtp": -1,
        "language": "zh",
        "audience": "待明确",
        "scenario": "待明确",
    }
    args.out.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"草稿 → {args.out}（genre={genre}）", flush=True)
    print("注意：title_candidates/mood/audience/scenario 为占位，AI 审改后再交付下游。", flush=True)

    env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8",
           "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1"}
    r = subprocess.run([sys.executable, str(Path(__file__).parent / "validate_brief.py"),
                        str(args.out)], capture_output=True, text=True,
                       encoding="utf-8", env=env)
    out = (r.stdout or "").strip() or (r.stderr or "").strip()
    if out:
        print(out, flush=True)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
