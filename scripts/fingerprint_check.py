# -*- coding: utf-8 -*-
"""
fingerprint_check.py — 录音级指纹查重（原创性自证第一层）

方法：Chromaprint 指纹 + 滑动对齐最小误码率（BER）。
同一录音的复制/变体 BER ≲ 0.35；无关曲目 ≈ 0.5（随机）。
覆盖：20 首定格成品 × assets/reference-tracks/disco 参考轨库。
输出：outputs/submission-pack/指纹查重.json + 终端汇总表。

用法：.venv/bin/python scripts/fingerprint_check.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import chromaprint

ROOT = Path(__file__).resolve().parent.parent
FINALS = ROOT / "outputs/submission-pack/01-成品20首"
REFS = ROOT / "assets/reference-tracks/disco"
OUT = ROOT / "outputs/submission-pack/指纹查重.json"

# popcount 查找表（uint8 → 1 比特数）
POP = np.unpackbits(np.arange(256, dtype=np.uint8)[:, None], axis=1).sum(axis=1).astype(np.uint8)


def fingerprint(path: Path) -> np.ndarray:
    data, sr = sf.read(path)
    if data.ndim > 1:
        data = data.mean(axis=1)
    mono = (np.clip(data, -1, 1) * 32767).astype(np.int16)
    fp = chromaprint.Fingerprinter()
    fp.start(sr, 1)
    fp.feed(mono.tobytes())
    raw, _algo = chromaprint.decode_fingerprint(fp.finish())
    return np.array(raw, dtype=np.int64).astype(np.uint32)  # 解码返回有符号 int32，按位截为 uint32


def min_ber(a: np.ndarray, b: np.ndarray) -> tuple[float, int]:
    """短序列 a 在长序列 b 上滑动，返回 (最小误码率, 最佳偏移)。"""
    if len(a) > len(b):
        a, b = b, a
    best, best_off = 1.0, 0
    xor_pop = lambda x, y: POP[np.frombuffer(np.bitwise_xor(x, y).tobytes(), dtype=np.uint8)].mean()
    for off in range(len(b) - len(a) + 1):
        ber = xor_pop(a, b[off:off + len(a)]) / 8  # uint32 → 4 字节，均值已是每字节；/8→每比特
        if ber < best:
            best, best_off = float(ber), off
    return best, best_off


def main() -> int:
    finals = {f.stem: fingerprint(f) for f in sorted(FINALS.glob("*.wav"))}
    refs = {f.stem: fingerprint(f) for f in sorted(REFS.glob("*.wav"))}
    print(f"指纹: 成品 {len(finals)} 条, 参考轨 {len(refs)} 条", flush=True)

    results = {}
    worst = []
    for name, fp_a in finals.items():
        row = {}
        for rname, fp_b in refs.items():
            ber, off = min_ber(fp_a, fp_b)
            row[rname] = {"ber": round(ber, 4), "offset": off}
        top = min(row.items(), key=lambda kv: kv[1]["ber"])
        results[name] = {"closest": top[0], "ber": top[1]["ber"], "detail": row}
        verdict = "⚠️ 疑似复制" if top[1]["ber"] <= 0.35 else "✓"
        print(f"{verdict} {name}  最近={top[0][:40]}  BER={top[1]['ber']:.3f}", flush=True)
        worst.append((top[1]["ber"], name, top[0]))

    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n全库最近 TOP3: ")
    for ber, n, r in sorted(worst)[:3]:
        print(f"  {n} ↔ {r[:50]}  BER={ber:.3f}")
    print(f"明细 → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
