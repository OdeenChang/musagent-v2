#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
m1_fullrun.py — V2 全量编排：M1 正式测量（20 条测试集 × 整曲，Wave 2 方向一）

链路（无人工干预，M1 口径）：
  instruction → build_brief → build_style_prompt（+ 冻结歌词，seed=item seed）
  → run_fulltrack 生成 8 段（--groove-lock MODE）
  → run_fulltrack --restitch-from（--trim-silence --beat-align）
  → run_qa（硬指标 + 响度补救 + CLAP vs style_prompt，归因）
  → clap_score vs clap_target（M3 冻结口径，与 M1-mini 各轮可比）
  → rhyme_check + dedup_check（M4，冻结歌词）
失败重试：qa verdict=fail 且归因给出 fix_suggestion → --fix 重编译 → 整曲重生成一轮
（track 级 max 2 轮控成本；两轮都留痕）。

判定（docs/evaluation.md）：
  M1 item_pass = M2 硬指标全过（duration/peak/loudness，含响度补救后）+ M4（rhyme+dedup）
  目标 ≥14/20；CLAP 双口径记录为 M3 过程指标，不参与 M1 判定。

用法（仓库根目录或任务包根目录下）：
  python assets/baseline/m1_fullrun.py --plan-only                 # 全链干跑验证（无 torch）
  python assets/baseline/m1_fullrun.py --batch 1 --groove-lock arc # 第 1 批（#1–5）
  python assets/baseline/m1_fullrun.py --limit 1                   # 冒烟单条
输出：<outdir>/v2-full-results.json（逐条 rounds 明细 + summary）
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
    "fulltrack": ROOT / "skills/style-prompt/scripts/run_fulltrack.py",
    "qa": ROOT / "skills/track-qa/scripts/run_qa.py",
    "clap": ROOT / "skills/track-qa/scripts/clap_score.py",
    "rhyme": ROOT / "skills/lyric-craft/scripts/rhyme_check.py",
    "dedup": ROOT / "skills/lyric-craft/scripts/dedup_check.py",
}
TESTSET = ROOT / "assets/baseline/testset-v1.json"
LYRICS_DIR = ROOT / "assets/baseline/lyrics-frozen"
CLAP_THRESHOLD = 0.29  # T3 校准（与 run_qa 一致，仅记录 M3 不参与 M1 判定）


def run(cmd: list, log) -> subprocess.CompletedProcess:
    log.write("$ " + " ".join(str(c) for c in cmd) + "\n")
    log.flush()
    p = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True)
    log.write(p.stdout + p.stderr + "\n")
    log.flush()
    return p


def json_from_stdout(stdout: str):
    idx = stdout.find("{")
    if idx == -1:
        return None
    try:
        return json.JSONDecoder().raw_decode(stdout[idx:])[0]
    except json.JSONDecodeError:
        return None


def compile_item(item: dict, work: Path, lyrics_path: Path, log,
                 fix: str | None = None, out_name: str = "style_prompt.json"):
    """brief + style 编译链；seed 冻结为测试集值。返回 (brief, style) 或 None。"""
    p = run([SCRIPTS["brief"], item["instruction"], "--out", work / "brief.json"], log)
    if p.returncode != 0:
        return None
    cmd = [SCRIPTS["style"], work / "brief.json", lyrics_path, "--out", work / out_name]
    if fix:
        cmd += ["--fix", fix]
    p = run(cmd, log)
    if p.returncode != 0:
        return None
    brief = json.loads((work / "brief.json").read_text(encoding="utf-8"))
    sp = json.loads((work / out_name).read_text(encoding="utf-8"))
    sp["params"]["seed"] = item["seed"]  # 段 seed = item seed + 段序号（管线原生机制）
    (work / out_name).write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")
    return brief, sp


def gen_and_stitch(work: Path, sp_path: Path, brief_path: Path, args, log) -> dict:
    """生成 + 免生成重拼（trim/beat-align）；返回 stitch_report 或含 error 的 dict。"""
    p = run([SCRIPTS["fulltrack"], sp_path, "--brief", brief_path, "--outdir", work,
             "--target-sec", args.target_sec, "--groove-lock", args.groove_lock], log)
    if p.returncode != 0 or not (work / "full_track.wav").exists():
        return {"error": "run_fulltrack 生成失败"}
    p = run([SCRIPTS["fulltrack"], sp_path, "--brief", brief_path, "--outdir", work,
             "--restitch-from", work, "--trim-silence", "--beat-align",
             "--groove-lock", args.groove_lock], log)
    rep = work / "stitch_report.json"
    if p.returncode != 0 or not rep.exists():
        return {"error": "restitch 失败"}
    return json.loads(rep.read_text(encoding="utf-8"))


def qa_round(work: Path, brief_path: Path, sp_path: Path, item: dict, log,
             prior: Path | None = None) -> dict:
    """run_qa + clap_target 冻结口径 + 记录抽取。"""
    wav = work / "full_track.wav"
    cmd = [SCRIPTS["qa"], "--candidates", wav, "--brief", brief_path,
           "--style", sp_path, "--out", work / "qa_report.json"]
    if prior:
        cmd += ["--prior", prior]
    run(cmd, log)  # 退出码 1=fail 属正常判定路径，不当异常
    rep_path = work / "qa_report.json"
    if not rep_path.exists():
        return {"error": "run_qa 无产出"}
    qa = json.loads(rep_path.read_text(encoding="utf-8"))
    cand = (qa.get("candidates") or [{}])[0]
    p = run([SCRIPTS["clap"], qa.get("selected_audio_path") or str(wav),
             "--text", item["clap_target"]], log)
    ct = json_from_stdout(p.stdout)
    return {
        "verdict": qa.get("verdict"),
        "clap_vs_style_prompt": cand.get("clap_style_score"),
        "clap_vs_clap_target": ct.get("clap_style_score") if ct else None,
        "duration_pass": cand.get("duration_pass"),
        "peak_pass": cand.get("peak_pass"),
        "loudness_pass": cand.get("loudness_pass"),
        "loudness_fixed": cand.get("loudness_fixed"),
        "attribution": qa.get("failure_attribution"),
        "selected_audio_path": qa.get("selected_audio_path"),
    }


def lyric_checks(lyrics_path: Path, log) -> dict:
    p = run([SCRIPTS["rhyme"], lyrics_path, "--json"], log)
    rhyme = json_from_stdout(p.stdout) or {}
    p = run([SCRIPTS["dedup"], lyrics_path, "--json"], log)
    dedup = json_from_stdout(p.stdout) or {}
    return {"rhyme_rate": rhyme.get("rhyme_rate"), "rhyme_pass": bool(rhyme.get("pass")),
            "dup_rate": dedup.get("dup_rate"), "dedup_pass": dedup.get("dup_rate", 1) <= 0.10}


def process_item(item: dict, args, outdir: Path, log) -> dict:
    iid = item["id"]
    work = outdir / f"item_{iid:02d}"
    work.mkdir(parents=True, exist_ok=True)
    lyrics_path = LYRICS_DIR / f"item_{iid:02d}.json"
    rec = {"id": iid, "style": item["style"], "instruction": item["instruction"],
           "seed": item["seed"], "groove_lock": args.groove_lock, "rounds": []}
    t0 = time.time()

    if not lyrics_path.exists():
        rec.update(error=f"冻结歌词缺失 {lyrics_path}", item_pass=False)
        return rec
    ly = json.loads(lyrics_path.read_text(encoding="utf-8"))
    rec["title"] = ly.get("title")
    rec["lyrics_m4"] = lyric_checks(lyrics_path, log)

    compiled = compile_item(item, work, lyrics_path, log)
    if not compiled:
        rec.update(error="编译链失败", item_pass=False)
        return rec
    brief, sp = compiled
    rec["brief_genre"] = brief.get("genre")
    rec["style_prompt"] = sp["style_prompt"]

    if args.plan_only:
        plan = run([SCRIPTS["fulltrack"], work / "style_prompt.json", "--brief",
                    work / "brief.json", "--plan-only", "--target-sec", args.target_sec,
                    "--groove-lock", args.groove_lock], log)
        rec["plan_only"] = True
        rec["plan_ok"] = plan.returncode == 0
        rec["item_pass"] = None
        return rec

    prior_qa = None
    final = None
    for rnd in range(1, args.max_rounds + 1):
        rwork = work / f"r{rnd}"
        rwork.mkdir(exist_ok=True)
        # 每轮用当轮 style_prompt（r2 起带 --fix 重编译）；brief 沿用首轮
        sp_path = rwork / "style_prompt.json"
        sp_path.write_text((work / "style_prompt.json").read_text(encoding="utf-8"), encoding="utf-8")
        stitch = gen_and_stitch(rwork, sp_path, work / "brief.json", args, log)
        rrec = {"round": rnd}
        if "error" in stitch:
            rrec["error"] = stitch["error"]
            rec["rounds"].append(rrec)
            break
        rrec["stitch"] = {"actual_sec": stitch.get("actual_sec"),
                          "groove_lock": stitch.get("groove_lock")}
        qa = qa_round(rwork, work / "brief.json", sp_path, item, log, prior=prior_qa)
        rrec["qa"] = qa
        rec["rounds"].append(rrec)
        final = (rnd, qa)
        if qa.get("verdict") == "pass":
            break
        fix = (qa.get("attribution") or {}).get("fix_suggestion")
        if not fix or rnd == args.max_rounds:
            break
        prior_qa = rwork / "qa_report.json"
        recompiled = compile_item(item, work, lyrics_path, log, fix=fix)
        if not recompiled:
            break
        rec["fix_suggestion"] = fix

    rec["gen_seconds"] = round(time.time() - t0, 1)
    if final:
        rnd, qa = final
        m2 = bool(qa.get("duration_pass") and qa.get("peak_pass") and qa.get("loudness_pass"))
        m4 = bool(rec["lyrics_m4"]["rhyme_pass"] and rec["lyrics_m4"]["dedup_pass"])
        rec["final"] = {"round": rnd, "m2_pass": m2, "m4_pass": m4,
                        "clap_vs_style_prompt": qa.get("clap_vs_style_prompt"),
                        "clap_vs_clap_target": qa.get("clap_vs_clap_target"),
                        "wav": qa.get("selected_audio_path")}
        rec["item_pass"] = m2 and m4  # M1 口径：M2 硬指标 + M4 歌词（CLAP 为 M3 过程指标）
    else:
        rec["item_pass"] = False
    return rec


def summarize(items: list) -> dict:
    done = [r for r in items if r.get("item_pass") is not None]
    passed = [r for r in done if r["item_pass"]]
    by_style = {}
    for r in done:
        s = by_style.setdefault(r["style"], {"n": 0, "pass": 0})
        s["n"] += 1
        s["pass"] += int(r["item_pass"])
    sp = [r["final"]["clap_vs_style_prompt"] for r in done
          if r.get("final") and r["final"].get("clap_vs_style_prompt") is not None]
    ct = [r["final"]["clap_vs_clap_target"] for r in done
          if r.get("final") and r["final"].get("clap_vs_clap_target") is not None]
    return {"m1_pass": len(passed), "m1_total": len(done),
            "m1_pass_rate": round(len(passed) / len(done), 4) if done else None,
            "m1_target": "≥14/20 (70%)",
            "m3_mean_vs_style_prompt": round(sum(sp) / len(sp), 4) if sp else None,
            "m3_mean_vs_clap_target": round(sum(ct) / len(ct), 4) if ct else None,
            "by_style": by_style}


def main() -> int:
    ap = argparse.ArgumentParser(description="V2 全量编排：20 条整曲 M1 正式测量")
    ap.add_argument("--outdir", type=Path, default=Path("outputs/v2-full"))
    ap.add_argument("--groove-lock", choices=["uniform", "arc"], default="arc")
    ap.add_argument("--target-sec", type=float, default=180.0)
    ap.add_argument("--max-rounds", type=int, default=2, help="track 级重试轮数上限，默认 2")
    ap.add_argument("--batch", type=int, default=0, help="批号 1-4（每批 5 条），0=全部")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（冒烟用）")
    ap.add_argument("--plan-only", action="store_true", help="全链干跑：编译+计划+歌词校验，不生成")
    args = ap.parse_args()

    items = json.loads(TESTSET.read_text(encoding="utf-8"))["items"]
    if args.batch:
        items = items[(args.batch - 1) * 5: args.batch * 5]
    if args.limit:
        items = items[: args.limit]
    args.outdir.mkdir(parents=True, exist_ok=True)
    results_path = args.outdir / "v2-full-results.json"
    results = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else {"items": []}
    done_ids = {r["id"] for r in results["items"]}

    with open(args.outdir / "v2-full-run.log", "a", encoding="utf-8") as log:
        log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} plan_only={args.plan_only} "
                  f"groove_lock={args.groove_lock} =====\n")
        for item in items:
            if item["id"] in done_ids:
                print(f"[skip] #{item['id']} 已有结果", flush=True)
                continue
            print(f"[run] #{item['id']} {item['style']}·{item['instruction'][:20]}...", flush=True)
            rec = process_item(item, args, args.outdir, log)
            results["items"].append(rec)
            results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  → {rec.get('item_pass', rec.get('error', 'planned'))}", flush=True)

    if not args.plan_only:
        results["summary"] = summarize(results["items"])
        results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        s = results["summary"]
        print(f"\n== V2 全量 summary：M1 {s['m1_pass']}/{s['m1_total']}（目标 {s['m1_target']}），"
              f"M3 vs clap_target={s['m3_mean_vs_clap_target']} ==", flush=True)
    print(f"结果 → {results_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
