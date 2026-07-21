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
    "guofeng": ["国风", "古风", "戏腔", "古筝", "民乐", "江湖", "江南"],
    "electronic": ["电子", "电音", "edm", "赛博", "合成器", "蹦迪", "synthwave", "氛围电子"],
    "hiphop": ["嘻哈", "说唱", "rap", "trap", "boom bap", "hip hop", "hiphop"],
    "city_pop": ["city pop", "citypop", "都市", "霓虹", "80年代", "复古", "迪斯科"],
    "pop": ["流行", "情歌", "ballad", "流行歌"],
}
DEFAULTS = {
    "pop": {"bpm_range": [90, 125], "key": "C major",
            "structure": ["intro", "verse1", "chorus1", "verse2", "chorus2", "bridge", "chorus3", "outro"]},
    "guofeng": {"bpm_range": [65, 95], "key": "D major pentatonic",
                "structure": ["intro", "verse1", "chorus1", "verse2", "chorus2", "instrumental", "chorus3", "outro"]},
    "electronic": {"bpm_range": [120, 135], "key": "A minor",
                   "structure": ["intro", "buildup", "drop", "breakdown", "drop", "outro"]},
    "hiphop": {"bpm_range": [75, 95], "key": "C minor",
               "structure": ["intro", "verse1", "hook1", "verse2", "hook2", "bridge", "hook3", "outro"]},
    "city_pop": {"bpm_range": [95, 115], "key": "A major",
                 "structure": ["intro", "verse1", "chorus1", "verse2", "chorus2", "bridge", "chorus3", "outro"]},
}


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
        "mood": ["待提炼"],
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

    r = subprocess.run([sys.executable, str(Path(__file__).parent / "validate_brief.py"),
                        str(args.out)], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip(), flush=True)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
