# -*- coding: utf-8 -*-
"""
loudness_fix.py — 响度归一化补救（track-qa 技能，SKILL.md 工作流程第 2 步）

仅当"响度/削波不过而其余项通过"时使用。M1 修订（2026-07-28）：
弃用 ffmpeg loudnorm 两遍法（线性模式实测与 pyloudnorm 口径偏差达 4dB，
交付 -18.1 LUFS 不合格），改为闭环校准——pyloudnorm 实测→纯增益→真峰值
限幅→复测微调，与 audio_probe 同一测量口径，自证合格才交付。

目标（M2 入场券）：loudness_lufs ∈ [-15, -13]，true peak < -1 dBTP。
用法：python loudness_fix.py <in.wav> <out.wav>
退出码：0 = 修复完成；2 = 失败。
依赖：ffmpeg（PATH 中）、pyloudnorm、soundfile、numpy。
"""
import json
import re
import subprocess
import sys
from pathlib import Path

TARGET_LUFS = -14.0
TP_CEIL_DB = -1.5          # 真峰值限幅目标（audio_probe 门槛 -1，留 0.5 余量）
MAX_ADJUST_ROUNDS = 3


def measure(path: Path) -> tuple[float, float]:
    """返回 (loudness_lufs, true_peak_dbtp)。与 audio_probe 同口径：
    响度=BS.1770 多声道；真峰值=ffmpeg ebur128 过采样（非样本峰值！
    样本峰值对 inter-sample 峰会低报 ~0.5-1dB，M1 批次 05 实测踩坑）。"""
    import pyloudnorm as pyln
    import soundfile as sf
    y, sr = sf.read(str(path), always_2d=True)
    lufs = float(pyln.Meter(sr).integrated_loudness(y.astype("float64")))
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=300)
    peaks = re.findall(r"Peak:\s*(-?[\d.]+)\s*dB", r.stderr[-2000:])
    tp = max(float(x) for x in peaks) if peaks else 0.0
    return lufs, tp


def run_ffmpeg(src: Path, dst: Path, af: str):
    r = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(src),
         "-af", af, str(dst)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=600)
    if r.returncode != 0 or not dst.exists() or dst.stat().st_size == 0:
        raise RuntimeError(f"ffmpeg 失败: {r.stderr.strip()[-300:]}")


def loudnorm_fix(src: Path, dst: Path) -> dict:
    lufs, tp = measure(src)
    history = [{"step": "input", "lufs": round(lufs, 2), "tp": round(tp, 2)}]

    # 第 1 步：纯增益对齐响度
    gain = TARGET_LUFS - lufs
    tmp1 = dst.with_suffix(".stage1.wav")
    run_ffmpeg(src, tmp1, f"volume={gain:.2f}dB")

    # 第 2 步：真峰值超限则限幅
    lufs2, tp2 = measure(tmp1)
    history.append({"step": "gain", "lufs": round(lufs2, 2), "tp": round(tp2, 2)})
    cur = tmp1
    if tp2 > TP_CEIL_DB:
        tmp2 = dst.with_suffix(".stage2.wav")
        ceiling = 10 ** (TP_CEIL_DB / 20.0)
        run_ffmpeg(tmp1, tmp2, f"alimiter=limit={ceiling:.4f}:level=false")
        cur = tmp2

    # 第 3 步：闭环微调（限幅会轻微改变响度），直到进窗或轮数耗尽
    for _ in range(MAX_ADJUST_ROUNDS):
        lufs3, tp3 = measure(cur)
        history.append({"step": "check", "lufs": round(lufs3, 2), "tp": round(tp3, 2)})
        residual = TARGET_LUFS - lufs3
        if abs(residual) <= 0.5 and tp3 < -1.0:
            break
        nxt = dst.with_suffix(".stage3.wav")
        # 微调时给峰值留头room：不把增益加到让 tp 破 -1.5
        max_extra = TP_CEIL_DB - tp3
        adj = max(min(residual, max_extra), -24.0)
        if abs(adj) < 0.05:
            break
        run_ffmpeg(cur, nxt, f"volume={adj:.2f}dB")
        cur = nxt

    cur.replace(dst)
    for f in (tmp1, dst.with_suffix(".stage2.wav"), dst.with_suffix(".stage3.wav")):
        f.unlink(missing_ok=True)
    lufs_f, tp_f = measure(dst)
    # 自证口径（2026-08-09 后端复审 #12：原轮数耗尽也静默交付退出码 0，
    # 与 docstring"自证合格才交付"矛盾）
    in_window = abs(TARGET_LUFS - lufs_f) <= 0.5 and tp_f < -1.0
    return {"src": str(src), "dst": str(dst),
            "final": {"lufs": round(lufs_f, 2), "tp": round(tp_f, 2)},
            "in_window": in_window,
            "history": history}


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
    # 0=修完进窗；1=修完仍不进窗（数据非崩溃，调用方可按留痕继续）；2=真错误
    return 0 if info.get("in_window") else 1


if __name__ == "__main__":
    sys.exit(main())
