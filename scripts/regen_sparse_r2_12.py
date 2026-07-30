# -*- coding: utf-8 -*-
"""12 深海热泉整轮重抽（2026-07-30 深夜，19/20 后的唯一缺口）：
r1 六连拒收死因：copy% 高（0.55-0.70，drone 类天生重复）+ thin + 尾部死寂。
r2 调整：prompt 加 evolving/movement 类动词压 copy%；seeds 6181-6186。
注意：drone 类 copy% 偏高是品类属性（类比律动电子），若仍全灭，
主线裁决是否把 12 纳入 copy 豁免观察名单。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\sparse-regen-r2-12")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = ("deep sub drone, slow evolving sparse pulses, faint glassy shimmer, "
          "slow swelling movement, cavernous dark reverb")
SEEDS = range(6181, 6187)
TAIL_DEAD_SEC = 4.5

report = []
candidates = []
for seed in SEEDS:
    try:
        r = tools.generate(prompt=PROMPT, seed=seed, outdir=OUT / f"12_shenhai_s{seed}")
        wav = r["audio_path"]
        m = tools.structure_metrics(wav)
        j = tools.ear_jury(wav)
        gaps = j["silence_gaps"]
        dur = j["duration_sec"]
        tail_dead = any(g["end_sec"] >= dur - TAIL_DEAD_SEC for g in gaps)
        rec = {
            "scene": "12_shenhai", "seed": seed, "wav": wav,
            "copy_pct": m["copy_pct"],
            "thin_hit": j["thin_texture"]["thin_hit"],
            "thin_spans": j["thin_texture"]["thin_spans"],
            "tail_dead": tail_dead,
            "hf_global": j["hf_energy_ratio"]["global"],
            "hf_seg_max": j["hf_energy_ratio"]["seg_max"],
        }
        candidates.append(rec)
        report.append(rec)
        print(f"[12] s{seed} copy={rec['copy_pct']:.3f} hf_seg={rec['hf_seg_max']:.4f} "
              f"tail={'死' if tail_dead else '活'} thin={len(rec['thin_spans'])}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[12] s{seed} FAILED: {e}", flush=True)

ok = [c for c in candidates
      if not c["tail_dead"] and c["hf_seg_max"] <= 0.10 and c["copy_pct"] <= 0.45]
ok.sort(key=lambda c: (c["thin_hit"], c["hf_seg_max"], c["copy_pct"]))
for rank, c in enumerate(ok[:2], 1):
    fixed = OUT / f"12_shenhai_s{c['seed']}_交付.wav"
    tools.loudness_fix(c["wav"], fixed)
    print(f"[交付 #{rank}] {fixed.name} copy={c['copy_pct']:.3f} "
          f"hf_seg={c['hf_seg_max']:.4f}", flush=True)
if not ok:
    print("[警告] 12 又六连拒收——drone 类 copy% 天生高，建议主线裁决 copy 豁免", flush=True)

(OUT / "sparse-regen-r2-12-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
