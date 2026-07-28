# -*- coding: utf-8 -*-
"""
loudness_fix.py — 响度归一化补救（track-qa 技能，SKILL.md 工作流程第 2 步）

仅当"响度/削波不过而其余项通过"时使用：ffmpeg loudnorm 两遍法
（I=-14, TP=-1.5, LRA=11），修复后由调用方重新 probe。不改检测阈值。

用法：
  python loudness_fix.py <in.wav> <out.wav>
退出码：0 = 修复完成；2 = 失败。
依赖：ffmpeg（PATH 中）。
"""
import json
import re
import subprocess
import sys
from pathlib import Path

TARGET_I = "-14"
TARGET_TP = "-1.5"
TARGET_LRA = "11"


def run(cmd: list) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=600)


def loudnorm_fix(src: Path, dst: Path) -> dict:
    # 第一遍：测量
    r1 = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src),
              "-af", f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}:print_format=json",
              "-f", "null", "-"])
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", r1.stderr, re.S)
    if not m:
        raise RuntimeError(f"loudnorm 第一遍测量失败: {r1.stderr.strip()[-300:]}")
    measured = json.loads(m.group(0))

    # 第二遍：应用（带 measured_* 参数，线性模式）
    af = (
        f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}"
        f":measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true"
    )
    r2 = run(["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(src),
              "-af", af, str(dst)])
    if r2.returncode != 0 or not dst.exists() or dst.stat().st_size == 0:
        raise RuntimeError(f"loudnorm 第二遍应用失败: {r2.stderr.strip()[-300:]}")
    return {"src": str(src), "dst": str(dst), "measured": measured}


def main() -> int:
    if len(sys.argv) != 3:
        print("用法: python loudness_fix.py <in.wav> <out.wav>", file=sys.stderr)
        return 2
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    if not src.exists():
        print(f"ERROR: 文件不存在 {src}", file=sys.stderr)
        return 2
    try:
        info = loudnorm_fix(src, dst)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(json.dumps(info, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
