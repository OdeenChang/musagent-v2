# -*- coding: utf-8 -*-
"""
T3 / V1 基线：20 条测试集裸提示词生成 + 自动打分（MusicGen-medium, CPU）

用法（在本文件所在目录执行）：
    python t3_baseline.py generate --start 1 --end 5    # 生成第 1-5 条（每批约 50 分钟）
    python t3_baseline.py generate                      # 生成全部剩余（自动跳过已完成）
    python t3_baseline.py score                         # 对已存在的 wav 跑 QA+CLAP，写 t3-results.json

纪律（docs/evaluation.md 第3、5节）：
- 提示词 = 中文原始指令，逐字不改；每条只生成 1 次，失败不重试、不挑选；
- 种子固定在 testset-v1.json 中（seed=4200+id），任何人重跑结果一致；
- wav 不入 git（.gitignore 已排除）；结果只认 t3-results.json。

Windows 注意：print 均 flush=True（PowerShell 后台任务 stdout 全缓冲的坑）；
CLAP 权重走 hf_hub_download（HF_ENDPOINT 可设 https://hf-mirror.com，B 机直连亦可）。
"""

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TESTSET = ROOT / "testset-v1.json"
WAV_DIR = ROOT / "wav"
RESULTS = ROOT / "t3-results.json"
MODEL_ID = "facebook/musicgen-medium"
MAX_NEW_TOKENS = 1536  # ~30s @ 32kHz

# Windows PowerShell 默认 GBK，含非 GBK 字符会 UnicodeEncodeError（B 机实测踩坑）——强制 UTF-8
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_testset() -> dict:
    with open(TESTSET, "r", encoding="utf-8") as f:
        return json.load(f)


def wav_path(item_id: int) -> Path:
    return WAV_DIR / f"baseline_{item_id:02d}.wav"


# ---------------------------------------------------------------- generate
def cmd_generate(start: int, end: int) -> None:
    import torch
    import soundfile as sf
    from transformers import AutoProcessor, MusicgenForConditionalGeneration, set_seed

    data = load_testset()
    items = [it for it in data["items"] if start <= it["id"] <= end]
    WAV_DIR.mkdir(exist_ok=True)

    todo = [it for it in items if not wav_path(it["id"]).exists()]
    skipped = len(items) - len(todo)
    log(f"本批范围 {start}-{end}：共 {len(items)} 条，已完成跳过 {skipped} 条，待生成 {len(todo)} 条")
    if not todo:
        return

    log("加载 MusicGen-medium（首次约 3-5 分钟）...")
    t0 = time.time()
    processor = AutoProcessor.from_pretrained(MODEL_ID)
    model = MusicgenForConditionalGeneration.from_pretrained(MODEL_ID)
    model.eval()
    log(f"模型加载完成，耗时 {time.time() - t0:.0f}s")

    # dummy warmup：PyTorch CPU 首次推理有 JIT/线程池初始化开销（B 机实测首条 1098s vs 后续 547s，
    # 约 2x），先跑一条 2s 废片消化 warmup，不计入任何结果
    log("warmup：跑一条 2s 废片消化首次推理开销（约 1-2 分钟，属正常）...")
    set_seed(0)
    w_inputs = processor(text=["warmup tone"], padding=True, return_tensors="pt")
    with torch.no_grad():
        model.generate(**w_inputs, max_new_tokens=102)
    log("warmup 完成，开始正式生成")

    meta_path = WAV_DIR / "gen-meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    for it in todo:
        prompt = it["instruction"]  # 裸提示词：中文原句，逐字不改
        log(f"--- 生成 #{it['id']:02d} [{it['style']}/{it['scene']}] seed={it['seed']}")
        log(f"    prompt: {prompt}")
        t1 = time.time()
        set_seed(it["seed"])  # 固定种子，保证可复现
        inputs = processor(text=[prompt], padding=True, return_tensors="pt")
        with torch.no_grad():
            audio = model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS)
        sr = model.config.audio_encoder.sampling_rate
        out = audio[0, 0].cpu().numpy()
        sf.write(wav_path(it["id"]), out, sr)
        secs = time.time() - t1
        meta[str(it["id"])] = {"gen_seconds": round(secs, 1), "seed": it["seed"], "prompt": prompt}
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"    完成 {wav_path(it['id']).name}，{len(out) / sr:.1f}s 音频，耗时 {secs:.0f}s")

    log("本批结束。可继续下一批或运行 score。")


# ---------------------------------------------------------------- score
def true_peak_dbtp(path: Path) -> tuple:
    """优先 ffmpeg ebur128 真峰值；失败退回样本峰值（标注 approx）。"""
    try:
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
             "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True, text=True, timeout=120)
        # ffmpeg 汇总段形如 "Peak:       -6.0 dBFS"（多声道多行），取最大值
        import re
        peaks = re.findall(r"Peak:\s*(-?[\d.]+)\s*dB", r.stderr[-2000:])
        if peaks:
            return max(float(x) for x in peaks), False
    except Exception:
        pass
    return None, True  # 调用方用样本峰值兜底


def cmd_score() -> None:
    import numpy as np
    import soundfile as sf
    import pyloudnorm as pyln

    data = load_testset()
    anti = data["clap_anti_global"]
    wavs = sorted(WAV_DIR.glob("baseline_*.wav"))
    if not wavs:
        log("wav/ 下没有 baseline_*.wav，先跑 generate。")
        sys.exit(1)
    log(f"发现 {len(wavs)} 个 wav，开始打分...")

    # CLAP 只加载一次
    from huggingface_hub import hf_hub_download
    from laion_clap import CLAP_Module
    log("加载 CLAP 权重（hf_hub_download，可走镜像）...")
    ckpt = hf_hub_download("lukewys/laion_clap", "630k-audioset-best.pt")
    clap = CLAP_Module(enable_fusion=False)
    clap.load_ckpt(ckpt)
    log("CLAP 就绪")

    results = {}
    if RESULTS.exists():
        results = json.loads(RESULTS.read_text(encoding="utf-8"))

    meter = pyln.Meter(32000)
    by_id = {it["id"]: it for it in data["items"]}

    for w in wavs:
        item_id = int(w.stem.split("_")[1])
        it = by_id[item_id]
        audio, sr = sf.read(w)
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        dur = len(audio) / sr

        peak, approx = true_peak_dbtp(w)
        if approx:
            peak = 20 * math.log10(max(float(np.abs(audio).max()), 1e-9))
        lufs = float(meter.integrated_loudness(audio.astype("float64")))

        a_emb = clap.get_audio_embedding_from_filelist([str(w)], use_tensor=False)
        t_emb = clap.get_text_embedding([it["clap_target"], anti], use_tensor=False)

        def cos(x, y):
            return float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-12))

        s_target = cos(a_emb[0], t_emb[0])
        s_anti = cos(a_emb[0], t_emb[1])

        results[str(item_id)] = {
            "style": it["style"], "scene": it["scene"], "instruction": it["instruction"],
            "duration_s": round(dur, 1),
            "true_peak_dbtp": round(peak, 1), "peak_approx": approx,
            "loudness_lufs": round(lufs, 1),
            "clap_target": round(s_target, 4), "clap_anti": round(s_anti, 4),
            "clap_ok": s_target > s_anti,
            "clipped": peak > -1.0,
        }
        log(f"#{item_id:02d} dur={dur:.1f}s peak={peak:.1f}{'~' if approx else ''} "
            f"lufs={lufs:.1f} clap={s_target:.4f}/{s_anti:.4f} "
            f"{'OK' if s_target > s_anti else 'FAIL'}{' [CLIP]' if peak > -1.0 else ''}")

    RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    ok = sum(1 for r in results.values() if r["clap_ok"])
    scores = [r["clap_target"] for r in results.values()]
    clips = sum(1 for r in results.values() if r["clipped"])
    log(f"汇总：{len(results)} 条 | CLAP 均值 {sum(scores)/len(scores):.4f} | "
        f"判别 {ok}/{len(results)} | 削波 {clips} 条 | 结果已写 {RESULTS.name}")
    log("把 t3-results.json 发回 A 机即完成 T3。")


def main() -> None:
    ap = argparse.ArgumentParser(description="T3/V1 基线生成与打分")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="生成音频（自动跳过已完成）")
    g.add_argument("--start", type=int, default=1)
    g.add_argument("--end", type=int, default=20)
    sub.add_parser("score", help="QA + CLAP 打分")
    args = ap.parse_args()

    if args.cmd == "generate":
        cmd_generate(args.start, args.end)
    else:
        cmd_score()


if __name__ == "__main__":
    main()
