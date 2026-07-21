#!/usr/bin/env python3
"""T2: MusicGen-medium 生成五风格 30s 样本。

每个风格取 evaluation.md 测试集第一条为提示词，生成 30 秒器乐片段。
30s * 50 tokens/s = 1500 tokens；留余量用 1536。
"""
import time, soundfile as sf, json, sys, os
from pathlib import Path
from transformers import AutoProcessor, MusicgenForConditionalGeneration

# 五风格 × 一个代表性提示词（英文，MusicGen 对英文响应更好）
STYLES = {
    "pop": "slow emotional Chinese pop ballad, gentle piano and strings, rainy night loneliness, 80 bpm",
    "chinese_traditional": "Chinese traditional folk music, heroic Jianghu spirit, dramatic opera vocals, guzheng and dizi flute, epic and bold",
    "electronic": "cyberpunk city night driving music, synthesizer wave, neon lights, futuristic electronic beats, 120 bpm",
    "hiphop": "trap beat, attitude rap, confident swagger, 808 bass, modern Chinese hip hop instrumental, 90 bpm",
    "citypop": "80s Japanese city pop, nostalgic Tokyo night drive, neon lights and coastline, funky bass, catchy synth melody, 110 bpm",
}

MODEL_ID = "facebook/musicgen-medium"
OUT_DIR = Path(__file__).resolve().parent
MAX_TOKENS = 1536  # ~30s at 50 tok/s

t0 = time.time()
print(f"Loading {MODEL_ID} ...")
processor = AutoProcessor.from_pretrained(MODEL_ID)
model = MusicgenForConditionalGeneration.from_pretrained(MODEL_ID)
sr = model.config.audio_encoder.sampling_rate
print(f"Model ready in {time.time()-t0:.0f}s (sr={sr})")

results = {}
for style_key, prompt in STYLES.items():
    print(f"\n--- {style_key}: {prompt[:60]}... ---")
    inputs = processor(text=[prompt], padding=True, return_tensors="pt")
    t1 = time.time()
    audio = model.generate(**inputs, max_new_tokens=MAX_TOKENS)
    elapsed = time.time() - t1
    fname = f"l2_{style_key}_30s.wav"
    out_path = OUT_DIR / fname
    sf.write(str(out_path), audio[0, 0].numpy(), sr)
    duration = len(audio[0, 0]) / sr
    results[style_key] = {"prompt": prompt, "file": fname, "duration_s": round(duration, 1),
                          "gen_time_s": round(elapsed, 0), "sr": sr}
    print(f"  -> {fname}  {duration:.1f}s  gen in {elapsed:.0f}s")

total = time.time() - t0
print(f"\nAll done in {total:.0f}s ({total/60:.1f} min)")
print(json.dumps(results, ensure_ascii=False, indent=2))
