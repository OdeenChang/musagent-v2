# -*- coding: utf-8 -*-
"""
validate_brief.py — brief.json schema 校验器（music-brief 技能）

校验规则（SKILL.md 质量标准，零依赖实现）：
- 全字段存在且类型正确；genre ∈ 五类枚举；
- bpm_range 两元素且低<高；structure 段名取自白名单、chorus/hook ≥2 次；
- 硬指标写死值逐项核对：target_duration_sec==[120,240]、
  target_loudness_lufs==-14、target_peak_dbtp==-1；
- title_candidates 恰好 3 个。

用法：python validate_brief.py brief.json
退出码：0 = 通过；1 = 校验失败（逐条打印原因）；2 = 无法解析。
"""
import json
import sys

GENRES = {"pop", "guofeng", "electronic", "hiphop", "city_pop"}
SECTION_WHITELIST = {"intro", "verse1", "verse2", "chorus1", "chorus2", "chorus3",
                     "bridge", "hook", "hook1", "hook2", "hook3", "buildup", "drop",
                     "breakdown", "instrumental", "outro", "pre-chorus"}

REQUIRED = {
    "brief_id": str, "raw_input": str, "title_candidates": list,
    "genre": str, "sub_genre": str, "mood": list, "theme": str,
    "bpm_range": list, "key": str, "structure": list,
    "target_duration_sec": list, "target_loudness_lufs": (int, float),
    "target_peak_dbtp": (int, float), "language": str,
    "audience": str, "scenario": str,
}


def validate(brief: dict) -> list:
    errs = []
    for field, typ in REQUIRED.items():
        if field not in brief:
            errs.append(f"缺字段: {field}")
        elif not isinstance(brief[field], typ):
            errs.append(f"{field} 类型错误（期望 {typ}）")
    if errs:
        return errs

    if brief["genre"] not in GENRES:
        errs.append(f"genre={brief['genre']!r} 不在枚举 {sorted(GENRES)}")
    bpm = brief["bpm_range"]
    if len(bpm) != 2 or not all(isinstance(x, (int, float)) for x in bpm) or bpm[0] >= bpm[1]:
        errs.append(f"bpm_range 须为 [低, 高] 且低<高，实际 {bpm}")
    bad = [s for s in brief["structure"] if s not in SECTION_WHITELIST]
    if bad:
        errs.append(f"structure 含白名单外段名: {bad}")
    hooks = sum(1 for s in brief["structure"] if s.startswith(("chorus", "hook")))
    if hooks < 2:
        errs.append(f"chorus/hook 至少出现 2 次，实际 {hooks} 次")
    if brief["target_duration_sec"] != [120, 240]:
        errs.append(f"target_duration_sec 须恒为 [120, 240]，实际 {brief['target_duration_sec']}")
    if brief["target_loudness_lufs"] != -14:
        errs.append(f"target_loudness_lufs 须恒为 -14，实际 {brief['target_loudness_lufs']}")
    if brief["target_peak_dbtp"] != -1:
        errs.append(f"target_peak_dbtp 须恒为 -1，实际 {brief['target_peak_dbtp']}")
    if len(brief["title_candidates"]) != 3:
        errs.append(f"title_candidates 须恰好 3 个，实际 {len(brief['title_candidates'])}")
    return errs


def main() -> int:
    if len(sys.argv) != 2:
        print("用法: python validate_brief.py brief.json", file=sys.stderr)
        return 2
    try:
        brief = json.load(open(sys.argv[1], encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: JSON 解析失败 {e}", file=sys.stderr)
        return 2
    errs = validate(brief)
    if errs:
        print("brief.json 校验未通过:", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("brief.json 校验通过 ✓", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
