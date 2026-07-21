# -*- coding: utf-8 -*-
"""
rhyme_check.py — 中文歌词押韵率检测（lyric-craft 技能，对应评测 M4：≥0.60）

规则（SKILL.md 工作流程第 3 步）：
- 取各行末字拼音韵母（去声调）；按十三辙简化通押表分组（references/rhyme_groups.md）；
- 相邻行或隔行韵母同组即计为押韵行；rhyme_rate = 押韵行数 / 总行数；
- 纯音乐段（intro/outro/instrumental 等无实际歌词行）不计入。

用法：
  python rhyme_check.py lyrics.json [--json]
退出码：0 = rhyme_rate ≥ 0.60；1 = 不达标；2 = 输入/依赖错误。
依赖：pypinyin（pip install pypinyin）。
"""
import argparse
import json
import re
import sys

RHYME_GROUPS = [
    {"a", "ia", "ua"},                       # 发花
    {"e", "o", "uo"},                        # 梭波
    {"ie", "üe", "ve"},                      # 乜斜
    {"i", "v", "er", "-i"},                  # 一七（含整体认读）
    {"u"},                                   # 姑苏
    {"ai", "uai"},                           # 怀来
    {"ei", "ui", "uei"},                     # 灰堆
    {"ao", "iao"},                           # 遥条
    {"ou", "iu", "iou"},                     # 油求
    {"an", "ian", "uan", "van"},             # 言前
    {"en", "in", "un", "uen", "vn"},         # 人辰
    {"ang", "iang", "uang"},                 # 江阳
    {"eng", "ing", "ueng", "ong", "iong"},   # 中东
]
INSTRUMENTAL = {"intro", "outro", "instrumental", "interlude", "prelude"}
RHYME_THRESHOLD = 0.60


def group_of(final: str) -> int:
    for i, g in enumerate(RHYME_GROUPS):
        if final in g:
            return i
    return -1


def final_of(char: str) -> str:
    from pypinyin import Style, pinyin
    py = pinyin(char, style=Style.FINALS, strict=False)
    return py[0][0] if py and py[0] else ""


def parse_sections(lyrics: dict) -> list:
    """返回 [(section_name, [行...])]；优先 sections 字段，否则解析 lyrics_text 的 [段名] 标记。"""
    if lyrics.get("sections"):
        return [(s["name"], [ln for ln in s.get("lines", []) if ln.strip()])
                for s in lyrics["sections"]]
    text = lyrics.get("lyrics_text", "")
    sections, name, buf = [], "untitled", []
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"^\[(.+?)\]", line)
        if m:
            if buf:
                sections.append((name, buf))
            name, buf = m.group(1).strip().lower(), []
            rest = line[m.end():].strip(" （）()")
            if rest:
                buf.append(rest)
        elif line and not line.startswith("（"):
            buf.append(line)
    if buf:
        sections.append((name, buf))
    return sections


def last_hanzi(line: str) -> str:
    for ch in reversed(line):
        if "一" <= ch <= "鿿":
            return ch
    return ""


def check(lyrics: dict) -> dict:
    lines_detail = []
    for sec_name, lines in parse_sections(lyrics):
        if sec_name.lower() in INSTRUMENTAL or len(lines) < 2:
            continue
        groups = []
        for ln in lines:
            ch = last_hanzi(ln)
            groups.append(group_of(final_of(ch)) if ch else -1)
        for i, ln in enumerate(lines):
            g = groups[i]
            rhymed = g != -1 and ((i > 0 and groups[i - 1] == g)
                                  or (i < len(lines) - 1 and groups[i + 1] == g)
                                  or (i > 1 and groups[i - 2] == g)
                                  or (i < len(lines) - 2 and groups[i + 2] == g))
            lines_detail.append({"section": sec_name, "line": ln,
                                 "final_group": g, "rhymed": rhymed})

    total = len(lines_detail)
    hit = sum(1 for d in lines_detail if d["rhymed"])
    rate = round(hit / total, 4) if total else 0.0
    return {"rhyme_rate": rate, "rhymed_lines": hit, "total_lines": total,
            "threshold": RHYME_THRESHOLD, "pass": rate >= RHYME_THRESHOLD,
            "lines": lines_detail}


def main() -> int:
    ap = argparse.ArgumentParser(description="中文押韵率检测")
    ap.add_argument("lyrics", help="lyrics.json 路径")
    ap.add_argument("--json", action="store_true", help="输出逐行诊断 JSON")
    args = ap.parse_args()

    try:
        lyrics = json.load(open(args.lyrics, encoding="utf-8"))
        result = check(lyrics)
    except ImportError:
        print("ERROR: 缺依赖 pypinyin，先 pip install pypinyin", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    else:
        print(f"rhyme_rate={result['rhyme_rate']} ({result['rhymed_lines']}/{result['total_lines']}) "
              f"阈值≥{RHYME_THRESHOLD} → {'PASS' if result['pass'] else 'FAIL'}", flush=True)
        for d in result["lines"]:
            mark = "✓" if d["rhymed"] else "✗"
            print(f"  {mark} [{d['section']}] {d['line']} (组{d['final_group']})", flush=True)
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
