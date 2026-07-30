# -*- coding: utf-8 -*-
"""
m1_retro_jury.py — m1-batch 01-12 回顾性评审团扫描（2026-07-30）

对 outputs/m1-batch/01-12 各场景 final.wav 跑：
  - evaluation/ear_jury.py 六检测器（analyze 统一入口）
  - evaluation/structure_metrics.py copy%（对照强制门槛 0.45）
判定口径（m1.5 校准后强制 v1）：
  - copy%>0.45 拒收；hf_seg_max>0.10 拒收
  - 静默缝：密集格（05-08 律动电子）强制，稀疏格（01-04 钢琴/09-12 氛围）观察
  - 稀薄/坍缩/底噪：观察
产出：
  - outputs/m1-retro-jury/retro-jury-report.json（全量数据）
  - outputs/m1-retro-jury/听判清单.md（按风险排序的人评清单）
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evaluation import ear_jury  # noqa: E402
from evaluation import structure_metrics  # noqa: E402

BATCH = ROOT / "outputs" / "m1-batch"
OUT = ROOT / "outputs" / "m1-retro-jury"

DENSE = {"05", "06", "07", "08"}  # 律动电子=密集格；01-04 钢琴、09-12 氛围=稀疏格
SCENES = {f"{i:02d}" for i in range(1, 13)}

COPY_GATE = 0.45
HF_SEG_GATE = 0.10


def scan(wav: Path) -> dict:
    jury = ear_jury.analyze(wav)
    sm = structure_metrics.analyze(str(wav))
    rep = sm.get("repetition", {})
    return {
        "duration_sec": jury["duration_sec"],
        "copy_pct": rep.get("pct_frames_copypaste"),
        "copy_lag_sec": rep.get("best_lag_sec"),
        "hf_global": jury["hf_energy_ratio"]["global"],
        "hf_seg_max": jury["hf_energy_ratio"]["seg_max"],
        "silence_gaps": jury["silence_gaps"],
        "thin_texture": jury["thin_texture"],
        "texture_collapse": jury["texture_collapse"],
        "noise_floor": jury["noise_floor"],
        "segment_variance": jury["segment_variance"],
    }


def flags_for(r: dict, dense: bool) -> list[str]:
    f = []
    if r["copy_pct"] is not None and r["copy_pct"] > COPY_GATE:
        f.append(f"copy%={r['copy_pct']:.3f}>{COPY_GATE}（强制拒收线）")
    if r["hf_seg_max"] is not None and r["hf_seg_max"] > HF_SEG_GATE:
        f.append(f"hf_seg={r['hf_seg_max']:.4f}>{HF_SEG_GATE}（强制拒收线）")
    gaps = r["silence_gaps"]
    if gaps:
        worst = max(gaps, key=lambda g: g["dur_sec"])
        tag = "密集格强制" if dense else "稀疏格观察（乐句停顿可合法）"
        f.append(f"静默缝×{len(gaps)}，最长 {worst['dur_sec']:.1f}s@{worst['start_sec']:.0f}s（{tag}）")
    thin = r["thin_texture"]
    if thin.get("thin_hit"):
        spans = thin.get("thin_spans", [])
        desc = "、".join(f"{s['start_sec']:.0f}-{s['end_sec']:.0f}s" for s in spans)
        f.append(f"稀薄段×{len(spans)}（{desc}）（观察，FP 未修）")
    tex = r["texture_collapse"]
    if tex.get("collapse_hit"):
        f.append(f"织体坍缩 {tex.get('collapsed_segments')}（观察）")
    return f


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for d in sorted(BATCH.iterdir()):
        num = d.name.split("_")[0]
        if num not in SCENES or not d.is_dir():
            continue
        wav = d / "final.wav"
        if not wav.exists():
            print(f"[skip] {d.name}: 无 final.wav", flush=True)
            continue
        try:
            r = scan(wav)
        except Exception as e:  # noqa: BLE001
            print(f"[ERROR] {d.name}: {e}", flush=True)
            continue
        r["scene"] = d.name
        r["num"] = num
        r["dense"] = num in DENSE
        r["flags"] = flags_for(r, r["dense"])
        results.append(r)
        print(f"[done] {d.name}: copy={r['copy_pct']} hf_seg={r['hf_seg_max']} "
              f"flags={len(r['flags'])}", flush=True)

    (OUT / "retro-jury-report.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    def hard_hit(r):
        return any("强制拒收线" in x or "密集格强制" in x for x in r["flags"])

    ordered = sorted(results, key=lambda r: (hard_hit(r), len(r["flags"]),
                                             r["copy_pct"] or 0), reverse=True)
    lines = ["# m1-batch 01-12 回顾性评审团 · 听判清单（2026-07-30）", "",
             "> 强制口径：copy%>0.45 / hf_seg>0.10 / 密集格（05-08）静默缝 → 拒收",
             "> 稀疏格（01-04 钢琴、09-12 氛围）乐句停顿合法，静默缝只观察", "",
             "| 场景 | copy% | hf_seg | 静默缝 | 标记 | 建议 |", "|---|---|---|---|---|---|"]
    for r in ordered:
        gaps = r["silence_gaps"]
        gap_s = f"{len(gaps)}处" if gaps else "无"
        if hard_hit(r):
            advice = "**必听**（触强制线）"
        elif r["flags"]:
            advice = "建议听（观察标记）"
        else:
            advice = "可抽检"
        lines.append(f"| {r['scene']} | {r['copy_pct']} | {r['hf_seg_max']} | {gap_s} | "
                     f"{'；'.join(r['flags']) or '—'} | {advice} |")
    lines += ["", f"共 {len(results)} 条；硬命中 {sum(hard_hit(r) for r in results)} 条，",
              "全量数据见 retro-jury-report.json"]
    (OUT / "听判清单.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n报告: {OUT / 'retro-jury-report.json'}")
    print(f"清单: {OUT / '听判清单.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
