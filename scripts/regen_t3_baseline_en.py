# -*- coding: utf-8 -*-
"""T3 基线重制 v2（2026-07-31）：朴素英文单发

v1 重制（中文 prompt 裸跑）被用户判定质量差距过大、胜之不武——
中文 prompt 让基线额外吃了工具语言壁垒，不是能力差异。
v2 口径（用户拍板）：
1. v1 中文场景**逐字直译成朴素英文**——保留抽象情绪词/人声指涉，
   不加任何配方工程（不锁乐器、不写 BPM、不做排除约束）
2. DiffRhythm 95s 裸跑单发，零筛选零评审团，seeds 沿用 4201-4220
3. 这样盲听测到的增量纯净地属于"配方+评审团+迭代"三件套
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\assets\baseline-wavs\t3-95s-en")
OUT.mkdir(parents=True, exist_ok=True)

# (num, 中文原句, 朴素英文直译)
PROMPTS = [
    (1,  "雨夜便利店里的孤独感，慢一点的中文流行歌",
         "a slow Chinese pop song, lonely feeling in a convenience store on a rainy night"),
    (2,  "夏天海边初恋的感觉，甜甜的中文流行",
         "sweet Chinese pop, first love feeling at the seaside in summer"),
    (3,  "大学毕业季，和室友告别的不舍与祝福",
         "college graduation season, saying goodbye to roommates, reluctant and blessing"),
    (4,  "加班到深夜给自己打气的歌，温暖不丧",
         "a warm encouraging song for working overtime late at night, not sad"),
    (5,  "仗剑走天涯的江湖豪情，要有戏腔",
         "heroic swordsman Jianghu spirit, wandering the world, with Chinese opera style"),
    (6,  "烟雨江南的婉约思念，古筝和笛子",
         "misty rain Jiangnan, graceful longing, guzheng and dizi flute"),
    (7,  "春节全家团圆的喜庆歌，热闹有年味",
         "festive Chinese New Year family reunion song, lively and bustling"),
    (8,  "大漠边塞的苍凉与乡愁",
         "vast desert frontier, desolate and homesick"),
    (9,  "赛博朋克城市午夜飙车，合成器浪潮",
         "cyberpunk city midnight racing, synthwave"),
    (10, "音乐节现场万人蹦迪，EDM 大 drop",
         "music festival with ten thousand people dancing, big EDM drop"),
    (11, "漂浮在太空里的失重感，氛围电子",
         "floating weightless in space, ambient electronic"),
    (12, "健身房跑步机上越跑越燃，高 BPM",
         "running on a gym treadmill, more and more fired up, high BPM"),
    (13, "00 后整顿职场的态度，trap beat",
         "Gen Z attitude fixing the workplace, trap beat"),
    (14, "和发小多年后再聚的兄弟情义，boom bap",
         "childhood friends reuniting after years, brotherhood, boom bap"),
    (15, "凌晨三点睡不着的 emo 说唱，lofi",
         "3 AM cannot sleep, emo rap, lofi"),
    (16, "唱给老家县城的歌，方言感的旋律说唱",
         "a song for my small hometown county, dialect-flavored melodic rap"),
    (17, "80 年代东京都市夜驾，霓虹和海岸线",
         "80s Tokyo city night drive, neon lights and coastline"),
    (18, "周末午后咖啡馆的慵懒，funk 贝斯",
         "lazy weekend afternoon in a coffee shop, funk bass"),
    (19, "在老迪斯科舞厅失恋，复古合成器",
         "heartbroken in an old disco hall, retro synthesizers"),
    (20, "开着敞篷车沿海公路度假，轻松明亮",
         "driving a convertible on a coastal highway on vacation, relaxed and bright"),
]

meta = {}
for num, zh, en in PROMPTS:
    seed = 4200 + num
    try:
        r = tools.generate(prompt=en, seed=seed, outdir=OUT / f"scene_{num}")
        used = seed
    except Exception as e:  # noqa: BLE001
        print(f"[{num}] seed {seed} 硬失败({e})，换 {seed + 1000} 补跑", flush=True)
        r = tools.generate(prompt=en, seed=seed + 1000, outdir=OUT / f"scene_{num}")
        used = seed + 1000
    dst = OUT / f"baseline_{num:02d}.wav"
    tools.loudness_fix(r["audio_path"], dst)
    import soundfile as sf
    y, sr = sf.read(str(dst))
    dur = round(len(y) / sr, 1)
    meta[num] = {"seed": used, "prompt_zh": zh, "prompt_en_naive": en,
                 "duration_sec": dur,
                 "note": "2026-07-31 v2：朴素英文直译裸跑单发，零筛选"}
    print(f"[{num}] {dur}s seed={used} ✓", flush=True)

(OUT / "gen-meta.json").write_text(
    json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print("DONE", flush=True)
