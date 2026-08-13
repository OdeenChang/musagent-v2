# -*- coding: utf-8 -*-
"""机器耳朵二期检测器校准探针：织体坍缩 + 底噪，跑全部带标签样本。"""
import sys

sys.path.insert(0, r"E:\MusAgent-v2")
from evaluation.ear_jury import analyze

SAMPLES = [
    ("17慢速原版(全是底噪)", r"E:\MusAgent-v2\outputs\m1-batch\17_slow\17_慢速_交付.wav"),
    ("17慢速降噪版(还是有噪点)", r"E:\MusAgent-v2\outputs\m1-batch\17_slow\17_慢速降噪_交付.wav"),
    ("20茶马(水晶蛇)", r"E:\MusAgent-v2\outputs\guofeng-final\20_chama_交付.wav"),
    ("02钢琴(对照)", r"E:\MusAgent-v2\outputs\m1-batch\02_旧照片\final.wav"),
    ("c5-D13(ACE-Step应干净)", r"E:\MusAgent-v2\assets\c5-rockfix\交付\D13_交付.wav"),
    ("c5-D14(ACE-Step应干净)", r"E:\MusAgent-v2\assets\c5-rockfix\交付\D14_交付.wav"),
    ("v6b1(笛子,63-70s缝)", r"E:\MusAgent-v2\outputs\m1-batch\17_slow_v6\17_v6b1_交付.wav"),
    ("s4237卡农(keeper)", r"E:\MusAgent-v2\outputs\guofeng-piano-v4\17_piano4_s4237_交付.wav"),
]

for name, p in SAMPLES:
    try:
        r = analyze(p)
        nf = r["noise_floor"]
        tex = r["texture_collapse"]
        tex_s = (f"坍缩={tex['collapsed_segments'] or '无'}" if tex.get("applicable")
                 else f"坍缩n/a({tex.get('reason')})")
        print(f"{name}: 底噪HF={nf.get('floor_hf_dbfs')}dBFS "
              f"停顿帧={nf.get('quiet_frame_dbfs')}dBFS | {tex_s} | "
              f"缝={r['silence_gaps'] or '无'}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"{name}: ERROR {e!r:.120}", flush=True)
print("DONE", flush=True)
