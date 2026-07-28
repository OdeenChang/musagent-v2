# -*- coding: utf-8 -*-
"""
m0_bakeoff.py — M0 引擎打擂台批量跑测（MusAgent v2.0）

对 testset-v2 中挑出的探针条目，逐引擎生成 → 结构指标 + audio_probe → manifest。
用法（base 环境）：
    python scripts/m0_bakeoff.py --engines acestep diffrhythm --ids 4 8 12 13 17
输出：outputs/m0-bakeoff/<engine>/<id>_<scene>.wav + manifest.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))

from musagent.engines.base import GenRequest  # noqa: E402

TESTSET = ROOT / "assets" / "testset" / "testset-v2.json"
OUT = ROOT / "outputs" / "m0-bakeoff"


def load_engine(name: str):
    if name == "acestep":
        from musagent.engines.acestep.engine import AceStepEngine
        return AceStepEngine()
    if name == "diffrhythm":
        from musagent.engines.diffrhythm.engine import DiffRhythmEngine
        return DiffRhythmEngine()
    raise ValueError(name)


def evaluate(wav: Path) -> dict:
    from structure_metrics import analyze
    return analyze(str(wav))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engines", nargs="+", default=["acestep", "diffrhythm"])
    ap.add_argument("--ids", nargs="+", type=int, default=[4, 8, 12, 13, 17])
    ap.add_argument("--duration", type=int, default=180)
    args = ap.parse_args()

    items = {it["id"]: it for it in json.loads(TESTSET.read_text(encoding="utf-8"))["items"]}
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []

    for eid in args.engines:
        engine = load_engine(eid)
        ok, why = engine.available()
        print(f"[{eid}] available={ok} ({why})")
        if not ok:
            continue
        for tid in args.ids:
            it = items[tid]
            edir = OUT / eid
            edir.mkdir(parents=True, exist_ok=True)
            wav = edir / f"{tid:02d}_{it['scene']}.wav"
            if wav.exists():
                print(f"[{eid}] #{tid} {it['scene']} 已存在，跳过")
                continue
            req = GenRequest(prompt=it["clap_target"], duration_sec=args.duration, seed=it["seed"])
            print(f"[{eid}] #{tid} {it['style']}/{it['scene']} 生成中...")
            rec = {"engine": eid, "id": tid, "style": it["style"], "scene": it["scene"],
                   "seed": it["seed"], "prompt": it["clap_target"]}
            try:
                res = engine.generate(req, edir)
                # 规范文件名
                if res.audio_path != wav:
                    res.audio_path.replace(wav)
                rec.update({"wav": str(wav), "gen_seconds": res.gen_seconds,
                            "engine_meta": res.meta})
                rec["structure"] = evaluate(wav)
            except Exception:
                rec["error"] = traceback.format_exc()[-1500:]
            manifest = [m for m in manifest if not (m["engine"] == eid and m["id"] == tid)]
            manifest.append(rec)
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
            print(f"[{eid}] #{tid} done: {rec.get('gen_seconds', 'ERR')}s")
    print(f"manifest -> {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
