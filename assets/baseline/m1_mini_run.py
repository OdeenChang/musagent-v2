#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
m1_mini_run.py — M1-mini 摸底：20 条测试集 × 10s 片段 × n 候选（Wave 2 方向一）

目的：在 V2 全量整曲（每条约 1–1.5h）排期前，用低成本片段快速估计端到端成功率
主指标：clap_style_score ≥ 0.29（M3 校准线，见 skills/track-qa/references/baseline_clap.md）
链路（无人工干预，M1 口径）：instruction → build_brief → build_style_prompt
  → run_generator（musicgen-medium，10s≈512 tokens）→ audio_probe → clap_score
候选选优（2026-07-24 v2）：--candidates N（默认 2），逐候选 CLAP 取最高分判 item_pass；
  c1 固定用测试集冻结 seed（run_generator 约定 seed=base+i），与 v1 单候选同口径可比。
断点续跑：结果 JSON 中已有的 item 自动跳过；--plan-only 不加载 torch，仅编译并打印计划。

用法（仓库根目录或任务包根目录下）：
  python assets/baseline/m1_mini_run.py --plan-only
  python assets/baseline/m1_mini_run.py --outdir outputs/m1-mini [--limit 5] [--duration 10] [--candidates 2]
输出：  <outdir>/m1-mini-results.json（逐条含 candidates 明细 + summary）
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
    "probe": ROOT / "skills/track-qa/scripts/audio_probe.py",
    "clap": ROOT / "skills/track-qa/scripts/clap_score.py",
}
TESTSET = ROOT / "assets/baseline/testset-v1.json"
CLAP_THRESHOLD = 0.29  # T3 基线校准（均值 0.0991 + 1σ = 0.2900），2026-07-23
TOKENS_PER_SEC = 51.2  # musicgen-medium：1536 tokens ≈ 30s


def run(cmd: list, log) -> subprocess.CompletedProcess:
    log.write("$ " + " ".join(str(c) for c in cmd) + "\n")
    log.flush()
    p = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True)
    log.write(p.stdout + p.stderr + "\n")
    log.flush()
    return p


def load_results(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"items": [], "summary": None}


def save_results(path: Path, data: dict):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def process_item(item: dict, args, outdir: Path, log) -> dict:
    iid, work = item["id"], outdir / f"item_{item['id']:02d}"
    work.mkdir(parents=True, exist_ok=True)
    rec = {"id": iid, "style": item["style"], "scene": item["scene"],
           "instruction": item["instruction"], "clap_target": item["clap_target"],
           "seed": item["seed"], "duration_sec": args.duration}
    t0 = time.time()

    p = run([SCRIPTS["brief"], item["instruction"], "--out", work / "brief.json"], log)
    if p.returncode != 0:
        rec.update(error="build_brief 失败", item_pass=False)
        return rec
    brief = json.loads((work / "brief.json").read_text(encoding="utf-8"))
    rec["brief_genre"] = brief.get("genre")

    (work / "lyrics_stub.json").write_text(json.dumps({"language": "zh"}), encoding="utf-8")
    p = run([SCRIPTS["style"], work / "brief.json", work / "lyrics_stub.json",
             "--out", work / "style_prompt.json"], log)
    if p.returncode != 0:
        rec.update(error="build_style_prompt 失败", item_pass=False)
        return rec
    sp = json.loads((work / "style_prompt.json").read_text(encoding="utf-8"))
    sp["params"]["candidates"] = args.candidates  # v2：n=2 候选 CLAP 选优；c1 用冻结 seed 与 v1 可比
    sp["params"]["seed"] = item["seed"]       # 测试集冻结 seed，逐轮可比
    (work / "style_prompt.json").write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")
    rec["style_prompt"] = sp["style_prompt"]

    if args.plan_only:
        rec.update(plan_only=True, item_pass=None)
        return rec

    tokens = int(args.duration * TOKENS_PER_SEC)
    p = run([SCRIPTS["gen"], work / "style_prompt.json", "--round", "1",
             "--outdir", work, "--max-new-tokens", tokens], log)
    wavs = sorted(work.glob("r1_c*.wav"))
    if p.returncode != 0 or not wavs:
        rec.update(error="run_generator 失败", item_pass=False)
        return rec
    rec["gen_seconds"] = round(time.time() - t0, 1)

    # v2：逐候选 probe + CLAP，取最高分者为本条结果；全部候选明细留痕
    cands = []
    for n, wav in enumerate(wavs, start=1):
        crec = {"candidate": n, "wav": str(wav.relative_to(outdir)),
                "seed": item["seed"] + n - 1}  # run_generator 约定：seed=base+i
        p = run([SCRIPTS["probe"], wav, "--json", work / f"probe_c{n}.json"], log)
        if (work / f"probe_c{n}.json").exists():
            crec["probe"] = json.loads((work / f"probe_c{n}.json").read_text(encoding="utf-8"))
        p = run([SCRIPTS["clap"], wav, "--text", item["clap_target"]], log)
        score = None
        for line in p.stdout.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    score = json.loads(line).get("clap_style_score")
                except json.JSONDecodeError:
                    pass
        if score is None:
            crec["error"] = "clap_score 失败"
        else:
            crec["clap_style_score"] = round(score, 4)
            crec["clap_pass"] = score >= CLAP_THRESHOLD
        cands.append(crec)

    scored = [c for c in cands if c.get("clap_style_score") is not None]
    rec["candidates"] = cands
    if not scored:
        rec.update(error="全部候选 clap_score 失败", item_pass=False)
        return rec
    best = max(scored, key=lambda c: c["clap_style_score"])
    rec["wav"] = best["wav"]
    rec["probe"] = best.get("probe")  # 片段响度仅供参考，mini 不作判定
    rec["clap_style_score"] = best["clap_style_score"]
    rec["clap_pass"] = best["clap_pass"]
    rec["item_pass"] = best["clap_pass"]  # mini 唯一判定项（片段硬指标无意义）
    rec["best_candidate"] = best["candidate"]
    c1 = next((c for c in scored if c["candidate"] == 1), None)
    if c1:
        rec["clap_c1_score"] = c1["clap_style_score"]  # c1=冻结 seed，与 v1 同口径可比
    return rec


def summarize(items: list) -> dict:
    done = [r for r in items if r.get("item_pass") is not None]
    passed = [r for r in done if r["item_pass"]]
    by_style = {}
    for r in done:
        s = by_style.setdefault(r["style"], {"n": 0, "pass": 0})
        s["n"] += 1
        s["pass"] += int(r["item_pass"])
    out = {"total": len(done), "pass": len(passed),
           "pass_rate": round(len(passed) / len(done), 4) if done else None,
           "clap_threshold": CLAP_THRESHOLD, "by_style": by_style}
    # v2 附：c1（冻结 seed，v1 同口径）单独过线率——隔离"n 候选选优"本身的增益
    c1 = [r["clap_c1_score"] for r in done if r.get("clap_c1_score") is not None]
    if c1:
        out["c1_pass_rate"] = round(sum(s >= CLAP_THRESHOLD for s in c1) / len(c1), 4)
        out["c1_n"] = len(c1)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="M1-mini 摸底：20 条 × 10s 片段")
    ap.add_argument("--outdir", type=Path, default=Path("outputs/m1-mini"))
    ap.add_argument("--plan-only", action="store_true", help="只编译打印计划，不生成/打分")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（0=全部）")
    ap.add_argument("--duration", type=float, default=10.0, help="片段秒数，默认 10")
    ap.add_argument("--candidates", type=int, default=2,
                    help="每条候选数，v2 起默认 2（CLAP 选优）；v1 摸底时为 1")
    args = ap.parse_args()

    testset = json.loads(TESTSET.read_text(encoding="utf-8"))["items"]
    if args.limit:
        testset = testset[: args.limit]
    args.outdir.mkdir(parents=True, exist_ok=True)
    results_path = args.outdir / "m1-mini-results.json"
    results = load_results(results_path)
    done_ids = {r["id"] for r in results["items"]}

    with open(args.outdir / "m1-mini-run.log", "a", encoding="utf-8") as log:
        log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} plan_only={args.plan_only} =====\n")
        for item in testset:
            if item["id"] in done_ids:
                print(f"[skip] #{item['id']} 已有结果", flush=True)
                continue
            print(f"[run] #{item['id']} {item['style']}·{item['scene']}", flush=True)
            rec = process_item(item, args, args.outdir, log)
            results["items"].append(rec)
            save_results(results_path, results)
            print(f"  → {rec.get('clap_style_score', rec.get('error', 'planned'))}", flush=True)

    results["summary"] = summarize(results["items"])
    save_results(results_path, results)
    s = results["summary"]
    print(f"\n== M1-mini summary：{s['pass']}/{s['total']} 过线（CLAP≥{CLAP_THRESHOLD}），"
          f"pass_rate={s['pass_rate']} ==", flush=True)
    for k, v in s["by_style"].items():
        print(f"  {k}: {v['pass']}/{v['n']}", flush=True)
    print(f"结果 → {results_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
