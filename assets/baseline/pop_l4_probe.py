#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pop_l4_probe.py — pop L4 微实验（Wave 2 方向一，2026-07-27 冻结）

背景：文案层杠杆两连败（均已归档）——
  pop-probe（07-26）："去 vocal"平局不固化；
  pop-fix-v2（07-27）："能量分级文案+速度词"双条件不过，且拖垮内控。
结论：pop 的病不在文案层。许旸授权 K3 选型（07-27）：S1 候选选优 + S3 采样参数扫描，
同一矩阵内解耦（A-n4 vs 历史 A-n1 = S1 效应；P*-n4 vs A-n4 = S3 效应）。
单变量声明：全程不动任何文案（style_prompt 均为现版 A），只动采样参数与候选数。

矩阵（冻结）：
  失效格 #2/#4 × {A, P1, P2, P3} × n=4 候选 = 32 次生成（主证据）
  内控格 #1/#3 × {A, P1, P2, P3} × n=2 候选 = 16 次生成（防回归）
  参数组（作用于 run_generator 新增 CLI flag，默认=transformers 现版行为）：
    A  = 现版默认（temperature 1.0 / top_k 250 / cfg 3.0，不传参）
    P1 = --guidance-scale 4.5  （强文本贴合——CLAP 风格分最直联杠杆）
    P2 = --temperature 0.8     （锐化采样，压糊）
    P3 = --top-p 0.9           （核采样截尾，去长尾噪声）
  seed 链沿用 run_generator 现版约定 base+i：n=4 → seed, seed+1, seed+2, seed+3；
  同一 (item, 参数组) 的 4 候选共享 seed 链，跨参数组 seed 链一致（组间可比）。

判定（先冻结，跑前不得修改；脚本不出 winner，A 机按本条执行）：
  通过 = 失效格 #2/#4 任一参数组 选优后（n=4 取 max）CLAP ≥ 0.29，
         且内控格 #1/#3 该参数组（n=2 max）vs 本轮 A 组（n=2 max）：不跌破 0.29 线且 |Δ| ≤ 0.05；
  不通过 = 记负结果——pop 失效在 M1-mini 10s 评测切面内不可修，
           升级 S2（结构锚整曲轮）或 S4（评测切面论证），连同五轮证据写入 Wave 2 结题陈词。

用法（仓库根目录或任务包根目录下）：
  python assets/baseline/pop_l4_probe.py --plan-only     # 只打印 24 格矩阵
  python assets/baseline/pop_l4_probe.py --outdir outputs/pop-l4
输出：<outdir>/pop-l4-results.json
"""
import argparse
import json
import re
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
TOKENS_PER_SEC = 51.2

PARAM_GROUPS = {  # 冻结：CLI flag 及取值，跑前跑中不得改
    "A": [],
    "P1": ["--guidance-scale", "4.5"],
    "P2": ["--temperature", "0.8"],
    "P3": ["--top-p", "0.9"],
}
MATRIX = {2: 4, 4: 4,   # 失效格 n=4（选优主证据）
          1: 2, 3: 2}   # 内控格 n=2（省算力防回归）


def run(cmd: list, log) -> subprocess.CompletedProcess:
    log.write("$ " + " ".join(str(c) for c in cmd) + "\n")
    log.flush()
    p = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True)
    log.write(p.stdout + p.stderr + "\n")
    log.flush()
    return p


def clap_of(stdout: str):
    # clap_score.py 输出多行 pretty JSON：raw_decode 逐块扫描（07-27 修复，勿回退逐行解析）
    dec = json.JSONDecoder()
    found = None
    for m in re.finditer(r"\{", stdout):
        try:
            obj, _ = dec.raw_decode(stdout, m.start())
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and "clap_style_score" in obj:
            found = obj["clap_style_score"]
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description="pop L4 微实验：4 条目 × 4 参数组 × 候选选优矩阵")
    ap.add_argument("--outdir", type=Path, default=Path("outputs/pop-l4"))
    ap.add_argument("--plan-only", action="store_true", help="只编译打印矩阵，不生成/打分")
    ap.add_argument("--duration", type=float, default=10.0)
    args = ap.parse_args()

    items = {i["id"]: i for i in json.loads(TESTSET.read_text(encoding="utf-8"))["items"]}
    args.outdir.mkdir(parents=True, exist_ok=True)
    results_path = args.outdir / "pop-l4-results.json"
    results = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else {"cells": []}
    done = {(c["item_id"], c["param_group"]) for c in results["cells"]}

    with open(args.outdir / "pop-l4-run.log", "a", encoding="utf-8") as log:
        log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} plan_only={args.plan_only} =====\n")
        for iid in (2, 4, 1, 3):  # 失效格优先，内控殿后（中途叫停也保主证据）
            item = items[iid]
            if str(item["instruction"]).startswith("-"):  # 防 argv flag 注入
                raise ValueError(f"#{iid} instruction 以 '-' 开头，拒绝作为位置参数传递")
            n = MATRIX[iid]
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

            for pg, flags in PARAM_GROUPS.items():
                if (iid, pg) in done:
                    print(f"[skip] #{iid} 参数组{pg} 已有结果", flush=True)
                    continue
                sp = dict(base)
                sp["params"] = dict(base["params"], candidates=n, seed=item["seed"])
                # 单变量纪律：style_prompt 文案零改动，与现版 A 逐字一致
                cell = {"item_id": iid, "param_group": pg, "n_candidates": n,
                        "seed_chain": [item["seed"] + i for i in range(n)],
                        "gen_flags": flags, "instruction": item["instruction"],
                        "clap_target": item["clap_target"], "style_prompt": sp["style_prompt"]}
                spath = work / f"style_prompt_{pg}.json"
                spath.write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")

                if args.plan_only:
                    cell["plan_only"] = True
                    results["cells"].append(cell)
                    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"[plan] #{iid} 参数组{pg} n={n} flags={' '.join(flags) or '(默认)'}", flush=True)
                    continue

                t0 = time.time()
                vdir = work / f"v{pg}"
                vdir.mkdir(exist_ok=True)
                p = run([SCRIPTS["gen"], spath, "--round", "1", "--outdir", vdir,
                         "--max-new-tokens", int(args.duration * TOKENS_PER_SEC), *flags], log)
                wavs = sorted(vdir.glob("r1_c*.wav"))
                if p.returncode != 0 or len(wavs) < n:
                    cell["error"] = f"run_generator 失败或候选不足（{len(wavs)}/{n}）"
                    results["cells"].append(cell)
                    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                    continue
                cell["gen_seconds"] = round(time.time() - t0, 1)
                scores = []
                for w in wavs[:n]:
                    p = run([SCRIPTS["clap"], w, "--text", item["clap_target"]], log)
                    s = clap_of(p.stdout)
                    scores.append(round(s, 4) if s is not None else None)
                cell["clap_scores"] = scores
                valid = [s for s in scores if s is not None]
                cell["clap_max"] = max(valid) if valid else None
                if len(valid) < n:
                    cell["error"] = f"clap_score 部分失败（{len(valid)}/{n}）"
                results["cells"].append(cell)
                results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"[run] #{iid} 参数组{pg} → max={cell['clap_max']} all={scores}", flush=True)

    print(f"\n== 完成 → {results_path}（判定按任务书冻结标准由 A 机执行，本脚本不出 winner）==", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
