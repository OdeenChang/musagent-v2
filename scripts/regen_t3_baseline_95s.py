# -*- coding: utf-8 -*-
"""T3 基线重制（2026-07-30）：95s 公平基线

旧基线死因：assets/baseline-wavs/t3/ 全是 v1 时代 30.7s@32k 残次品，
与我方 95s 成品对听="一个标准时长+一个 30s 奇差"（用户原话），无法构成对比。

重制口径（诚实基线三原则）：
1. v1 原始场景 prompt 逐字照抄（中文一句话，naive 用户输入）
2. 同引擎 DiffRhythm 裸跑单发——不过评审团、不挑 seed、不做任何筛选
   （基线=无 Agent 的引擎裸输出，这才衬得出 Agent 管线的价值）
3. seeds 沿用 4201-4220；硬失败才换 seed 并留痕
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\assets\baseline-wavs\t3-95s")
OUT.mkdir(parents=True, exist_ok=True)

OLD = Path(r"E:\MusAgent-v2\assets\baseline-wavs\t3\gen-meta.json")
meta = json.loads(OLD.read_text(encoding="utf-8"))

new_meta = {}
for num in sorted(meta, key=int):
    prompt = meta[num]["prompt"]
    seed = meta[num]["seed"]
    try:
        r = tools.generate(prompt=prompt, seed=seed, outdir=OUT / f"scene_{num}")
        used = seed
    except Exception as e:  # noqa: BLE001
        print(f"[{num}] seed {seed} 硬失败({e})，换 {seed + 1000} 补跑", flush=True)
        r = tools.generate(prompt=prompt, seed=seed + 1000, outdir=OUT / f"scene_{num}")
        used = seed + 1000
    wav = r["audio_path"]
    dst = OUT / f"baseline_{int(num):02d}.wav"
    tools.loudness_fix(wav, dst)
    import soundfile as sf
    y, sr = sf.read(str(dst))
    dur = round(len(y) / sr, 1)
    new_meta[num] = {"seed": used, "prompt": prompt, "duration_sec": dur,
                     "note": "2026-07-30 重制：DiffRhythm 裸跑单发无筛选"}
    print(f"[{num}] {dur}s seed={used} ✓", flush=True)

(OUT / "gen-meta.json").write_text(
    json.dumps(new_meta, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
