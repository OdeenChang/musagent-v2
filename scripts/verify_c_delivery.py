# -*- coding: utf-8 -*-
"""C 回传验货：①抽 2 条 c1 wav 复算结构指标对口径 ②manifest 与文字汇总对账。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from evaluation.structure_metrics import analyze

C1 = Path(r"E:\MusAgent-v2\assets\c1-recipe")

# ① 抽极端两条复算：盯鞋 v4 s4201（报 0.870）、钢琴 v3 s4202（报 0.029）
wavs = sorted(C1.rglob("*.wav"))
print(f"[c1] wav count = {len(wavs)}")
for w in wavs:
    name = w.stem
    if ("盯鞋" in name and "v4" in name and "4201" in name) or \
       ("钢琴" in name and "v3" in name and "4202" in name):
        m = analyze(str(w))
        print(f"[recompute] {name}: copy%={m['repetition']['pct_frames_copypaste']:.3f} "
              f"cuts={m['boundary']['hard_cut_count']} "
              f"uniq={m['repetition']['unique_material_ratio']:.3f}")

# ② manifest 对账
mani_files = list(C1.rglob("manifest.json"))
print(f"[c1] manifest files: {[str(f) for f in mani_files]}")
if mani_files:
    data = json.loads(mani_files[0].read_text(encoding="utf-8"))
    entries = data if isinstance(data, list) else data.get("entries") or data.get("items") or list(data.values())
    if isinstance(entries, dict):
        entries = list(entries.values())
    print(f"[c1] manifest entries = {len(entries)}")
    flags = [e for e in entries if isinstance(e, dict) and (e.get("flag") or e.get("FLAG"))]
    print(f"[c1] flagged = {len(flags)}")
    # 打印前两条看字段结构
    print(json.dumps(entries[0], ensure_ascii=False)[:400])
print("DONE")
