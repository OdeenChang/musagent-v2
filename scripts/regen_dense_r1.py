# -*- coding: utf-8 -*-
"""05/07/08 触线重生批次（2026-07-30，律动电子格）：
旧条死因：05 copy%0.459贴线+尾6.8s缝 / 07 中段10.6s静默缝 / 08 copy%0.752机械区。
配方=各自 m1-batch 当选轮 prompt（单变量=seed），新 seed 段。
执法（密集格全量强制）：copy%>0.45 拒收 + hf_seg>0.10 拒收 + 静默缝拒收。
排序键：稀薄 → HF → copy%。每场景取前 2 交付。
已知风险：08 disco 乐种 copy% 天然偏高（M1 三轮耗尽 0.749），若六连拒收=乐种级问题，
报数据给主线裁决（格专属阈值 or 减元素配方变体），不静默放行。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\dense-regen-r1")
OUT.mkdir(parents=True, exist_ok=True)

SCENES = {
    "05_huanghun": ("laid-back tropical groove, marimba melody with evolving phrases, "
                    "woodblock percussion, warm round bassline, call-and-response, "
                    "subtle variation, mellow swing, dusk ambience", range(5511, 5517)),
    "07_wuhou": ("laid-back funk, syncopated bass, rhodes chords, brushed drums, "
                 "shifting groove, vinyl warmth", range(5521, 5527)),
    "08_jingmian": ("filter disco house, funky filtered bassline, four-on-the-floor kick, "
                    "muted guitar chops, shimmering string stabs, warm vinyl crackle, "
                    "118 bpm", range(5531, 5537)),
}

report = []
for name, (prompt, seeds) in SCENES.items():
    candidates = []
    for seed in seeds:
        try:
            r = tools.generate(prompt=prompt, seed=seed, outdir=OUT / f"{name}_s{seed}")
            wav = r["audio_path"]
            m = tools.structure_metrics(wav)
            j = tools.ear_jury(wav)
            gaps = j["silence_gaps"]
            rec = {
                "scene": name, "seed": seed, "wav": wav,
                "copy_pct": m["copy_pct"],
                "thin_hit": j["thin_texture"]["thin_hit"],
                "thin_spans": j["thin_texture"]["thin_spans"],
                "silence_gaps": gaps,
                "hf_global": j["hf_energy_ratio"]["global"],
                "hf_seg_max": j["hf_energy_ratio"]["seg_max"],
            }
            candidates.append(rec)
            report.append(rec)
            print(f"[{name}] s{seed} copy={rec['copy_pct']:.3f} "
                  f"hf_seg={rec['hf_seg_max']:.4f} gaps={len(gaps)} "
                  f"thin={rec['thin_spans'] or '无'}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] s{seed} FAILED: {e}", flush=True)
    # 密集格全量强制：copy% / hf_seg / 静默缝 三线任一即拒收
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
        best = min(candidates, key=lambda c: c["copy_pct"], default=None)
        print(f"[警告] {name} 六连拒收（最低 copy%={best['copy_pct'] if best else 'N/A'}），"
              f"留档待主线裁决", flush=True)

(OUT / "regen-r1-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
