# -*- coding: utf-8 -*-
"""T3 基线 v3（2026-07-31）：同题配对——口味噪声归零

v2（v1 老场景朴素英文）两张答题卡实测：朋友 55%、主线 60%，
且两人输家分布在 14 个不同的对——偏好被题材口味劫持（ADR-0008 的盲区）。
v3 口径：我方 20 个场景各自的朴素英文一句话（题材对齐、抽象词保留、
零配方工程），DiffRhythm 95s 裸跑单发零筛选，seeds 沿用 4201-4220。
同题对同题后，偏好纯粹反映制作水平。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\assets\baseline-wavs\t3-95s-en-sametheme")
OUT.mkdir(parents=True, exist_ok=True)

PROMPTS = [
    (1,  "海边告别",   "a sad piano piece about saying goodbye at the seaside"),
    (2,  "旧照片",     "nostalgic gentle piano, looking at old photos"),
    (3,  "熟悉的街角", "a warm familiar street corner, soft nostalgic music"),
    (4,  "孤琴怒潮",   "a lone piano with raging stormy emotions, dramatic"),
    (5,  "黄昏市集",   "a lively market at dusk, warm evening feeling"),
    (6,  "度假公路",   "driving on a holiday road trip, relaxed and happy groove"),
    (7,  "午后慵懒",   "lazy afternoon, slow mellow lofi music"),
    (8,  "镜面球午夜", "midnight disco under a mirror ball, funky dance groove"),
    (9,  "漂浮梦境",   "floating in a dream, soft ambient music"),
    (10, "凌晨四点",   "4 AM quiet night, sparse calm ambient piano"),
    (11, "雾中森林",   "walking in a foggy forest, misty mysterious atmosphere"),
    (12, "深海热泉",   "deep sea hydrothermal vent, dark deep ambient drone"),
    (13, "公路夜奔",   "night highway drive, energetic classic rock"),
    (14, "老城酒吧",   "slow blues rock in an old town bar at night"),
    (15, "逆光登台",   "walking on stage against the light, triumphant rock anthem"),
    (16, "天台烟花",   "watching fireworks on a rooftop, emotional guitar rock farewell"),
    (17, "江南婉约",   "graceful Jiangnan water town, gentle Chinese instruments"),
    (18, "节日喜庆",   "festive Chinese celebration, joyful and lively"),
    (19, "深山古寺",   "ancient temple deep in the mountains, quiet and meditative"),
    (20, "茶马古道",   "ancient tea horse road, historical Chinese journey feeling"),
]

meta = {}
for num, scene, en in PROMPTS:
    seed = 4200 + num
    try:
        r = tools.generate(prompt=en, seed=seed, outdir=OUT / f"scene_{num:02d}")
        used = seed
    except Exception as e:  # noqa: BLE001
        print(f"[{num}] seed {seed} 硬失败({e})，换 {seed + 1000} 补跑", flush=True)
        r = tools.generate(prompt=en, seed=seed + 1000, outdir=OUT / f"scene_{num:02d}")
        used = seed + 1000
    dst = OUT / f"baseline_{num:02d}.wav"
    tools.loudness_fix(r["audio_path"], dst)
    import soundfile as sf
    y, sr = sf.read(str(dst))
    dur = round(len(y) / sr, 1)
    meta[num] = {"seed": used, "scene": scene, "prompt_en_naive": en,
                 "duration_sec": dur,
                 "note": "2026-07-31 v3：同题朴素英文裸跑单发，零筛选"}
    print(f"[{num}] {scene} {dur}s seed={used} ✓", flush=True)

(OUT / "gen-meta.json").write_text(
    json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
