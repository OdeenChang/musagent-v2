# -*- coding: utf-8 -*-
"""05/07/08 配方 v2 重抽（2026-07-30，减元素 + disco 真味）：
- 05/07 旧 prompt 6-8 元素违反 ≤2 铁律（七连死根因）→ 减元素 v2
- 08 用户判"没有迪斯科的味、缺摇摆感"→ 加经典 disco 签名（弦乐 stabs/八度贝斯/wah 吉他）
执法（与 loop.py 新规同口径）：
- 05/07（非 loop 乐种）：copy%>0.45 + hf_seg>0.10 + 静默缝（密集格）三线强制
- 08（disco=loop 乐种）：copy% 豁免只记录（名作参照 0.47-0.70 全超标）；
  hf 观察不拒（One More Time 0.142 翻案）；仅静默缝强制
排序键：稀薄 → HF → copy%（copy 低=更接近名作编曲丰富度带，作质量参考不作门槛）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\dense-regen-r2")
OUT.mkdir(parents=True, exist_ok=True)

SCENES = {
    "05_huanghun": {
        "prompt": "tropical marimba groove, warm round bassline, laid-back swing, sparse",
        "seeds": range(5611, 5617), "loop_based": False,
    },
    "07_wuhou": {
        "prompt": "laid-back funk groove, syncopated bass, brushed drums, "
                  "vinyl warmth, slow 85 bpm",
        "seeds": range(5621, 5627), "loop_based": False,
    },
    "08_jingmian": {
        "prompt": "classic disco, lush string stabs, funky octave bassline, "
                  "four-on-the-floor kick, wah guitar chops, groovy swing, 115 bpm",
        "seeds": range(5631, 5637), "loop_based": True,
    },
}

report = []
for name, cfg in SCENES.items():
    candidates = []
    for seed in cfg["seeds"]:
        try:
            r = tools.generate(prompt=cfg["prompt"], seed=seed,
                               outdir=OUT / f"{name}_s{seed}")
            wav = r["audio_path"]
            m = tools.structure_metrics(wav)
            j = tools.ear_jury(wav)
            rec = {
                "scene": name, "seed": seed, "wav": wav, "prompt": cfg["prompt"],
                "copy_pct": m["copy_pct"],
                "thin_hit": j["thin_texture"]["thin_hit"],
                "thin_spans": j["thin_texture"]["thin_spans"],
                "silence_gaps": j["silence_gaps"],
                "hf_global": j["hf_energy_ratio"]["global"],
                "hf_seg_max": j["hf_energy_ratio"]["seg_max"],
            }
            candidates.append(rec)
            report.append(rec)
            print(f"[{name}] s{seed} copy={rec['copy_pct']:.3f} "
                  f"hf_seg={rec['hf_seg_max']:.4f} gaps={len(rec['silence_gaps'])} "
                  f"thin={rec['thin_spans'] or '无'}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] s{seed} FAILED: {e}", flush=True)
    if cfg["loop_based"]:
        # disco：copy%/hf 豁免只记录，仅静默缝强制（密集格）
        ok = [c for c in candidates if not c["silence_gaps"]]
    else:
        ok = [c for c in candidates
              if c["copy_pct"] <= 0.45 and c["hf_seg_max"] <= 0.10
              and not c["silence_gaps"]]
    ok.sort(key=lambda c: (c["thin_hit"], c["hf_seg_max"], c["copy_pct"]))
    for rank, c in enumerate(ok[:2], 1):
        fixed = OUT / f"{name}_s{c['seed']}_交付.wav"
        tools.loudness_fix(c["wav"], fixed)
        print(f"[交付 #{rank}] {fixed.name} copy={c['copy_pct']:.3f} "
              f"hf_seg={c['hf_seg_max']:.4f}", flush=True)
    if not ok:
        print(f"[警告] {name} 六连拒收，留档待主线裁决", flush=True)

(OUT / "regen-r2-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
