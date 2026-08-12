# -*- coding: utf-8 -*-
"""
replay_session.py — 会话回放（2026-08-09 审查补建）

从 outputs/sessions/<ts>/decision_log.jsonl 读取确认过的 prompt + 当选 seed，
原样重生成，验证复现性（评审现场演示用；decision_log 即证据链）。

用法：
  python scripts/replay_session.py outputs/sessions/<ts> [--outdir outputs/replay-<ts>]

注意：会真实调用引擎生成（GPU 在位数分钟级）。复现口径=同 prompt 同 seed 同引擎版本；
引擎/vendor 补丁变更后结果可能漂移——漂移本身也是留痕资产（对比新旧即引擎变更影响）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def main() -> int:
    ap = argparse.ArgumentParser(description="从 decision_log 回放会话（同 prompt 同 seed 重生成）")
    ap.add_argument("session_dir")
    ap.add_argument("--outdir", help="回放输出目录（默认 <session>/replay）")
    args = ap.parse_args()

    sdir = Path(args.session_dir)
    log_path = sdir / "decision_log.jsonl"
    if not log_path.exists():
        print(f"ERROR: 无 decision_log：{log_path}", file=sys.stderr)
        return 2
    recs = []
    for l in log_path.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        try:
            recs.append(json.loads(l))
        except json.JSONDecodeError:
            continue  # 坏行跳过（2026-08-09 后端复审 #15：原一条坏行崩全程）

    confirm = next((r for r in reversed(recs) if r.get("phase") == "confirm_draft"), None)
    deliver = next((r for r in reversed(recs) if r.get("phase") == "deliver"), None)
    draft = next((r for r in recs if r.get("phase") == "draft"), {})
    if not deliver:
        print("ERROR: 日志缺 deliver 事件，无法回放", file=sys.stderr)
        return 2
    # prompt 还原：UI 会话取 confirm_draft；自治 loop 会话（无 confirm_draft，
    # 后端复审 #2）沿 review 链取最终生效 prompt——即最后一个 round 事件的 prompt
    if confirm:
        prompt = confirm["prompt"]
    else:
        last_round = next((r for r in reversed(recs) if r.get("phase") == "round"), None)
        prompt = (last_round or draft).get("prompt_en") or (last_round or {}).get("prompt")
        if not prompt:
            print("ERROR: 无法从日志还原 prompt（无 confirm_draft/round/draft）",
                  file=sys.stderr)
            return 2
    # seed 还原：deliver.chosen_seed（新旧 app/loop 均有）；旧 loop 日志只有
    # chosen_round → 按轮次找 round 事件的 seed
    seed = deliver.get("chosen_seed")
    if seed is None and deliver.get("chosen_round") is not None:
        rd = next((r for r in recs if r.get("phase") == "round"
                   and r.get("round") == deliver["chosen_round"]), None)
        seed = rd.get("seed") if rd else None
    if seed is None:
        print("ERROR: 无法还原 chosen_seed", file=sys.stderr)
        return 2
    # 门槛口径必须与原会话一致（2026-08-09 复审：原缺 grid/loop_based，
    # 豁免格会话会被误判）——从 draft/confirm_draft 事件还原
    grid = (confirm or {}).get("grid") or draft.get("grid")
    grid = None if grid in (None, "自由") else grid
    from musagent.orchestrator.loop import as_bool
    loop_based = as_bool(draft.get("loop_based"))
    outdir = Path(args.outdir) if args.outdir else sdir / "replay"
    print(f"回放：prompt={prompt[:60]}... seed={seed} → {outdir}")

    from musagent.orchestrator import tools
    from musagent.orchestrator.loop import evaluate_candidate
    gen = tools.generate(prompt=prompt, seed=seed, outdir=outdir)
    ev = evaluate_candidate(gen["audio_path"], grid=grid, loop_based=loop_based)
    report = {"replay_of": str(sdir), "prompt": prompt, "seed": seed,
              "grid": grid, "loop_based": loop_based,
              "gen": gen, "gates_ok": ev["gates_ok"], "gates_why": ev["gates_why"],
              "metrics": ev["metrics"], "jury": ev.get("jury")}
    (outdir / "replay_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"gates_ok": ev["gates_ok"], "gates_why": ev["gates_why"]},
                     ensure_ascii=False))
    return 0 if ev["gates_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
