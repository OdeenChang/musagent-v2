# -*- coding: utf-8 -*-
"""
repetition_check.py — 歌词重复度检测（lyric-craft 技能，阈值 ≤0.15）

规则（SKILL.md 工作流程第 4 步）：
- repetition_rate = 异常重复行数 / 总行数；
- chorus/hook 各次出现之间的正常重复不计入；其余完全重复的行计入。

用法：
  python repetition_check.py lyrics.json [--json]
退出码：0 = 达标；1 = 超标；2 = 输入错误。
"""
import argparse
import json
import sys
from collections import Counter

REPETITION_LIMIT = 0.15
CHORUS_NAMES = {"chorus", "hook"}


def is_chorus(name: str) -> bool:
    n = name.lower()
    return any(k in n for k in CHORUS_NAMES)


def check(lyrics: dict) -> dict:
    from rhyme_check import parse_sections  # 同目录复用段解析
    sections = parse_sections(lyrics)
    all_lines, chorus_lines = [], set()
    for sec_name, lines in sections:
        for ln in lines:
            norm = ln.strip()
            if not norm:
                continue
            all_lines.append((sec_name, norm))
            if is_chorus(sec_name):
                chorus_lines.add(norm)

    counts = Counter(ln for _, ln in all_lines)
    abnormal = []
    for sec_name, ln in all_lines:
        if counts[ln] > 1 and ln not in chorus_lines:
            abnormal.append({"section": sec_name, "line": ln, "count": counts[ln]})

    total = len(all_lines)
    rate = round(len(abnormal) / total, 4) if total else 0.0
    return {"repetition_rate": rate, "abnormal_repeats": abnormal,
            "total_lines": total, "threshold": REPETITION_LIMIT,
            "pass": rate <= REPETITION_LIMIT}


def main() -> int:
    ap = argparse.ArgumentParser(description="歌词重复度检测")
    ap.add_argument("lyrics", help="lyrics.json 路径")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        lyrics = json.load(open(args.lyrics, encoding="utf-8"))
        result = check(lyrics)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    else:
        print(f"repetition_rate={result['repetition_rate']} 阈值≤{REPETITION_LIMIT} → "
              f"{'PASS' if result['pass'] else 'FAIL'}", flush=True)
        for d in result["abnormal_repeats"]:
            print(f"  重复×{d['count']} [{d['section']}] {d['line']}", flush=True)
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
