# -*- coding: utf-8 -*-
"""
run_fulltrack.py — 整曲拼接管线（style-prompt 技能 → 120-240s 整曲）

MusicGen 单次上限约 30s（见 references/generator_api.md）。本脚本按 brief.structure
把目标时长分配到各结构段，逐段独立 seed 生成，等功率交叉淡化拼接为整曲，
最后 loudnorm 归一化 + audio_probe 复检，产出可供 track-qa 的整曲候选。

用法：
  python run_fulltrack.py style_prompt.json --brief brief.json \
      --outdir outputs/<brief_id> [--target-sec 180] [--crossfade-ms 2000]
  python run_fulltrack.py style_prompt.json --brief brief.json --plan-only   # 只打印段计划
  python run_fulltrack.py style_prompt.json --brief brief.json --melody-chain \
      [--chain-context-sec 8] [--model facebook/musicgen-melody]             # 旋律接力模式（T6）

旋律接力模式（--melody-chain，2026-07-22 T6 新增，针对 T5 R1 人评"断点割裂"）：
- 模型换 facebook/musicgen-melody（transformers 版 MusicgenMelodyForConditionalGeneration）；
- 段 0 纯文本生成（官方支持 text-only）；段 i≥1 以前一段末尾 --chain-context-sec 秒
  原始音频做 chromagram 旋律条件生成，和声/旋律轮廓跨段延续；
- 官方提示：条件音频含鼓/贝斯低频会略降质量（Demucs 分离暂不引入，记为后续杠杆）；
- 与独立模式共用段计划、seed 链与拼接逻辑，stitch_report 记 mode 字段便于对照。

设计约定（诚实记录）：
- 独立模式各段独立生成，段间和声/调性不保证连续（transformers 版 MusicGen 无音频条件续写）；
  交叉淡化 + 统一 loudnorm 是当前的连贯性对策，听感断点记入 stitch_report；
- 每段 seed = params.seed 或 时间基 + 段序号，全部落 stitch_report.json 可复现；
- 时长分配：verse/chorus/hook/drop/instrumental 权重 1.0，bridge 0.75，
  intro/outro/buildup/breakdown/pre-chorus 0.5；单段钳制 [8, 32]s。
"""
import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

TRACK_QA = Path(__file__).resolve().parents[2] / "track-qa" / "scripts"
TOKENS_PER_SEC = 51.2  # MusicGen 32kHz 经验值
MIN_SEC, MAX_SEC = 8.0, 32.0

SECTION_WEIGHT = {
    "intro": 0.5, "outro": 0.5, "buildup": 0.5, "breakdown": 0.5, "pre-chorus": 0.5,
    "verse1": 1.0, "verse2": 1.0, "chorus1": 1.0, "chorus2": 1.0, "chorus3": 1.0,
    "hook": 1.0, "hook1": 1.0, "hook2": 1.0, "hook3": 1.0,
    "drop": 1.0, "instrumental": 1.0, "bridge": 0.75,
}
SECTION_PROMPT_SUFFIX = {
    "intro": "soft intro, building atmosphere",
    "verse": "verse section, steady groove",
    "chorus": "chorus climax, full energy",
    "hook": "hook section, catchy climax",
    "bridge": "bridge, stripped down, emotional shift",
    "buildup": "buildup, rising tension",
    "drop": "drop, peak energy",
    "breakdown": "breakdown, minimal texture",
    "instrumental": "instrumental solo section",
    "outro": "outro, gentle fading ending",
    "pre-chorus": "pre-chorus, rising anticipation",
}


def section_kind(name: str) -> str:
    for k in ("verse", "chorus", "hook", "bridge", "buildup", "drop",
              "breakdown", "instrumental", "outro", "intro", "pre-chorus"):
        if name.startswith(k):
            return k
    return "verse"


def build_plan(style: dict, brief: dict, target_sec: float, xfade_ms: int) -> list:
    structure = brief.get("structure") or ["intro", "verse1", "chorus1", "verse2",
                                           "chorus2", "bridge", "chorus3", "outro"]
    n = len(structure)
    xfade = xfade_ms / 1000.0
    weights = [SECTION_WEIGHT.get(s, 1.0) for s in structure]
    unit = (target_sec + (n - 1) * xfade) / sum(weights)
    plan = []
    for i, sec in enumerate(structure):
        dur = min(max(unit * weights[i], MIN_SEC), MAX_SEC)
        kind = section_kind(sec)
        plan.append({
            "index": i, "section": sec, "kind": kind,
            "duration_sec": round(dur, 1),
            "max_new_tokens": int(dur * TOKENS_PER_SEC),
            "prompt": f"{style['style_prompt']}, {SECTION_PROMPT_SUFFIX[kind]}",
        })
    return plan


def crossfade_concat(segments, sr: int, xfade_ms: int):
    """等功率交叉淡化拼接（sin/cos 曲线）。"""
    import numpy as np
    xf = int(sr * xfade_ms / 1000)
    out = segments[0]
    for seg in segments[1:]:
        k = min(xf, len(out), len(seg))
        if k <= 0:
            out = np.concatenate([out, seg])
            continue
        t = np.linspace(0, math.pi / 2, k)
        fade_out, fade_in = np.cos(t) ** 2, np.sin(t) ** 2
        mixed = out[-k:] * fade_out + seg[:k] * fade_in
        out = np.concatenate([out[:-k], mixed, seg[k:]])
    return out


def cmd_plan_only(style: dict, brief: dict, target: float, xfade_ms: int) -> int:
    plan = build_plan(style, brief, target, xfade_ms)
    total = sum(p["duration_sec"] for p in plan) - (len(plan) - 1) * xfade_ms / 1000
    print(json.dumps({"target_sec": target, "est_total_sec": round(total, 1),
                      "segments": plan}, ensure_ascii=False, indent=2), flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="整曲拼接管线")
    ap.add_argument("style", type=Path, help="style_prompt.json")
    ap.add_argument("--brief", type=Path, required=True)
    ap.add_argument("--outdir", type=Path)
    ap.add_argument("--target-sec", type=float, default=180.0)
    ap.add_argument("--crossfade-ms", type=int, default=2000)
    ap.add_argument("--model", default=None,
                    help="默认独立模式 facebook/musicgen-medium；--melody-chain 时默认 facebook/musicgen-melody")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--no-post", action="store_true", help="跳过 loudnorm/probe 后处理")
    ap.add_argument("--melody-chain", action="store_true",
                    help="旋律接力模式：段 i≥1 以前段末尾音频做旋律条件（T6）")
    ap.add_argument("--chain-context-sec", type=float, default=8.0,
                    help="接力条件取前段末尾秒数，默认 8")
    args = ap.parse_args()

    model_name = args.model or ("facebook/musicgen-melody" if args.melody_chain
                                else "facebook/musicgen-medium")
    style = json.loads(args.style.read_text(encoding="utf-8"))
    brief = json.loads(args.brief.read_text(encoding="utf-8"))
    if args.plan_only:
        return cmd_plan_only(style, brief, args.target_sec, args.crossfade_ms)
    if not args.outdir:
        print("ERROR: 非 --plan-only 模式必须给 --outdir", file=sys.stderr)
        return 2
    args.outdir.mkdir(parents=True, exist_ok=True)

    plan = build_plan(style, brief, args.target_sec, args.crossfade_ms)
    print(f"[fulltrack] {len(plan)} 段，目标 {args.target_sec}s，交叉淡化 {args.crossfade_ms}ms"
          f"{'，旋律接力 ctx=' + str(args.chain_context_sec) + 's' if args.melody_chain else ''}",
          flush=True)

    import torch
    import soundfile as sf
    from transformers import AutoProcessor, MusicgenForConditionalGeneration, set_seed
    if args.melody_chain:
        from transformers import MusicgenMelodyForConditionalGeneration
        model_cls = MusicgenMelodyForConditionalGeneration
    else:
        model_cls = MusicgenForConditionalGeneration

    print(f"[fulltrack] 加载 {model_name} ...", flush=True)
    t0 = time.time()
    processor = AutoProcessor.from_pretrained(model_name)
    model = model_cls.from_pretrained(model_name)
    model.eval()
    sr = model.config.audio_encoder.sampling_rate
    print(f"[fulltrack] 就绪（{time.time() - t0:.0f}s, sr={sr}）", flush=True)

    base_seed = style["params"].get("seed") or int(time.time()) % 100000
    segments, seg_records = [], []
    for p in plan:
        seed = base_seed + p["index"]
        set_seed(seed)
        if args.melody_chain and segments:
            k = min(int(sr * args.chain_context_sec), len(segments[-1]))
            tail = segments[-1][-k:]
            inputs = processor(text=[p["prompt"]], audio=[tail], sampling_rate=sr,
                               padding=True, return_tensors="pt")
        else:
            inputs = processor(text=[p["prompt"]], padding=True, return_tensors="pt")
        t1 = time.time()
        with torch.no_grad():
            audio = model.generate(**inputs, do_sample=True, guidance_scale=3.0,
                                   max_new_tokens=p["max_new_tokens"])
        seg = audio[0, 0].cpu().numpy()
        segments.append(seg)
        seg_path = args.outdir / f"seg_{p['index']:02d}_{p['section']}.wav"
        sf.write(seg_path, seg, sr)
        seg_records.append({**p, "seed": seed, "actual_sec": round(len(seg) / sr, 1),
                            "gen_seconds": round(time.time() - t1, 1),
                            "conditioned": bool(args.melody_chain and p["index"] > 0),
                            "seg_path": str(seg_path)})
        print(f"[fulltrack] 段 {p['index'] + 1}/{len(plan)} {p['section']} "
              f"{seg_records[-1]['actual_sec']}s，{seg_records[-1]['gen_seconds']}s"
              f"{'（接力条件）' if seg_records[-1]['conditioned'] else ''}", flush=True)

    full = crossfade_concat(segments, sr, args.crossfade_ms)
    raw_path = args.outdir / "full_track_raw.wav"
    sf.write(raw_path, full, sr)
    total_sec = len(full) / sr
    print(f"[fulltrack] 拼接完成 {raw_path.name}：{total_sec:.1f}s", flush=True)

    final_path = raw_path
    probe = None
    if not args.no_post:
        fixed = args.outdir / "full_track.wav"
        r = subprocess.run([sys.executable, str(TRACK_QA / "loudness_fix.py"),
                            str(raw_path), str(fixed)], capture_output=True, text=True)
        if r.returncode == 0:
            final_path = fixed
            print(f"[fulltrack] loudnorm → {fixed.name}", flush=True)
        else:
            print(f"[fulltrack] loudnorm 失败，保留裸拼版: {r.stderr[-200:]}", flush=True)
        r = subprocess.run([sys.executable, str(TRACK_QA / "audio_probe.py"),
                            str(final_path)], capture_output=True, text=True)
        idx = r.stdout.find("{")
        probe = json.JSONDecoder().raw_decode(r.stdout[idx:])[0] if idx >= 0 else None
        if probe:
            print(f"[fulltrack] 复检：dur={probe['duration_sec']}s({probe['duration_pass']}) "
                  f"peak={probe['true_peak_dbtp']}({probe['peak_pass']}) "
                  f"lufs={probe['loudness_lufs']}({probe['loudness_pass']})", flush=True)

    mode = "melody_chain" if args.melody_chain else "independent"
    note = ("旋律接力模式：段 i≥1 以前段末尾 "
            f"{args.chain_context_sec}s 音频做旋律条件；条件含鼓/贝斯低频可能略降质量"
            "（官方提示，Demucs 分离为后续杠杆）；和声连续性仍需人评对照独立模式"
            if args.melody_chain else
            "各段独立生成，段间和声连续性不保证；听感断点需人评记录")
    report = {"brief_id": style.get("brief_id"), "target_sec": args.target_sec,
              "actual_sec": round(total_sec, 1), "crossfade_ms": args.crossfade_ms,
              "mode": mode, "chain_context_sec": args.chain_context_sec if args.melody_chain else None,
              "model": model_name, "segments": seg_records,
              "raw_path": str(raw_path), "final_path": str(final_path),
              "post_probe": probe,
              "note": note}
    rep_path = args.outdir / "stitch_report.json"
    rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[fulltrack] 报告 → {rep_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
