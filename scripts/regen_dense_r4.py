# -*- coding: utf-8 -*-
"""05/07 v4（2026-07-30 深夜）：
- 05：v2 原配方纯换 seed 彩票（亮度词治哑失败已归档，哑=模型级，赌不哑的 seed）
- 07：去鼓单律动源（病根=鼓与 synth 节奏错配，消除错配对象）
执法：05=hf≤0.10+静默缝；07=copy≤0.45+hf≤0.10+静默缝（funk/lofi 维持，翻案信号不足）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\dense-regen-r4")
OUT.mkdir(parents=True, exist_ok=True)

SCENES = {
    "05_huanghun": {
        "prompt": "tropical marimba groove, warm round bassline, laid-back swing, sparse",
        "seeds": range(5811, 5817), "enforce_copy": False,
    },
    "07_wuhou": {
        "prompt": "mellow lofi groove, warm electric piano, soft round bassline, "
                  "vinyl crackle, slow 75 bpm, sparse",
        "seeds": range(5821, 5827), "enforce_copy": True,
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
    ok = [c for c in candidates if not c["silence_gaps"] and c["hf_seg_max"] <= 0.10]
    if cfg["enforce_copy"]:
        ok = [c for c in ok if c["copy_pct"] <= 0.45]
    ok.sort(key=lambda c: (c["thin_hit"], c["hf_seg_max"], c["copy_pct"]))
    for rank, c in enumerate(ok[:2], 1):
        fixed = OUT / f"{name}_s{c['seed']}_交付.wav"
        tools.loudness_fix(c["wav"], fixed)
        print(f"[交付 #{rank}] {fixed.name} copy={c['copy_pct']:.3f} "
              f"hf_seg={c['hf_seg_max']:.4f}", flush=True)
    if not ok:
        print(f"[警告] {name} 全灭，留档待主线裁决", flush=True)

(OUT / "regen-r4-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
