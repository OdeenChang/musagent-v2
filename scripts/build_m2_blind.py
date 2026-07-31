# -*- coding: utf-8 -*-
"""M2 盲听包组装（2026-07-30，20/20 定格后）：
20 对（我方当选 vs T3 基线），A/B 随机分配，全部响度归一到 -14 LUFS 保证公平。
产出：
  outputs/m2-blind/盲听问卷/pair_XX_A.wav + pair_XX_B.wav + 答题卡.md  ← 发给听众
  outputs/m2-blind/密钥.json                                            ← 主线留存，绝不外发
验收线（立项书 §3）：≥3 名不知情听众 + 主线，≥4/5 偏好我方 = 胜。
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, r"E:\MusAgent-v2")
from musagent.orchestrator import tools

OUT = Path(r"E:\MusAgent-v2\outputs\m2-blind")
PUB = OUT / "盲听问卷"
PUB.mkdir(parents=True, exist_ok=True)

B = Path(r"E:\MusAgent-v2\assets\baseline-wavs\t3-95s-en-sametheme")  # 2026-07-31 v3：同题朴素英文裸跑
# (编号, 场景, 我方当选 wav)
OURS = [
    ("01", "海边告别",   r"outputs\sparse-regen-r1\01_haibian_s6106_交付.wav"),
    ("02", "旧照片",     r"outputs\sparse-regen-r1\02_jiuzhaopian_s6114_交付.wav"),
    ("03", "熟悉的街角", r"outputs\m1-batch\03_熟悉的街角\final.wav"),
    ("04", "孤琴怒潮",   r"outputs\sparse-regen-r1\04_guqin_s6124_交付.wav"),
    ("05", "黄昏市集",   r"outputs\dense-regen-r4\05_huanghun_s5816_交付.wav"),
    ("06", "度假公路",   r"outputs\sparse-regen-r1\06_dujia_s6133_交付.wav"),
    ("07", "午后慵懒",   r"outputs\dense-regen-r4\07_wuhou_s5823_标定听判.wav"),
    ("08", "镜面球午夜", r"outputs\dense-regen-r2\08_jingmian_s5632_交付.wav"),
    ("09", "漂浮梦境",   r"outputs\sparse-regen-r1\09_piaofu_s6141_rit_交付.wav"),
    ("10", "凌晨四点",   r"outputs\sparse-regen-r1\10_lingchen_s6153_交付.wav"),
    ("11", "雾中森林",   r"outputs\sparse-regen-r1\11_wuzhong_s6166_交付.wav"),
    ("12", "深海热泉",   r"outputs\sparse-regen-r2-12\12_shenhai_s6182_交付.wav"),
    ("13", "公路夜奔",   r"assets\c7-rock-curation\听判\D13_s5302.wav"),
    ("14", "老城酒吧",   r"assets\c7-rock-curation\听判\D14_s5311.wav"),
    ("15", "逆光登台",   r"assets\c7-rock-curation\听判\D15_s5325.wav"),
    ("16", "天台烟花",   r"assets\c7-rock-curation\听判\D16_s5333.wav"),
    ("17", "江南婉约",   r"outputs\guofeng-verify\17_jiangnan_s5404_交付.wav"),
    ("18", "节日喜庆",   r"outputs\guofeng-verify-r2\18_jieri_s5442_交付.wav"),
    ("19", "深山古寺",   r"outputs\guofeng-verify\19_gusi_s5423_rit_交付.wav"),
    ("20", "茶马古道",   r"outputs\guofeng-verify-r2\20_chama_s5456_交付.wav"),
]

rng = random.Random(20260730)
key = {}
missing = []
for num, scene, ours_rel in OURS:
    ours = Path(r"E:\MusAgent-v2") / ours_rel
    base = B / f"baseline_{num}.wav"
    for p in (ours, base):
        if not p.exists():
            missing.append(str(p))
    if missing:
        continue
    a_is_ours = rng.random() < 0.5
    a_src, b_src = (ours, base) if a_is_ours else (base, ours)
    a_out = PUB / f"pair_{num}_A.wav"
    b_out = PUB / f"pair_{num}_B.wav"
    tools.loudness_fix(a_src, a_out)
    tools.loudness_fix(b_src, b_out)
    key[num] = {"scene": scene, "A": "ours" if a_is_ours else "baseline",
                "B": "baseline" if a_is_ours else "ours",
                "ours_src": ours_rel}
    print(f"[pair {num}] {scene} A={'我方' if a_is_ours else '基线'} 归一完成", flush=True)

if missing:
    print("缺失文件：", *missing, sep="\n  ")
    sys.exit(1)

(OUT / "密钥.json").write_text(
    json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")

card = ["# M2 盲听答题卡", "",
        "每对两条（A/B），都是 95 秒纯音乐。请整体听完后选**你更喜欢的一条**，",
        "凭直觉即可，不需要理由，没有对错。20 对共约 63 分钟，可分次完成。", "",
        "| 对 | 你的选择（A 或 B） |", "|---|---|"]
for num, scene, _ in OURS:
    card.append(f"| {num} |  |")
card += ["", "听完把本表发回即可，谢谢！"]
(PUB / "答题卡.md").write_text("\n".join(card), encoding="utf-8")
print("DONE —— 密钥在 outputs/m2-blind/密钥.json（勿外发）", flush=True)
