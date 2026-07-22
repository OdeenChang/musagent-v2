# -*- coding: utf-8 -*-
"""
run_qa.py — track-qa 主入口：硬检测 → 响度补救 → CLAP → 择优 → 归因 → qa_report.json

实现 skills/track-qa/SKILL.md 工作流程 1-6（检测/补救/打分/择优/归因/迭代控制）。

用法：
  python run_qa.py --candidates r1_c1.wav r1_c2.wav \
      --brief brief.json --style style_prompt.json [--lyrics lyrics.json] \
      [--prior qa_report.json] --out qa_report.json
退出码：0 = verdict pass；1 = verdict fail；2 = 环境/输入错误。
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
MAX_ROUNDS = 3
CLAP_THRESHOLD = 0.29  # 2026-07-22 T3 校准：基线均值 0.0991 + 1σ 0.1909 = 0.2900（留痕见 references/baseline_clap.md）


def run_script(name: str, args: list) -> dict:
    r = subprocess.run([sys.executable, str(SCRIPTS / name), *args],
                       capture_output=True, text=True, timeout=900)
    if r.returncode == 2:
        raise RuntimeError(f"{name} 失败: {r.stderr.strip()[:300]}")
    # 子进程 stdout 可能混有依赖库加载日志（如 CLAP 的 Loaded 行），宽容解析首个 JSON 对象
    idx = r.stdout.find("{")
    if idx == -1:
        raise RuntimeError(f"{name} 无 JSON 输出: {r.stdout.strip()[:300]}")
    obj, _ = json.JSONDecoder().raw_decode(r.stdout[idx:])
    return obj


def probe_with_fix(wav: Path, workdir: Path) -> dict:
    """probe → 若仅响度/削波不过则 loudnorm 补救重测一次。"""
    rep = run_script("audio_probe.py", [str(wav)])
    rep["loudness_fixed"] = False
    need_fix = (not rep["peak_pass"] or not rep["loudness_pass"]) and rep["duration_pass"]
    if need_fix:
        fixed = workdir / f"{wav.stem}_loudfix.wav"
        try:
            run_script("loudness_fix.py", [str(wav), str(fixed)])
            rep2 = run_script("audio_probe.py", [str(fixed)])
            if rep2["peak_pass"] and rep2["loudness_pass"]:
                rep2["loudness_fixed"] = True
                rep2["audio_path"] = str(fixed)
                return rep2
        except RuntimeError:
            pass  # 补救失败，保留原始结果
    return rep


def attribute(failed: list, lyrics: dict | None, style: dict) -> dict:
    """SKILL.md 第 5 步归因决策树（按多数失败候选的共性问题归因）。"""
    dur_bad = [c for c in failed if not c["duration_pass"]]
    loud_bad = [c for c in failed if c["duration_pass"]
                and (not c["peak_pass"] or not c["loudness_pass"])]
    clap_bad = [c for c in failed
                if c["duration_pass"] and c["peak_pass"] and c["loudness_pass"]
                and not c["clap_pass"]]

    if len(dur_bad) >= len(failed) / 2:
        return {"category": "duration", "route_to": "style-prompt",
                "reason": f"{len(dur_bad)}/{len(failed)} 候选时长越界",
                "fix_suggestion": "调整 params.duration_sec 与 structure 段数后重生成"}
    if loud_bad:
        return {"category": "loudness", "route_to": "style-prompt",
                "reason": f"{len(loud_bad)} 个候选经 loudnorm 补救后响度/削波仍不合格",
                "fix_suggestion": "negative_prompt 加强 \"clipping, over-compressed\" 并换 seed 重生成"}
    if clap_bad:
        # 粗判歌词/风格错位：歌词语言与风格包人声设定冲突 → lyric-craft，否则 prompt_weak
        if lyrics and lyrics.get("language") and style.get("params", {}).get("vocal_language") \
                and lyrics["language"] != style["params"]["vocal_language"]:
            return {"category": "lyric_style_mismatch", "route_to": "lyric-craft",
                    "reason": "歌词语言与风格包人声设定不一致",
                    "fix_suggestion": "按 fix_suggestion 重写歌词，对齐风格语言与题材"}
        return {"category": "prompt_weak", "route_to": "style-prompt",
                "reason": f"{len(clap_bad)} 个候选 CLAP 低于阈值 {CLAP_THRESHOLD}",
                "fix_suggestion": "强化核心风格 tag（提前/重复），删除疑似干扰 tag，更新 exclude_tags"}
    return {"category": "mixed", "route_to": "style-prompt",
            "reason": "多因素混合失败", "fix_suggestion": "优先处理硬指标后重测 CLAP"}


def main() -> int:
    ap = argparse.ArgumentParser(description="track-qa 主控")
    ap.add_argument("--candidates", nargs="+", required=True, type=Path)
    ap.add_argument("--brief", required=True, type=Path)
    ap.add_argument("--style", required=True, type=Path)
    ap.add_argument("--lyrics", type=Path)
    ap.add_argument("--prior", type=Path, help="上一轮回环前的 qa_report.json")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    brief = json.loads(args.brief.read_text(encoding="utf-8"))
    style = json.loads(args.style.read_text(encoding="utf-8"))
    lyrics = json.loads(args.lyrics.read_text(encoding="utf-8")) if args.lyrics else None
    prior = json.loads(args.prior.read_text(encoding="utf-8")) if args.prior else None

    round_no = (prior.get("round", 0) + 1) if prior else 1
    workdir = args.out.parent
    workdir.mkdir(parents=True, exist_ok=True)

    candidates = []
    for wav in args.candidates:
        if not wav.exists():
            print(f"ERROR: 候选不存在 {wav}", file=sys.stderr)
            return 2
        print(f"[qa] 检测 {wav.name} ...", flush=True)
        rep = probe_with_fix(wav, workdir)
        clap = run_script("clap_score.py", [rep["audio_path"], "--text", style["style_prompt"]])
        rep["clap_style_score"] = clap["clap_style_score"]
        rep["clap_pass"] = clap["clap_style_score"] >= CLAP_THRESHOLD
        rep["overall_pass"] = (rep["duration_pass"] and rep["peak_pass"]
                               and rep["loudness_pass"] and rep["clap_pass"])
        candidates.append(rep)
        print(f"[qa] {wav.name}: overall={'PASS' if rep['overall_pass'] else 'fail'} "
              f"clap={rep['clap_style_score']}", flush=True)

    # 择优：本轮全过 → CLAP 最高者；本轮无全过但历史有 → 沿用历史最佳
    passed = [c for c in candidates if c["overall_pass"]]
    selected, verdict, attribution = None, "fail", None
    if passed:
        selected = max(passed, key=lambda c: c["clap_style_score"])
        verdict = "pass"
    elif prior and prior.get("selected_audio_path") and prior.get("verdict") == "pass":
        selected = {"audio_path": prior["selected_audio_path"],
                    "clap_style_score": prior.get("candidates", [{}])[0].get("clap_style_score")}
        verdict = "pass"
        print(f"[qa] 本轮无全过，沿用第 {prior['round']} 轮最佳", flush=True)
    else:
        attribution = attribute(candidates, lyrics, style)
        if round_no >= MAX_ROUNDS:
            # 第 3 轮仍失败：选综合最佳（硬指标全过优先，再比 CLAP）
            best = max(candidates, key=lambda c: (
                c["duration_pass"] and c["peak_pass"] and c["loudness_pass"],
                c["clap_style_score"]))
            selected = best
            print("[qa] 已达第 3 轮，verdict=fail，选综合最佳交付并记录缺陷", flush=True)

    report = {
        "brief_id": brief.get("brief_id"),
        "round": round_no,
        "max_rounds": MAX_ROUNDS,
        "clap_threshold": CLAP_THRESHOLD,
        "candidates": candidates,
        "selected_index": candidates.index(selected) if selected in candidates else None,
        "selected_audio_path": selected["audio_path"] if selected else None,
        "verdict": verdict,
        "failure_attribution": attribution if verdict == "fail" or not passed else
        {"category": None, "route_to": None, "reason": None, "fix_suggestion": None},
    }
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[qa] verdict={verdict} round={round_no} → {args.out}", flush=True)
    return 0 if verdict == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
