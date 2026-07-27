# -*- coding: utf-8 -*-
"""一次性誊录脚本：pop_fix_v2_probe.py 的 clap_of 无法解析 clap_score.py 的多行 JSON
（与 2026-07-26 pop_pack_probe.py 已修问题同款）。CLAP 实际全部跑成、分数在 run.log，
本脚本从 log 原样誊录进 results.json，不重跑生成、不改包内任何文件。"""
import json
import re

LOG = "outputs/pop-fix-v2/pop-fix-v2-run.log"
RES = "outputs/pop-fix-v2/pop-fix-v2-results.json"

log = open(LOG, encoding="utf-8").read()
blocks = re.findall(r'\{[^{}]*"clap_style_score"[^{}]*\}', log)
scores = {}
for b in blocks:
    d = json.loads(b)
    parts = re.split(r"[\\/]+", d["audio_path"])
    item = next(int(p[5:]) for p in parts if p.startswith("item_"))
    variant = next(p[1:] for p in parts if re.fullmatch(r"v[A-Z0-9]+", p))
    scores[(item, variant)] = d["clap_style_score"]

r = json.load(open(RES, encoding="utf-8"))
n = 0
for c in r["cells"]:
    key = (c["item_id"], c["variant"])
    if key in scores:
        c["clap_style_score"] = scores[key]
        c.pop("error", None)
        c["score_source"] = "transcribed from run.log (probe clap_of multi-line JSON parse bug)"
        n += 1
json.dump(r, open(RES, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"誊录 {n}/{len(r['cells'])} 格；log 块数 {len(blocks)}")
