# -*- coding: utf-8 -*-
"""05/07 v3 + 08 加抽（2026-07-30 深夜）：
- 05 v3：加单亮度词治哑（bright clear marimba tone，不堆叠防水晶）；copy% 降级观察
  （s5611 copy 0.642 用户未判机械——groove 乐种正常带，真病=哑，人评终审）
- 07 v3：soft/mellow 收敛"吵"（s5625=80"合成味重、比慵懒吵"）；copy% 0.45 维持
  （funk 不豁免，s5521 0.460 可闻机械实证）
- 08 加抽 3 条"更花"候选（s5632=87"律动还可以更花一点"）：winner 配方 + playful drum fills
执法：05=hf≤0.10+静默缝；07=copy≤0.45+hf≤0.10+静默缝；08=仅静默缝（loop 豁免）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\dense-regen-r3")
OUT.mkdir(parents=True, exist_ok=True)

SCENES = {
    "05_huanghun": {
        "prompt": "tropical marimba groove, bright clear marimba tone, "
                  "warm bassline, laid-back swing, sparse",
        "seeds": range(5711, 5717), "enforce_copy": False,
    },
    "07_wuhou": {
        "prompt": "mellow funk groove, soft syncopated bass, brushed drums, "
                  "warm vinyl, slow 80 bpm, sparse",
        "seeds": range(5721, 5727), "enforce_copy": True,
    },
    "08_jingmian": {
        "prompt": "classic disco, lush string stabs, funky octave bassline, "
                  "four-on-the-floor kick, wah guitar chops, groovy swing, "
                  "playful drum fills, 115 bpm",
        "seeds": range(5731, 5734), "enforce_copy": False,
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

(OUT / "regen-r3-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
