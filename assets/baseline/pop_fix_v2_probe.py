#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pop_fix_v2_probe.py — pop-fix-v2 微实验（Wave 2 方向一，2026-07-26）

背景：pop-probe（2026-07-26 归档）负结果——"去 vocal"杠杆无效、A/B/C 均值平局；
幸存格反推定位真失效点 = pop pack 核心 ballad 单一化 + bpm 恒定 108 与 target 语义/能量错位
（#1 四轮全过 / #3 临界走高 / #2#4 四轮全灭，见 wave1-log 2026-07-26 条目）。
许旸拍板：L1（能量分级核心）+ L2（速度词文本注入）组合，判定标准先冻结再跑。

变体（作用于编译器现版输出的文本手术，固化时回写 GENRE_PACKS/编译器）：
  A   = 现版对照（原样）
  L1  = 能量分级核心：upbeat 档条目核心词 "mandarin pop, emotional ballad" → "mandarin pop, danceable c-pop"，
        乐器 "piano, strings, acoustic guitar" → "jangly guitar, bouncy bass, tight pop drums, handclaps"；
        ballad 档条目恒等（=A）
  L12 = L1 + 速度词文本注入：核心后插入档级 bpm（ballad "88 bpm" / upbeat "122 bpm"）
        ⚠️ 实现依据：run_generator.py 只读 style_prompt 文本，params.bpm 不进 MusicGen 条件，
        L2 必须走文本注入才生效；档级 bpm 为映射中点，固化时进编译器。
防过拟合纪律：upbeat 文案全部绕开 clap_target 用词（#2 "bright acoustic guitar"/#4 "uplifting" 等），
  只用领域通用的能量描述（danceable/bouncy/jangly/handclaps）。

矩阵（许旸拍板，含附加条件二：内控格只跑两档）：
  失效格 #2/#4 × {A, L1, L12}（6 格）+ 内控格 #1/#3 × {A, L12}（4 格）= 10 格 × 冻结 seed × 单候选 10s
判定（先冻结，许旸 2026-07-26）：
  通过 = 失效格 #2/#4 至少一格 ≥0.29，且内控格 #1/#3 不回退（L12 vs 本轮 A：不跌破 0.29 线且 |Δ| ≤ 0.05）
  → 固化胜出档；两档都不过 → 记负结果换道（pop 的病不在文案层，升级编译器/结构锚）。
  本脚本不自动判 winner，只出格子数据，判定由 A 机按上述冻结标准执行。
能量档映射（本实验冻结，固化时进编译器并需全风格 plan 回归）：
  #1 雨夜孤独 → ballad / #2 夏天初恋 → upbeat / #3 毕业告别 → ballad / #4 深夜打气 → upbeat

用法（仓库根目录或任务包根目录下）：
  python assets/baseline/pop_fix_v2_probe.py --plan-only     # 只打印 10 格矩阵
  python assets/baseline/pop_fix_v2_probe.py --outdir outputs/pop-fix-v2
输出：<outdir>/pop-fix-v2-results.json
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

ENERGY = {1: "ballad", 2: "upbeat", 3: "ballad", 4: "upbeat"}  # 冻结档级映射
TIER_BPM = {"ballad": "88 bpm", "upbeat": "122 bpm"}          # L2 档级速度词（映射中点）
MATRIX = {2: ["A", "L1", "L12"], 4: ["A", "L1", "L12"],        # 失效格三档
          1: ["A", "L12"], 3: ["A", "L12"]}                    # 内控格两档（附加条件二）

CORE_OLD = "mandarin pop, emotional ballad"
CORE_NEW = "mandarin pop, danceable c-pop"
INST_OLD = "piano, strings, acoustic guitar"
INST_NEW = "jangly guitar, bouncy bass, tight pop drums, handclaps"


def variant_prompt(base: str, variant: str, tier: str) -> str:
    if variant == "A" or (variant == "L1" and tier == "ballad"):
        return base
    p = base
    if tier == "upbeat":
        p = p.replace(CORE_OLD, CORE_NEW).replace(INST_OLD, INST_NEW)
    if variant == "L12":  # 速度词紧跟核心注入（ballad 档 L1 恒等，L12 单测 L2）
        core = CORE_NEW if tier == "upbeat" else CORE_OLD
        p = p.replace(core, f"{core}, {TIER_BPM[tier]}", 1)
    return p


def run(cmd: list, log) -> subprocess.CompletedProcess:
    log.write("$ " + " ".join(str(c) for c in cmd) + "\n")
    log.flush()
    p = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True)
    log.write(p.stdout + p.stderr + "\n")
    log.flush()
    return p


def clap_of(stdout: str):
    # clap_score.py 输出多行 pretty JSON，逐行 json.loads 必然失败（2026-07-27 实跑踩坑，
    # B 机被迫手工誊录）。改为 raw_decode 逐块扫描，取最后一个含 clap_style_score 的 JSON 对象。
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
    ap = argparse.ArgumentParser(description="pop-fix-v2 微实验：4 条目 × 能量分级矩阵 10 格")
    ap.add_argument("--outdir", type=Path, default=Path("outputs/pop-fix-v2"))
    ap.add_argument("--plan-only", action="store_true", help="只编译打印矩阵，不生成/打分")
    ap.add_argument("--duration", type=float, default=10.0)
    args = ap.parse_args()

    items = {i["id"]: i for i in json.loads(TESTSET.read_text(encoding="utf-8"))["items"]}
    args.outdir.mkdir(parents=True, exist_ok=True)
    results_path = args.outdir / "pop-fix-v2-results.json"
    results = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else {"cells": []}
    done = {(c["item_id"], c["variant"]) for c in results["cells"]}

    with open(args.outdir / "pop-fix-v2-run.log", "a", encoding="utf-8") as log:
        log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} plan_only={args.plan_only} =====\n")
        for iid in (2, 4, 1, 3):  # 失效格优先，内控殿后（中途叫停也保主证据）
            item, tier = items[iid], ENERGY[iid]
            if str(item["instruction"]).startswith("-"):  # 防 argv flag 注入（指令经位置参数进子进程）
                raise ValueError(f"#{iid} instruction 以 '-' 开头，拒绝作为位置参数传递")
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

            for vn in MATRIX[iid]:
                if (iid, vn) in done:
                    print(f"[skip] #{iid} 变体{vn} 已有结果", flush=True)
                    continue
                sp = dict(base)
                sp["params"] = dict(base["params"], candidates=1, seed=item["seed"])
                sp["style_prompt"] = variant_prompt(base["style_prompt"], vn, tier)
                cell = {"item_id": iid, "variant": vn, "tier": tier, "seed": item["seed"],
                        "instruction": item["instruction"], "clap_target": item["clap_target"],
                        "style_prompt": sp["style_prompt"]}
                spath = work / f"style_prompt_{vn}.json"
                spath.write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")

                if args.plan_only:
                    cell["plan_only"] = True
                    results["cells"].append(cell)
                    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"[plan] #{iid}({tier}) 变体{vn}：{sp['style_prompt']}", flush=True)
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
                print(f"[run] #{iid}({tier}) 变体{vn} → {cell.get('clap_style_score')}", flush=True)

    print(f"\n== 完成 → {results_path}（判定按任务书冻结标准由 A 机执行，本脚本不出 winner）==", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
