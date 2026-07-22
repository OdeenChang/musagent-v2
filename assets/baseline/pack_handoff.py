# -*- coding: utf-8 -*-
"""
pack_handoff.py — B 机回传一键打包（T3 收工命令）

收集所有回传物到一个 zip，避免多渠道遗漏：
  1. t3-results.json（打分结果，必含）
  2. wav/gen-meta.json（生成耗时/种子记录）
  3. 每风格选 1 个代表性 wav（默认取该风格第一条，--all-wavs 打全部）
  4. 终端日志（如存在 baseline_run.log / *.txt 则一并收）

用法（在 assets/baseline/ 下执行）：
  python pack_handoff.py                  # → handoff_YYYYMMDD_HHMM.zip
  python pack_handoff.py --all-wavs       # 20 个 wav 全打（约 120MB，注意传输）
退出码：0 正常；2 关键文件缺失（t3-results.json 不在）。
"""
import argparse
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser(description="B 机回传一键打包")
    ap.add_argument("--all-wavs", action="store_true", help="打包全部 20 个 wav（默认只打每风格 1 个代表）")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    results = ROOT / "t3-results.json"
    if not results.exists():
        print("ERROR: t3-results.json 不存在，先跑 python t3_baseline.py score", file=sys.stderr)
        return 2

    import json
    data = json.loads(results.read_text(encoding="utf-8"))
    done_ids = sorted(int(k) for k in data)
    print(f"t3-results.json：{len(done_ids)} 条结果", flush=True)

    out = args.out or ROOT / f"handoff_{time.strftime('%Y%m%d_%H%M')}.zip"
    wav_dir = ROOT / "wav"

    # 每风格代表 = 该风格第一条（测试集 id 1/5/9/13/17 为各风格首条）
    rep_ids = [1, 5, 9, 13, 17]

    files = [results]
    meta = wav_dir / "gen-meta.json"
    if meta.exists():
        files.append(meta)
    for extra in sorted(ROOT.glob("*.log")) + sorted(ROOT.glob("*.txt")):
        files.append(extra)

    wavs = sorted(wav_dir.glob("baseline_*.wav")) if wav_dir.exists() else []
    if args.all_wavs:
        chosen = wavs
    else:
        chosen = [w for w in wavs if int(w.stem.split("_")[1]) in rep_ids]
    files.extend(chosen)

    missing = [w for w in chosen if not w.exists()]
    if missing:
        print(f"注意：{len(missing)} 个代表 wav 缺失（{[w.name for w in missing]}），继续打包现有", flush=True)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            if f.exists():
                z.write(f, f.name if f.parent == ROOT else f"wav/{f.name}")
                print(f"  + {f.name} ({f.stat().st_size // 1024} KB)", flush=True)

    print(f"\n打包完成 → {out}（{out.stat().st_size // 1024 // 1024} MB）", flush=True)
    print("把这个 zip 发给 A 机即完成回传。", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
