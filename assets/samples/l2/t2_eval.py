#!/usr/bin/env python3
"""批量质检 + CLAP 打分 L2 五风格样本。"""
import json, sys, os, time, numpy as np
from pathlib import Path

L2_DIR = Path(__file__).resolve().parent
WAVS = sorted(L2_DIR.glob("l2_*_30s.wav"))

print(f"Found {len(WAVS)} wav files")

# ---- QA probe (reuse audio_probe logic inline) ----
import subprocess, re, shutil

def probe(path):
    # duration via ffprobe
    out = subprocess.run([shutil.which("ffprobe"), "-v", "error", "-show_entries",
                          "format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True)
    duration = float(json.loads(out.stdout)["format"]["duration"])
    # ebur128 via ffmpeg
    p = subprocess.run([shutil.which("ffmpeg"), "-i", str(path), "-af",
                        "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = p.stderr[-2000:]
    i_match = re.search(r"I:\s*(-?\d+\.?\d*)\s*LUFS", tail)
    tp_matches = re.findall(r"Peak:\s*(-?\d+\.?\d*)\s*dBFS", tail)
    integrated = float(i_match.group(1)) if i_match else None
    true_peak = max(float(x) for x in tp_matches) if tp_matches else None
    # pyloudnorm
    import pyloudnorm as pyln
    import soundfile as sf
    data, rate = sf.read(str(path))
    meter = pyln.Meter(rate)
    loudness = float(meter.integrated_loudness(data))
    return {"duration_sec": round(duration, 1), "true_peak_dbtp": true_peak,
            "loudness_lufs": round(loudness, 1)}

# ---- CLAP ----
import laion_clap
model = laion_clap.CLAP_Module(enable_fusion=False)
model.load_ckpt(ckpt=r"C:\Users\15007\.cache\huggingface\hub\models--lukewys--laion_clap\snapshots\b3708341862f581175dba5c356a4ebf74a9b6651\630k-audioset-best.pt")

# Style descriptions matching what we prompted
STYLE_TEXTS = {
    "pop": "slow emotional Chinese pop ballad, gentle piano and strings, rainy night loneliness",
    "chinese_traditional": "Chinese traditional folk music, heroic Jianghu spirit, dramatic opera vocals, guzheng and dizi flute",
    "electronic": "cyberpunk city night driving music, synthesizer wave, futuristic electronic beats",
    "hiphop": "trap beat, attitude rap, confident swagger, 808 bass, modern Chinese hip hop instrumental",
    "citypop": "80s Japanese city pop, nostalgic Tokyo night drive, funky bass, catchy synth melody",
}

# Unrelated contrast text
CONTRAST = "aggressive heavy metal with distorted guitars and fast drums, screaming vocals"

results = []
for wav in WAVS:
    style_key = wav.stem.replace("l2_", "").replace("_30s", "")
    print(f"\n--- {style_key} ---")
    qa = probe(wav)
    print(f"  QA: {qa['duration_sec']}s, {qa['true_peak_dbtp']} dBTP, {qa['loudness_lufs']} LUFS")

    audio_emb = model.get_audio_embedding_from_filelist([str(wav)], use_tensor=False)
    target_text = STYLE_TEXTS.get(style_key, STYLE_TEXTS["pop"])
    texts = [target_text, CONTRAST]
    text_emb = model.get_text_embedding(texts, use_tensor=False)

    a = audio_emb[0] / np.linalg.norm(audio_emb[0])
    sims = [float(np.dot(a, t / np.linalg.norm(t))) for t in text_emb]

    print(f"  CLAP target={sims[0]:.4f} contrast={sims[1]:.4f} discrim={sims[0] > sims[1]}")
    results.append({"style": style_key, "file": wav.name, **qa,
                    "clap_target": round(sims[0], 4),
                    "clap_contrast": round(sims[1], 4),
                    "clap_discrimination_ok": sims[0] > sims[1]})

print("\n" + "="*60)
print(json.dumps(results, ensure_ascii=False, indent=2))

# summary
clap_scores = [r["clap_target"] for r in results]
print(f"\nCLAP mean: {np.mean(clap_scores):.4f}  std: {np.std(clap_scores):.4f}")
