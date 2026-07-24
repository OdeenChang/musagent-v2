#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pop_pack_probe.py — 流行包实证固化微实验（Wave 2 方向一，2026-07-24）

背景：M1-mini 两轮实测流行包系统性失效（#2/#3/#4 两轮全 seed 近 0 分，见
docs/progress/m1-mini-v2-analysis.md W1）。本脚本对失败条目做变体对照，
参照 city_pop v2 固化流程：变体生成 → CLAP 快判 → 胜出版本回写 GENRE_PACKS。

矩阵：条目 #2/#3/#4 × 变体 A/B/C × 冻结 seed × 单候选 10s：
  A = 现版对照（编译器输出原样）
  B = 去 vocal tag（证据：city_pop R2 删人声 tag 后 CLAP 0.2441→0.5703）
  C = B + 核心词换 "mandarin pop, c-pop"（去 ballad 单一化，强中文流行锚）
判定：变体在 3 条上的 CLAP 均值最高者胜出，平局取改动小者。
诚实边界：变体设计基于音乐领域证据，不照抄 clap_target 文本（防评测过拟合）。

用法（仓库根目录或任务包根目录下）：
  python assets/baseline/pop_pack_probe.py --plan-only     # 只打印 9 任务矩阵
  python assets/baseline/pop_pack_probe.py --outdir outputs/pop-probe
输出：<outdir>/pop-probe-results.json
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = {
    "brief": ROOT / "skills/music-brief/scripts/build_brief.py",
    "style": ROOT / "skills/style-prompt/scripts/build_style_prompt.py",
    "gen": ROOT / "skills/style-prompt/scripts/run_generator.py",
    "clap": ROOT / "skills/track-qa/scripts/clap_score.py",
}
TESTSET = ROOT / "assets/baseline/testset-v1.json"
ITEM_IDS = [2, 3, 4]  # 流行包两轮系统性失败条目（v1/v2 均近 0 分）
TOKENS_PER_SEC = 51.2

VARIANTS = {
    "A": lambda p: p,  # 现版对照
    "B": lambda p: p.replace(", warm mandarin vocal", ""),  # 去 vocal（city_pop R2 证据）
    "C": lambda p: p.replace(", warm mandarin vocal", "").replace(
        "mandarin pop, emotional ballad", "mandarin pop, c-pop"),  # 去 vocal + c-pop 核心
}


def run(cmd: list, log) -> subprocess.CompletedProcess:
    log.write("$ " + " ".join(str(c) for c in cmd) + "\n")
    log.flush()
    p = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True)
    log.write(p.stdout + p.stderr + "\n")
    log.flush()
    return p


def clap_of(stdout: str):
    for line in stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line).get("clap_style_score")
            except json.JSONDecodeError:
                pass
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="流行包实证固化微实验：3 条目 × 3 变体")
    ap.add_argument("--outdir", type=Path, default=Path("outputs/pop-probe"))
    ap.add_argument("--plan-only", action="store_true", help="只编译打印矩阵，不生成/打分")
    ap.add_argument("--duration", type=float, default=10.0)
    args = ap.parse_args()

    items = {i["id"]: i for i in json.loads(TESTSET.read_text(encoding="utf-8"))["items"]}
    args.outdir.mkdir(parents=True, exist_ok=True)
    results_path = args.outdir / "pop-probe-results.json"
    results = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else {"cells": []}
    done = {(c["item_id"], c["variant"]) for c in results["cells"]}

    with open(args.outdir / "pop-probe-run.log", "a", encoding="utf-8") as log:
        log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} plan_only={args.plan_only} =====\n")
        for iid in ITEM_IDS:
            item = items[iid]
            work = args.outdir / f"item_{iid:02d}"
            work.mkdir(parents=True, exist_ok=True)

            p = run([SCRIPTS["brief"], item["instruction"], "--out", work / "brief.json"], log)
            if p.returncode != 0:
                print(f"[error] #{iid} build_brief 失败", flush=True)
                continue
            (work / "lyrics_stub.json").write_text(json.dumps({"language": "zh"}), encoding="utf-8")
            p = run([SCRIPTS["style"], work / "brief.json", work / "lyrics_stub.json",
                     "--out", work / "style_prompt_base.json"], log)
            if p.returncode != 0:
                print(f"[error] #{iid} build_style_prompt 失败", flush=True)
                continue
            base = json.loads((work / "style_prompt_base.json").read_text(encoding="utf-8"))

            for vn, tf in VARIANTS.items():
                if (iid, vn) in done:
                    print(f"[skip] #{iid} 变体{vn} 已有结果", flush=True)
                    continue
                sp = dict(base)
                sp["params"] = dict(base["params"], candidates=1, seed=item["seed"])
                sp["style_prompt"] = tf(base["style_prompt"])
                cell = {"item_id": iid, "variant": vn, "seed": item["seed"],
                        "instruction": item["instruction"], "clap_target": item["clap_target"],
                        "style_prompt": sp["style_prompt"]}
                spath = work / f"style_prompt_{vn}.json"
                spath.write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")

                if args.plan_only:
                    cell["plan_only"] = True
                    results["cells"].append(cell)
                    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"[plan] #{iid} 变体{vn}：{sp['style_prompt'][:80]}...", flush=True)
                    continue

                t0 = time.time()
                vdir = work / f"v{vn}"
                vdir.mkdir(exist_ok=True)
                p = run([SCRIPTS["gen"], spath, "--round", "1", "--outdir", vdir,
                         "--max-new-tokens", int(args.duration * TOKENS_PER_SEC)], log)
                wavs = sorted(vdir.glob("r1_c*.wav"))
                if p.returncode != 0 or not wavs:
                    cell["error"] = "run_generator 失败"
                    results["cells"].append(cell)
                    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                    continue
                cell["gen_seconds"] = round(time.time() - t0, 1)
                p = run([SCRIPTS["clap"], wavs[0], "--text", item["clap_target"]], log)
                score = clap_of(p.stdout)
                cell["clap_style_score"] = round(score, 4) if score is not None else None
                if score is None:
                    cell["error"] = "clap_score 失败"
                results["cells"].append(cell)
                results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"[run] #{iid} 变体{vn} → {cell.get('clap_style_score')}", flush=True)

    if not args.plan_only:
        scored = [c for c in results["cells"] if c.get("clap_style_score") is not None]
        agg = {}
        for c in scored:
            agg.setdefault(c["variant"], []).append(c["clap_style_score"])
        summary = {v: {"n": len(s), "mean": round(sum(s) / len(s), 4)} for v, s in sorted(agg.items())}
        order = sorted(VARIANTS)  # 平局取改动小者（字母序 = 改动量序）
        winner = max(order, key=lambda v: (summary.get(v, {}).get("mean", -9), -order.index(v))) if summary else None
        results["summary"] = {"by_variant": summary, "winner": winner,
                              "rule": "3 条均值最高者胜出，平局取改动小者"}
        results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n== pop-probe summary：{json.dumps(summary)} 胜出={winner} ==", flush=True)
    print(f"结果 → {results_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
