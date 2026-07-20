#!/usr/bin/env python3
"""audio_probe.py — MusAgent track-qa 音频硬指标检测探针（V3 验证版）

对单个音频文件执行三项硬检测并输出 JSON 质检报告：
  - 时长：ffprobe（缺失时 WAV 回退到 Python wave 模块）
  - True Peak / 削波：ffmpeg ebur128=peak=true
  - 综合响度：pyloudnorm（缺失时回退 ffmpeg ebur128 的 integrated 值）

用法：python3 audio_probe.py <audio_file> [--make-test-tone]
  --make-test-tone  先生成 3 秒 440Hz 测试音（stdlib wave，无依赖）再检测

判定阈值（与 skills/track-qa/SKILL.md 一致）：
  duration_sec ∈ [120, 240]；true_peak_dbtp < -1；loudness_lufs ∈ [-15, -13]
"""
import json, re, shutil, subprocess, sys, wave, math, struct

THRESHOLDS = {"duration": (120.0, 240.0), "true_peak": -1.0, "loudness": (-15.0, -13.0)}


def make_test_tone(path, seconds=3, freq=440.0, rate=48000, amp=0.5):
    frames = bytearray()
    for i in range(int(seconds * rate)):
        v = int(amp * 32767 * math.sin(2 * math.pi * freq * i / rate))
        frames += struct.pack("<h", v)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(bytes(frames))


def wav_duration(path):
    with wave.open(path, "rb") as w:
        return w.getnframes() / w.getframerate()


def ffprobe_duration(path):
    exe = shutil.which("ffprobe")
    if not exe:
        return None
    out = subprocess.run([exe, "-v", "error", "-show_entries", "format=duration",
                          "-of", "json", path], capture_output=True, text=True)
    return float(json.loads(out.stdout)["format"]["duration"])


def ffmpeg_ebur128(path):
    exe = shutil.which("ffmpeg")
    if not exe:
        return None, None
    p = subprocess.run([exe, "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = p.stderr[-2000:]
    i_match = re.search(r"I:\s*(-?\d+\.?\d*)\s*LUFS", tail)
    tp_matches = re.findall(r"Peak:\s*(-?\d+\.?\d*)\s*dBFS", tail)
    integrated = float(i_match.group(1)) if i_match else None
    true_peak = max(float(x) for x in tp_matches) if tp_matches else None
    return integrated, true_peak


def pyloudnorm_lufs(path):
    try:
        import pyloudnorm as pyln
        import soundfile as sf
    except ImportError:
        return None
    data, rate = sf.read(path)
    meter = pyln.Meter(rate)
    return float(meter.integrated_loudness(data))


def probe(path):
    duration = ffprobe_duration(path)
    duration_source = "ffprobe"
    if duration is None:
        duration, duration_source = wav_duration(path), "python-wave"
    ffmpeg_i, true_peak = ffmpeg_ebur128(path)
    loudness = pyloudnorm_lufs(path)
    loudness_source = "pyloudnorm"
    if loudness is None:
        loudness, loudness_source = ffmpeg_i, "ffmpeg-ebur128"
    (d_lo, d_hi), tp_max, (l_lo, l_hi) = THRESHOLDS["duration"], THRESHOLDS["true_peak"], THRESHOLDS["loudness"]
    report = {
        "audio_path": path,
        "duration_sec": round(duration, 1) if duration is not None else None,
        "duration_pass": duration is not None and d_lo <= duration <= d_hi,
        "true_peak_dbtp": true_peak,
        "peak_pass": true_peak is not None and true_peak < tp_max,
        "loudness_lufs": round(loudness, 1) if loudness is not None else None,
        "loudness_pass": loudness is not None and l_lo <= loudness <= l_hi,
        "_sources": {"duration": duration_source, "loudness": loudness_source,
                     "ffmpeg": bool(shutil.which("ffmpeg")), "ffprobe": bool(shutil.which("ffprobe"))},
    }
    report["overall_pass"] = report["duration_pass"] and report["peak_pass"] and report["loudness_pass"]
    return report


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--make-test-tone" in args:
        make_test_tone("test_tone.wav")
        args = [a for a in args if a != "--make-test-tone"] or ["test_tone.wav"]
    if not args:
        print(__doc__); sys.exit(1)
    print(json.dumps(probe(args[0]), ensure_ascii=False, indent=2))
