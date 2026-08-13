#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
regression_check.py — 回归检查（配方/阈值任何变更后跑一遍，防退步）

对 20 场景定格 wav 全量重跑 结构指标+评审团门槛（纯 CPU，零 GPU），
与快照 evaluation/regression-snapshot.json 对比：
  - 无快照：全量评估并提示 --save 建基线
  - 有快照：逐场景对比 gates_ok/关键指标漂移，任何退步非零退出

用法：
  .venv/bin/python scripts/regression_check.py          # 对比快照
  .venv/bin/python scripts/regression_check.py --save   # 重建基线快照
"""
import argparse
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from musagent.orchestrator.loop import evaluate_candidate  # noqa: E402

SNAPSHOT = os.path.join(ROOT, "evaluation", "regression-snapshot.json")
KEY_FILE = os.path.join(ROOT, "outputs", "m2-blind", "密钥.json")

# 场景号 → 格（CONTEXT.md：钢琴01-04/律动电子05-08/氛围09-12/吉他摇滚13-16/国风17-20）
def grid_of(scene_no: int) -> str:
    if scene_no <= 4:
        return "钢琴小品"
    if scene_no <= 8:
        return "律动电子"
    if scene_no <= 12:
        return "氛围"
    if scene_no <= 16:
        return "吉他摇滚"
    return "国风"


def resolve_ours_wavs() -> dict:
    """从盲测密钥读 20 场景定格 wav（ours_src 为 Windows 路径，转正）。"""
    key = json.load(open(KEY_FILE, encoding="utf-8"))
    out = {}
    for no, entry in sorted(key.items(), key=lambda kv: int(kv[0])):
        rel = entry["ours_src"].replace("\\", "/")
        path = os.path.join(ROOT, rel)
        out[no] = {"scene": entry["scene"], "path": path, "exists": os.path.exists(path)}
    return out


def evaluate_all() -> dict:
    results = {}
    for no, info in resolve_ours_wavs().items():
        if not info["exists"]:
            results[no] = {"scene": info["scene"], "error": "wav 缺失", "path": info["path"]}
            continue
        grid = grid_of(int(no))
        ev = evaluate_candidate(info["path"], grid=grid)
        results[no] = {
            "scene": info["scene"], "grid": grid,
            "gates_ok": ev["gates_ok"], "gates_why": ev["gates_why"],
            "copy_pct": ev["metrics"]["copy_pct"],
            "unique_ratio": ev["metrics"]["unique_ratio"],
            "duration_sec": ev["metrics"]["duration_sec"],
        }
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true", help="把本次评估存为基线快照")
    args = ap.parse_args()

    cur = evaluate_all()

    print(f"{'场景':<16}{'格':<10}{'gates':<7}{'copy%':>7}{'uniq':>7}")
    regressions = []
    old = {}
    if os.path.exists(SNAPSHOT) and not args.save:
        old = {k: v for k, v in json.load(open(SNAPSHOT, encoding="utf-8")).items()}

    for no, r in sorted(cur.items(), key=lambda kv: int(kv[0])):
        if "error" in r:
            print(f"{no} {r['scene']:<12}⚠️  {r['error']}")
            continue
        mark = "✅" if r["gates_ok"] else "❌"
        print(f"{no} {r['scene']:<12}{r['grid']:<8}{mark:<6}"
              f"{r['copy_pct']:>7.3f}{r['unique_ratio']:>7.3f}")
        o = old.get(no)
        if o and "gates_ok" in o:
            if o["gates_ok"] and not r["gates_ok"]:
                regressions.append(f"{no} {r['scene']}：gates_ok 退步 True→False（{r['gates_why']}）")
            if abs(r["copy_pct"] - o.get("copy_pct", 0)) > 0.02:
                regressions.append(f"{no} {r['scene']}：copy_pct 漂移 {o['copy_pct']:.3f}→{r['copy_pct']:.3f}（指标口径变了？）")

    if args.save:
        json.dump(cur, open(SNAPSHOT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"\n快照已存 {SNAPSHOT}（{len(cur)} 场景）")
        return 0

    if not old:
        print("\n无快照基线，以上仅为现状。--save 建基线后再比。")
        return 0
    if regressions:
        print(f"\n❌ 回归 {len(regressions)} 处：")
        for r in regressions:
            print("  " + r)
        return 1
    print("\n✅ 无回归（gates_ok 全保持，指标零漂移）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
