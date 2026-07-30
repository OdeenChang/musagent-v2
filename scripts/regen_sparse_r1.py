# -*- coding: utf-8 -*-
"""钢琴/氛围/06 大重抽（2026-07-30 深夜，8 场景 ×6 seeds）：
死因：01/09/10/12 尾部死寂 / 02 钢琴偏合成 / 04 纯合成 0 分 / 06 中段糟糕+一轨乱 / 11 糊+稀薄段没声。
配方=各场景 m1-batch 当选 prompt 不动词（除 11 按用户设计洞察改"慢慢弹奏"方向）。
执法（新口径）：
- 尾部死寂：全格拒收（01/09/10/12 四连实证）
- 中段静默缝：06（密集格）拒收；钢琴/氛围（稀疏格）观察
- copy%：钢琴/氛围 ≤0.45；06 律动电子豁免
- hf_seg：全场景 ≤0.10（06 乐器=rhodes/吉他/贝斯，原声系维持线）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\sparse-regen-r1")
OUT.mkdir(parents=True, exist_ok=True)

SCENES = {
    "01_haibian": {
        "prompt": "solo grand piano, piano only, no other instruments, flowing broken chords, "
                  "slow swelling waves, sparse low bass, minor key, wide reverb",
        "seeds": range(6101, 6107), "dense": False, "enforce_copy": True,
    },
    "02_jiuzhaopian": {
        "prompt": "solo grand piano, piano only, flowing arpeggios, evolving melody, "
                  "warm chords, rubato, gentle swells, no other instruments",
        "seeds": range(6111, 6117), "dense": False, "enforce_copy": True,
    },
    "04_guqin": {
        "prompt": "solo grand piano, piano only, no other instruments, fast surging arpeggios, "
                  "low pounding octaves, minor key, relentless driving rhythm, dynamic swells",
        "seeds": range(6121, 6127), "dense": False, "enforce_copy": True,
    },
    "06_dujia": {
        "prompt": "laid-back swing groove, warm rhodes, walking bass, bright guitar licks, "
                  "evolving fills, no vocals",
        "seeds": range(6131, 6137), "dense": True, "enforce_copy": False,
    },
    "09_piaofu": {
        "prompt": "ambient pads, sparse piano notes, slow gliding melody, vast reverb, no drums",
        "seeds": range(6141, 6147), "dense": False, "enforce_copy": True,
    },
    "10_lingchen": {
        "prompt": "sparse ambient piano, soft slow chords, faint room tone, vinyl crackle, "
                  "evolving airy pads, distant night ambience, no drums, hushed, minimal",
        "seeds": range(6151, 6157), "dense": False, "enforce_copy": True,
    },
    "11_wuzhong": {
        "prompt": "shifting fog drones, evolving breathy pads, slow gentle piano notes, "
                  "soft breathing dynamics, slow swells, sub pulses, misty",
        "seeds": range(6161, 6167), "dense": False, "enforce_copy": True,
    },
    "12_shenhai": {
        "prompt": "deep sub drone, slow sparse pulses, faint glassy shimmer, "
                  "cavernous dark reverb",
        "seeds": range(6171, 6177), "dense": False, "enforce_copy": True,
    },
}

TAIL_DEAD_SEC = 4.5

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
            gaps = j["silence_gaps"]
            dur = j["duration_sec"]
            tail_dead = any(g["end_sec"] >= dur - TAIL_DEAD_SEC for g in gaps)
            mid_gap = any(g["end_sec"] < dur - TAIL_DEAD_SEC for g in gaps)
            rec = {
                "scene": name, "seed": seed, "wav": wav,
                "copy_pct": m["copy_pct"],
                "thin_hit": j["thin_texture"]["thin_hit"],
                "thin_spans": j["thin_texture"]["thin_spans"],
                "silence_gaps": gaps, "tail_dead": tail_dead, "mid_gap": mid_gap,
                "hf_global": j["hf_energy_ratio"]["global"],
                "hf_seg_max": j["hf_energy_ratio"]["seg_max"],
            }
            candidates.append(rec)
            report.append(rec)
            print(f"[{name}] s{seed} copy={rec['copy_pct']:.3f} "
                  f"hf_seg={rec['hf_seg_max']:.4f} tail={'死' if tail_dead else '活'} "
                  f"midgap={mid_gap} thin={len(rec['thin_spans'])}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] s{seed} FAILED: {e}", flush=True)
    ok = [c for c in candidates if not c["tail_dead"] and c["hf_seg_max"] <= 0.10]
    if cfg["dense"]:
        ok = [c for c in ok if not c["mid_gap"]]
    if cfg["enforce_copy"]:
        ok = [c for c in ok if c["copy_pct"] <= 0.45]
    ok.sort(key=lambda c: (c["thin_hit"], c["hf_seg_max"], c["copy_pct"]))
    for rank, c in enumerate(ok[:2], 1):
        fixed = OUT / f"{name}_s{c['seed']}_交付.wav"
        tools.loudness_fix(c["wav"], fixed)
        print(f"[交付 #{rank}] {fixed.name} copy={c['copy_pct']:.3f} "
              f"hf_seg={c['hf_seg_max']:.4f}", flush=True)
    if not ok:
        print(f"[警告] {name} 六连拒收，留档待主线裁决", flush=True)

(OUT / "sparse-regen-r1-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
