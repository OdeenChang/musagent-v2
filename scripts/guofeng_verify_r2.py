# -*- coding: utf-8 -*-
"""国风 sample-and-verify 第二轮（2026-07-30，二轮补听团灭后重抽）：
- 18_jieri：配方不变（首轮 s5415=82 接近达标，种子问题），新 seed 段 5441-5446
- 20_chama：换配方（两轮全灭水晶蛇=配方层问题）——wooden resonance/plucked 压水晶、
  low dry percussion 给历史感、删抽象词 resilient、slow 70 bpm 数字锁速，seed 5451-5456
拒收线（强制 v1）：copy%>0.45 拒收 + hf_seg_max>0.10 拒收。
排序键（一轮教训修正）：稀薄标记 → HF → copy%。每场景取前 2 交付听判。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\guofeng-verify-r2")
OUT.mkdir(parents=True, exist_ok=True)

SCENES = {
    "18_jieri": ("chinese traditional instrumental, festive percussion, "
                 "joyful folk melody, guzheng and dizi, lively", range(5441, 5447)),
    "20_chama": ("guzheng lead, chinese folk instrumental, wooden resonance, "
                 "plucked strings, low dry percussion, caravan bells accent, "
                 "pentatonic, sparse, slow 70 bpm", range(5451, 5457)),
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
            rec = {
                "scene": name, "seed": seed, "wav": wav, "prompt": prompt,
                "copy_pct": m["copy_pct"],
                "thin_hit": j["thin_texture"]["thin_hit"],
                "thin_spans": j["thin_texture"]["thin_spans"],
                "silence_gaps": j["silence_gaps"],
                "hf_global": j["hf_energy_ratio"]["global"],
                "hf_seg_max": j["hf_energy_ratio"]["seg_max"],
                "noise_floor": (j["noise_floor"].get("floor_hf_dbfs")
                                if j["noise_floor"].get("applicable") else None),
            }
            candidates.append(rec)
            report.append(rec)
            print(f"[{name}] s{seed} copy={rec['copy_pct']:.3f} "
                  f"hf_seg={rec['hf_seg_max']:.4f} thin={rec['thin_spans'] or '无'}",
                  flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] s{seed} FAILED: {e}", flush=True)
    # 强制拒收：copy%>0.45 或 hf_seg>0.10；幸存按 稀薄→HF→copy% 排序取前 2
    ok = [c for c in candidates
          if c["copy_pct"] <= 0.45 and c["hf_seg_max"] <= 0.10]
    ok.sort(key=lambda c: (c["thin_hit"], c["hf_seg_max"], c["copy_pct"]))
    for rank, c in enumerate(ok[:2], 1):
        fixed = OUT / f"{name}_s{c['seed']}_交付.wav"
        tools.loudness_fix(c["wav"], fixed)
        print(f"[交付 #{rank}] {fixed.name} copy={c['copy_pct']:.3f} "
              f"hf_seg={c['hf_seg_max']:.4f}", flush=True)
    if not ok:
        print(f"[警告] {name} 六连拒收，全部留档待大脑复盘", flush=True)

(OUT / "verify-r2-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
