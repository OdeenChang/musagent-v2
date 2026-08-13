# -*- coding: utf-8 -*-
"""一次性校准脚本：多阈值 × 多特征，对 R3 缝合轨（负样本）vs T3 直出（对照）扫描。"""
import sys, json
sys.path.insert(0, r"E:\MusAgent-v2\evaluation")
import numpy as np
import librosa
from scipy.signal import find_peaks
from structure_metrics import _robust_z

R3 = r"E:\AI_Project\outputs\brief-20260721-oden-r3\full_track_loudfix.wav"
T3 = [
    r"E:\MusAgent-v2\assets\baseline-wavs\t3\t3_01.wav",
    r"E:\MusAgent-v2\assets\baseline-wavs\t3\t3_08.wav",
    r"E:\MusAgent-v2\assets\baseline-wavs\t3\t3_13.wav",
]

def scan(path, sr=22050, hop=512):
    y, sr = librosa.load(path, sr=sr, mono=True)
    fps = sr / hop
    S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128, hop_length=hop, power=2.0)
    X = librosa.power_to_db(S, ref=np.max)
    X /= (np.linalg.norm(X, axis=0, keepdims=True) + 1e-9)
    d_mel = 1.0 - np.sum(X[:, :-1] * X[:, 1:], axis=0)
    # onset 强度（节奏/能量突变更敏感）
    ons = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    feats = {"mel": d_mel, "onset": ons}
    out = {}
    for name, d in feats.items():
        for smooth in (0.25, 0.5, 1.0):
            win = max(1, int(round(smooth * fps)))
            ds = np.convolve(d, np.ones(win) / win, mode="same")
            z = _robust_z(ds)
            row = {}
            for zt in (3.0, 4.0, 5.0):
                peaks, _ = find_peaks(z, height=zt, distance=int(2.0 * fps))
                times = [round(float(p) / fps, 1) for p in peaks]
                cv = None
                if len(peaks) >= 3:
                    iv = np.diff(peaks) / fps
                    cv = round(float(np.std(iv) / (np.mean(iv) + 1e-9)), 2)
                row[f"z{zt}"] = {"n": len(peaks), "times": times[:20], "cv": cv}
            out[f"{name}-s{smooth}"] = row
    return out

result = {"R3_stitched": scan(R3)}
for t in T3:
    try:
        result[t.split("\\")[-1]] = scan(t)
    except Exception as e:
        result[t.split("\\")[-1]] = repr(e)
print(json.dumps(result, ensure_ascii=False, indent=1))
