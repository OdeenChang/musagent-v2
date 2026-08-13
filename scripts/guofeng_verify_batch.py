# -*- coding: utf-8 -*-
"""国风格 sample-and-verify 批次（M1.5 闭环首次实战）：
4 场景 × 6 seeds（54xx 新号段），评审团过滤 + 自动选幸存者 ×2/场景交付听判。
拒收线：copy%>0.45（c7 校准）；排序：稀薄标记少 → copy% 低 → HF 低（水晶蛇避嫌）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\guofeng-verify")
OUT.mkdir(parents=True, exist_ok=True)

SCENES = {
    "17_jiangnan": ("guzheng lead, flowing pentatonic arpeggios, airy xiao flute, "
                    "sparse, misty", range(5401, 5407)),
    "18_jieri": ("chinese traditional instrumental, festive percussion, "
                 "joyful folk melody, guzheng and dizi, lively", range(5411, 5417)),
    "19_gusi": ("guqin lead, zen chinese instrumental, xiao flute, temple bell accent, "
                "meditative, sparse", range(5421, 5427)),
    "20_chama": ("guzheng lead, chinese folk instrumental, caravan bells accent, "
                 "pentatonic, sparse, resilient", range(5431, 5437)),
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
                "scene": name, "seed": seed, "wav": wav,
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
                  f"thin={rec['thin_spans'] or '无'} hf={rec['hf_global']:.4f}",
                  flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] s{seed} FAILED: {e}", flush=True)
    # 评审团筛选：copy%≤0.45 过关，按 (稀薄标记, copy%) 排序取前 2 交付
    ok = [c for c in candidates if c["copy_pct"] <= 0.45]
    ok.sort(key=lambda c: (c["thin_hit"], c["copy_pct"]))
    for rank, c in enumerate(ok[:2], 1):
        fixed = OUT / f"{name}_s{c['seed']}_交付.wav"
        tools.loudness_fix(c["wav"], fixed)
        print(f"[交付 #{rank}] {fixed.name} copy={c['copy_pct']:.3f}", flush=True)
    if not ok:
        print(f"[警告] {name} 六连拒收，全部留档待大脑复盘", flush=True)

(OUT / "verify-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
