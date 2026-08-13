# -*- coding: utf-8 -*-
"""
m1_batch.py — 20 条测试集全量过编排器（M1 批量验证 + M2 盲听候选池）

每条：instruction → orchestrator.loop（独立 outdir + decision_log）。
单条失败不阻断批次（如实记录进 summary）。结尾打印汇总表。
"""
from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from musagent.orchestrator import loop as orch_loop  # noqa: E402

TESTSET = REPO / "assets" / "testset" / "testset-v2.json"
OUT_ROOT = REPO / "outputs" / "m1-batch"


def main() -> int:
    items = json.loads(TESTSET.read_text(encoding="utf-8"))["items"]
    only = {int(x) for x in sys.argv[1:]} if len(sys.argv) > 1 else None
    summary = []
    for it in items:
        if only and it["id"] not in only:
            continue
        name = f"{it['id']:02d}_{it['scene']}"
        outdir = OUT_ROOT / name
        t0 = time.time()
        rec = {"id": it["id"], "style": it["style"], "scene": it["scene"]}
        try:
            m = orch_loop.run(it["instruction"], outdir, seed=it["seed"])
            chosen = next(a for a in m["attempts"] if a["round"] == m["chosen_round"])
            rec.update({
                "ok": True,
                "rounds": len(m["attempts"]),
                "chosen_round": m["chosen_round"],
                "copy_pct": chosen["metrics"]["copy_pct"],
                "overall_pass": m["probe"]["overall_pass"],
                "final_wav": m["final_wav"],
            })
        except Exception as e:  # noqa: BLE001 — 批次精神：如实记录，不阻断
            rec.update({"ok": False, "error": str(e)[:300],
                        "trace": traceback.format_exc()[-500:]})
        rec["wall_min"] = round((time.time() - t0) / 60, 1)
        summary.append(rec)
        print(f"[{rec['id']:02d}] {it['style']}/{it['scene']}: "
              f"{'OK' if rec.get('ok') else 'FAIL'} "
              f"rounds={rec.get('rounds', '-')} copy%={rec.get('copy_pct', '-')} "
              f"pass={rec.get('overall_pass', '-')} ({rec['wall_min']}min)",
              flush=True)
        # 每条落一次盘，中途崩了也有半成品
        (OUT_ROOT / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    n_ok = sum(1 for r in summary if r.get("ok"))
    n_pass = sum(1 for r in summary if r.get("overall_pass"))
    print(f"\n批次完成：{n_ok}/{len(summary)} 成功，{n_pass} 条硬指标全过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
