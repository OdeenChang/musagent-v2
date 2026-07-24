# -*- coding: utf-8 -*-
"""
run_fulltrack.py — 整曲拼接管线（style-prompt 技能 → 120-240s 整曲）

MusicGen 单次上限约 30s（见 references/generator_api.md）。本脚本按 brief.structure
把目标时长分配到各结构段，逐段独立 seed 生成，等功率交叉淡化拼接为整曲，
最后 loudnorm 归一化 + audio_probe 复检，产出可供 track-qa 的整曲候选。

用法：
  python run_fulltrack.py style_prompt.json --brief brief.json \
      --outdir outputs/<brief_id> [--target-sec 180] [--crossfade-ms 2000] [--trim-silence]
  python run_fulltrack.py style_prompt.json --brief brief.json --plan-only   # 只打印段计划
  python run_fulltrack.py style_prompt.json --brief brief.json --melody-chain \
      [--chain-context-sec 8] [--model facebook/musicgen-melody]             # 旋律接力模式（T6）
  python run_fulltrack.py style_prompt.json --brief brief.json \
      --restitch-from outputs/<brief_id> --outdir <新目录> [--trim-silence]  # 免生成重拼（无 torch 依赖）

静默裁剪（--trim-silence，2026-07-23 新增，针对 R2 人评"还是衔接不上"+94.8s 段首静默缺口）：
- 拼接前对每段做段首/段尾静默裁剪：10ms 窗 RMS < --trim-threshold-db（默认 -50 dBFS）
  判静默，裁剪后保留 --trim-pad-ms（默认 80ms）呼吸边，切点加 20ms 余弦淡入/淡出防爆音；
- 默认关闭（单变量实验纪律：R 轮对照不受影响），V2 全量建议开启；
- 每段裁剪量记 stitch_report.segments[].trim_lead_sec / trim_trail_sec，全程留痕；
- --restitch-from 从既有 seg_*.wav 目录取分段免生成重拼（无 torch，A 机可离线验证；
  B 机也可复用已生成音频调参重拼，省算力），stdlib wave 读写 PCM16。

旋律接力模式（--melody-chain，2026-07-22 T6 新增，针对 T5 R1 人评"断点割裂"）：
- 模型换 facebook/musicgen-melody（transformers 版 MusicgenMelodyForConditionalGeneration）；
- 段 0 纯文本生成（官方支持 text-only）；段 i≥1 以前一段末尾 --chain-context-sec 秒
  原始音频做 chromagram 旋律条件生成，和声/旋律轮廓跨段延续；
- 官方提示：条件音频含鼓/贝斯低频会略降质量（Demucs 分离暂不引入，记为后续杠杆）；
- 与独立模式共用段计划、seed 链与拼接逻辑，stitch_report 记 mode 字段便于对照。

设计约定（诚实记录）：
- 独立模式各段独立生成，段间和声/调性不保证连续（transformers 版 MusicGen 无音频条件续写）；
  交叉淡化 + 统一 loudnorm 是当前的连贯性对策，听感断点记入 stitch_report；
- 每段 seed = params.seed 或 时间基 + 段序号，全部落 stitch_report.json 可复现；
- 时长分配：verse/chorus/hook/drop/instrumental 权重 1.0，bridge 0.75，
  intro/outro/buildup/breakdown/pre-chorus 0.5；单段钳制 [8, 32]s。
"""
import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

TRACK_QA = Path(__file__).resolve().parents[2] / "track-qa" / "scripts"
TOKENS_PER_SEC = 51.2  # MusicGen 32kHz 经验值
MIN_SEC, MAX_SEC = 8.0, 32.0

SECTION_WEIGHT = {
    "intro": 0.5, "outro": 0.5, "buildup": 0.5, "breakdown": 0.5, "pre-chorus": 0.5,
    "verse1": 1.0, "verse2": 1.0, "chorus1": 1.0, "chorus2": 1.0, "chorus3": 1.0,
    "hook": 1.0, "hook1": 1.0, "hook2": 1.0, "hook3": 1.0,
    "drop": 1.0, "instrumental": 1.0, "bridge": 0.75,
}
SECTION_PROMPT_SUFFIX = {
    "intro": "soft intro, building atmosphere",
    "verse": "verse section, steady groove",
    "chorus": "chorus climax, full energy",
    "hook": "hook section, catchy climax",
    "bridge": "bridge, stripped down, emotional shift",
    "buildup": "buildup, rising tension",
    "drop": "drop, peak energy",
    "breakdown": "breakdown, minimal texture",
    "instrumental": "instrumental solo section",
    "outro": "outro, gentle fading ending",
    "pre-chorus": "pre-chorus, rising anticipation",
}

# --groove-lock 织体锚定语（2026-07-23 R3 新增，针对第三轮人评"段落风格不一样、接缝可辨"）：
# 段后缀保留能量弧线词（intro soft / chorus full energy 等不变），追加全段一致的织体锚，
# 引导鼓组与 bass 走向跨段连续。生成侧单变量杠杆：R3 与 R2 仅后缀差异，seed 链不动。
GROOVE_LOCK_ANCHOR = "same drum groove and bass line, consistent instrumentation throughout"

# 2026-07-24 R4 新增分级模式（--groove-lock arc，针对第四轮人评"很流畅，但无法做到循序渐进"）：
# R3 统一锚"consistent instrumentation"压平了能量弧线——全段同密度，verse/chorus 无层次。
# 分级锚保留同一律动核心（鼓组/bass 跨段连续），但把"配器一致"换成按段落分级的编曲密度词，
# 恢复 intro→verse→chorus→bridge→outro 的渐进弧线。单变量：与 R3 仅锚文案差异，seed 链不动。
GROOVE_LOCK_CORE = "same drum groove and bass line throughout"
GROOVE_LOCK_ARC = {
    "intro": "minimal arrangement, sparse texture",
    "verse": "steady arrangement, moderate layers",
    "chorus": "full arrangement, added layers, lifted energy",
    "hook": "full arrangement, added layers, lifted energy",
    "bridge": "stripped back arrangement, fewer layers",
    "buildup": "rising arrangement, layers accumulating",
    "drop": "peak arrangement, maximum layers",
    "breakdown": "minimal arrangement, sparse texture",
    "instrumental": "full arrangement, lead focus",
    "outro": "thinning arrangement, elements fading",
    "pre-chorus": "rising arrangement, layers accumulating",
}


def section_kind(name: str) -> str:
    for k in ("verse", "chorus", "hook", "bridge", "buildup", "drop",
              "breakdown", "instrumental", "outro", "intro", "pre-chorus"):
        if name.startswith(k):
            return k
    return "verse"


def build_plan(style: dict, brief: dict, target_sec: float, xfade_ms: int,
               groove_lock: str | None = None) -> list:
    structure = brief.get("structure") or ["intro", "verse1", "chorus1", "verse2",
                                           "chorus2", "bridge", "chorus3", "outro"]
    n = len(structure)
    xfade = xfade_ms / 1000.0
    weights = [SECTION_WEIGHT.get(s, 1.0) for s in structure]
    unit = (target_sec + (n - 1) * xfade) / sum(weights)
    plan = []
    for i, sec in enumerate(structure):
        dur = min(max(unit * weights[i], MIN_SEC), MAX_SEC)
        kind = section_kind(sec)
        suffix = SECTION_PROMPT_SUFFIX[kind]
        if groove_lock == "arc":
            suffix = f"{suffix}, {GROOVE_LOCK_CORE}, {GROOVE_LOCK_ARC[kind]}"
        elif groove_lock:
            suffix = f"{suffix}, {GROOVE_LOCK_ANCHOR}"
        plan.append({
            "index": i, "section": sec, "kind": kind,
            "duration_sec": round(dur, 1),
            "max_new_tokens": int(dur * TOKENS_PER_SEC),
            "prompt": f"{style['style_prompt']}, {suffix}",
        })
    return plan


def crossfade_concat(segments, sr: int, xfade_ms: int):
    """等功率交叉淡化拼接（sin/cos 曲线）。"""
    import numpy as np
    xf = int(sr * xfade_ms / 1000)
    out = segments[0]
    for seg in segments[1:]:
        k = min(xf, len(out), len(seg))
        if k <= 0:
            out = np.concatenate([out, seg])
            continue
        t = np.linspace(0, math.pi / 2, k)
        fade_out, fade_in = np.cos(t) ** 2, np.sin(t) ** 2
        mixed = out[-k:] * fade_out + seg[:k] * fade_in
        out = np.concatenate([out[:-k], mixed, seg[k:]])
    return out


def crossfade_concat_beat_aligned(segments, sr: int, xfade_ms: int):
    """节拍相位对齐的交叉淡化拼接（--beat-align，2026-07-23 针对人评"断点过度不自然"）。

    原理：独立生成各段 BPM 一致（实测 8 段均 104.2，σ0），但段首节拍相位任意——
    接缝处鼓点网格跳变是"切歌感"主因。本函数对每个接缝：估出 A 尾/B 头的节拍时间与
    周期，把该接缝的重叠长度在 ±0.5 拍内微调 δ，使 B 的首拍落在 A 节拍网格的下一拍上。
    诚实边界：beat_track 对生成音频是估计值；节拍检出不足时该接缝回退 δ=0 并留痕。
    返回 (拼接结果, joints_log)。"""
    import numpy as np
    import librosa

    def beat_info(y):
        """(period_sec, [beat_times_sec])；检出失败返回 (None, [])。"""
        if len(y) < sr * 4:
            return None, []
        try:
            tempo, frames = librosa.beat.beat_track(y=y, sr=sr, units="time")
            times = [float(t) for t in np.atleast_1d(frames)]
            period = 60.0 / float(np.atleast_1d(tempo)[0])
            return period, times
        except Exception:  # noqa: BLE001
            return None, []

    xf = int(sr * xfade_ms / 1000)
    out = segments[0]
    joints = []
    for idx, seg in enumerate(segments[1:], 1):
        period, times_a = beat_info(out[-min(len(out), int(8 * sr)):])
        _, times_b = beat_info(seg[: min(len(seg), int(8 * sr))])
        log = {"joint_index": idx, "shift_sec": 0.0, "period_sec": round(period, 3) if period else None}
        k = min(xf, len(out), len(seg))
        if period and times_a and times_b and k > 0:
            tail_off = len(out) - min(len(out), int(8 * sr))
            t_a = tail_off / sr + times_a[-1]      # A 最后一拍（绝对秒）
            t_b = times_b[0]                        # B 第一拍（相对 B 头秒）
            base = len(out) / sr + t_b - t_a        # δ=0 时 B 首拍距 A 末拍
            m = round((base - xfade_ms / 1000) / period)
            max_shift = min(0.5 * period, 0.4 * k / sr)
            shift = max(-max_shift, min(max_shift, base - m * period - xfade_ms / 1000))
            k = max(1, min(int(xf + shift * sr), len(out), len(seg)))
            log["shift_sec"] = round(shift, 3)
        else:
            log["fallback"] = "节拍检出不足，δ=0"
        if k <= 0:
            out = np.concatenate([out, seg])
        else:
            t = np.linspace(0, math.pi / 2, k)
            fade_out, fade_in = np.cos(t) ** 2, np.sin(t) ** 2
            mixed = out[-k:] * fade_out + seg[:k] * fade_in
            out = np.concatenate([out[:-k], mixed, seg[k:]])
        log["overlap_sec"] = round(k / sr, 2)
        joints.append(log)
    return out, joints


def trim_silence_edges(seg, sr: int, thresh_db: float, pad_ms: int, fade_ms: int = 20):
    """段首/段尾静默裁剪：10ms 窗 RMS < thresh_db 判静默；保留 pad_ms 呼吸边；
    切点加 fade_ms 余弦淡入/淡出防爆音。返回 (裁剪后数组, lead_sec, trail_sec)。
    全段静默（异常）时保守不裁。"""
    import numpy as np
    win = max(int(sr * 0.010), 1)
    n_win = len(seg) // win
    if n_win < 3:
        return seg, 0.0, 0.0
    rms = np.sqrt(np.mean(seg[: n_win * win].reshape(n_win, win) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    above = np.nonzero(db >= thresh_db)[0]
    if len(above) == 0:
        return seg, 0.0, 0.0
    first, last = above[0] * win, (above[-1] + 1) * win
    pad = int(sr * pad_ms / 1000)
    lo, hi = max(first - pad, 0), min(last + pad, len(seg))
    if lo == 0 and hi == len(seg):
        return seg, 0.0, 0.0
    out = seg[lo:hi].copy()
    f = min(int(sr * fade_ms / 1000), len(out) // 2)
    if f > 0:
        t = np.linspace(0, math.pi / 2, f)
        out[:f] *= np.sin(t) ** 2
        out[-f:] *= np.cos(t) ** 2
    return out, lo / sr, (len(seg) - hi) / sr


def read_wav_pcm16(path: Path):
    """stdlib wave 读 PCM16 单声道 → (float64 数组 [-1,1], sr)。免 soundfile/torch。"""
    import wave
    import numpy as np
    with wave.open(str(path), "rb") as w:
        sr, n = w.getframerate(), w.getnframes()
        pcm = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64) / 32768.0
    return pcm, sr


def write_wav_pcm16(path: Path, data, sr: int):
    """float64 [-1,1] → PCM16 wav（钳制 ±0.999 防爆幅）。"""
    import wave
    import numpy as np
    pcm = (np.clip(data, -0.999, 0.999) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def load_segments_from_dir(src: Path):
    """--restitch-from：从目录取 seg_*.wav（文件名序即段序）→ (分段列表, sr, 文件名列表)。"""
    files = sorted(src.glob("seg_*.wav"))
    if not files:
        raise FileNotFoundError(f"{src} 下无 seg_*.wav")
    segs, srs = [], []
    for f in files:
        pcm, sr = read_wav_pcm16(f)
        segs.append(pcm)
        srs.append(sr)
    if len(set(srs)) != 1:
        raise ValueError(f"分段采样率不一致: {srs}")
    return segs, srs[0], [f.name for f in files]


def cmd_plan_only(style: dict, brief: dict, target: float, xfade_ms: int,
                  groove_lock: bool = False) -> int:
    plan = build_plan(style, brief, target, xfade_ms, groove_lock)
    total = sum(p["duration_sec"] for p in plan) - (len(plan) - 1) * xfade_ms / 1000
    print(json.dumps({"target_sec": target, "est_total_sec": round(total, 1),
                      "segments": plan}, ensure_ascii=False, indent=2), flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="整曲拼接管线")
    ap.add_argument("style", type=Path, help="style_prompt.json")
    ap.add_argument("--brief", type=Path, required=True)
    ap.add_argument("--outdir", type=Path)
    ap.add_argument("--target-sec", type=float, default=180.0)
    ap.add_argument("--crossfade-ms", type=int, default=2000)
    ap.add_argument("--model", default=None,
                    help="默认独立模式 facebook/musicgen-medium；--melody-chain 时默认 facebook/musicgen-melody")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--no-post", action="store_true", help="跳过 loudnorm/probe 后处理")
    ap.add_argument("--melody-chain", action="store_true",
                    help="旋律接力模式：段 i≥1 以前段末尾音频做旋律条件（T6）")
    ap.add_argument("--chain-context-sec", type=float, default=8.0,
                    help="接力条件取前段末尾秒数，默认 8")
    ap.add_argument("--trim-silence", action="store_true",
                    help="拼接前段首/段尾静默裁剪（默认关闭，V2 建议开启）")
    ap.add_argument("--trim-threshold-db", type=float, default=-50.0,
                    help="静默判定阈值 dBFS，默认 -50")
    ap.add_argument("--trim-pad-ms", type=int, default=80,
                    help="裁剪后保留呼吸边毫秒数，默认 80")
    ap.add_argument("--restitch-from", type=Path,
                    help="免生成重拼：从既有 seg_*.wav 目录取分段（无 torch 依赖）")
    ap.add_argument("--beat-align", action="store_true",
                    help="接缝节拍相位对齐（±0.5 拍内微调重叠），针对断点过度不自然")
    ap.add_argument("--groove-lock", nargs="?", const="uniform", default=None,
                    choices=["uniform", "arc"],
                    help="段后缀织体锚：不带值=uniform（全段一致锚，R3）；arc=分级编曲密度锚"
                         "（同律动核心+段落渐进配器，R4 针对『无法循序渐进』）")
    args = ap.parse_args()

    model_name = args.model or ("facebook/musicgen-melody" if args.melody_chain
                                else "facebook/musicgen-medium")
    style = json.loads(args.style.read_text(encoding="utf-8"))
    brief = json.loads(args.brief.read_text(encoding="utf-8"))
    if args.plan_only:
        return cmd_plan_only(style, brief, args.target_sec, args.crossfade_ms, args.groove_lock)
    if not args.outdir:
        print("ERROR: 非 --plan-only 模式必须给 --outdir", file=sys.stderr)
        return 2
    args.outdir.mkdir(parents=True, exist_ok=True)

    plan = build_plan(style, brief, args.target_sec, args.crossfade_ms, args.groove_lock)
    print(f"[fulltrack] {len(plan)} 段，目标 {args.target_sec}s，交叉淡化 {args.crossfade_ms}ms"
          f"{'，旋律接力 ctx=' + str(args.chain_context_sec) + 's' if args.melody_chain else ''}",
          flush=True)

    if args.restitch_from:
        # 免生成重拼：免 torch，从既有 seg_*.wav 目录取分段（离线验证 / 调参重拼省算力）
        segments, sr, src_names = load_segments_from_dir(args.restitch_from)
        model_name = f"restitch({args.restitch_from})"
        seg_records = []
        for i, name in enumerate(src_names):
            sec = name[:-4].split("_", 2)[-1] if name.count("_") >= 2 else name[:-4]
            rec = {"index": i, "section": sec, "seed": None, "gen_seconds": None,
                   "conditioned": False, "seg_path": str(args.restitch_from / name)}
            if args.trim_silence:
                segments[i], lead, trail = trim_silence_edges(
                    segments[i], sr, args.trim_threshold_db, args.trim_pad_ms)
                rec["trim_lead_sec"], rec["trim_trail_sec"] = round(lead, 2), round(trail, 2)
            rec["actual_sec"] = round(len(segments[i]) / sr, 1)
            seg_records.append(rec)
            print(f"[restitch] 段 {i + 1}/{len(segments)} {sec} {rec['actual_sec']}s"
                  + (f"（裁首 {rec.get('trim_lead_sec', 0)}s 尾 {rec.get('trim_trail_sec', 0)}s）"
                     if args.trim_silence else ""), flush=True)
    else:
        import torch
        import soundfile as sf
        from transformers import AutoProcessor, MusicgenForConditionalGeneration, set_seed
        if args.melody_chain:
            from transformers import MusicgenMelodyForConditionalGeneration
            model_cls = MusicgenMelodyForConditionalGeneration
        else:
            model_cls = MusicgenForConditionalGeneration

        print(f"[fulltrack] 加载 {model_name} ...", flush=True)
        t0 = time.time()
        processor = AutoProcessor.from_pretrained(model_name)
        model = model_cls.from_pretrained(model_name)
        model.eval()
        sr = model.config.audio_encoder.sampling_rate
        print(f"[fulltrack] 就绪（{time.time() - t0:.0f}s, sr={sr}）", flush=True)

        base_seed = style["params"].get("seed") or int(time.time()) % 100000
        segments, seg_records = [], []
        for p in plan:
            seed = base_seed + p["index"]
            set_seed(seed)
            if args.melody_chain and segments:
                k = min(int(sr * args.chain_context_sec), len(segments[-1]))
                tail = segments[-1][-k:]
                inputs = processor(text=[p["prompt"]], audio=[tail], sampling_rate=sr,
                                   padding=True, return_tensors="pt")
            else:
                inputs = processor(text=[p["prompt"]], padding=True, return_tensors="pt")
            t1 = time.time()
            with torch.no_grad():
                audio = model.generate(**inputs, do_sample=True, guidance_scale=3.0,
                                       max_new_tokens=p["max_new_tokens"])
            seg = audio[0, 0].cpu().numpy()
            trim_lead = trim_trail = 0.0
            if args.trim_silence:
                # 拼接前裁掉段首/段尾静默（R2 人评定位：段首静默被淡化区暴露成缺口）
                seg, trim_lead, trim_trail = trim_silence_edges(
                    seg, sr, args.trim_threshold_db, args.trim_pad_ms)
            segments.append(seg)
            seg_path = args.outdir / f"seg_{p['index']:02d}_{p['section']}.wav"
            sf.write(seg_path, seg, sr)
            seg_records.append({**p, "seed": seed, "actual_sec": round(len(seg) / sr, 1),
                                "gen_seconds": round(time.time() - t1, 1),
                                "conditioned": bool(args.melody_chain and p["index"] > 0),
                                "trim_lead_sec": round(trim_lead, 2),
                                "trim_trail_sec": round(trim_trail, 2),
                                "seg_path": str(seg_path)})
            print(f"[fulltrack] 段 {p['index'] + 1}/{len(plan)} {p['section']} "
                  f"{seg_records[-1]['actual_sec']}s，{seg_records[-1]['gen_seconds']}s"
                  f"{'（接力条件）' if seg_records[-1]['conditioned'] else ''}"
                  + (f"（裁首 {trim_lead:.2f}s 尾 {trim_trail:.2f}s）" if args.trim_silence else ""),
                  flush=True)

    align_log = None
    if args.beat_align:
        full, align_log = crossfade_concat_beat_aligned(segments, sr, args.crossfade_ms)
        shifts = [j["shift_sec"] for j in align_log]
        print(f"[fulltrack] 节拍对齐接缝微调：{shifts}（秒，±0.5 拍内）", flush=True)
    else:
        full = crossfade_concat(segments, sr, args.crossfade_ms)
    raw_path = args.outdir / "full_track_raw.wav"
    if args.restitch_from:
        write_wav_pcm16(raw_path, full, sr)
    else:
        sf.write(raw_path, full, sr)
    total_sec = len(full) / sr
    print(f"[fulltrack] 拼接完成 {raw_path.name}：{total_sec:.1f}s", flush=True)

    final_path = raw_path
    probe = None
    if not args.no_post:
        fixed = args.outdir / "full_track.wav"
        r = subprocess.run([sys.executable, str(TRACK_QA / "loudness_fix.py"),
                            str(raw_path), str(fixed)], capture_output=True, text=True)
        if r.returncode == 0:
            final_path = fixed
            print(f"[fulltrack] loudnorm → {fixed.name}", flush=True)
        else:
            print(f"[fulltrack] loudnorm 失败，保留裸拼版: {r.stderr[-200:]}", flush=True)
        r = subprocess.run([sys.executable, str(TRACK_QA / "audio_probe.py"),
                            str(final_path)], capture_output=True, text=True)
        idx = r.stdout.find("{")
        probe = json.JSONDecoder().raw_decode(r.stdout[idx:])[0] if idx >= 0 else None
        if probe:
            print(f"[fulltrack] 复检：dur={probe['duration_sec']}s({probe['duration_pass']}) "
                  f"peak={probe['true_peak_dbtp']}({probe['peak_pass']}) "
                  f"lufs={probe['loudness_lufs']}({probe['loudness_pass']})", flush=True)

    mode = ("restitch" if args.restitch_from
            else ("melody_chain" if args.melody_chain else "independent"))
    note = (f"免生成重拼：分段来自 {args.restitch_from}，用于离线验证/调参重拼"
            if args.restitch_from else
            "旋律接力模式：段 i≥1 以前段末尾 "
            f"{args.chain_context_sec}s 音频做旋律条件；条件含鼓/贝斯低频可能略降质量"
            "（官方提示，Demucs 分离为后续杠杆）；和声连续性仍需人评对照独立模式"
            if args.melody_chain else
            "各段独立生成，段间和声连续性不保证；听感断点需人评记录")
    report = {"brief_id": style.get("brief_id"), "target_sec": args.target_sec,
              "actual_sec": round(total_sec, 1), "crossfade_ms": args.crossfade_ms,
              "mode": mode, "chain_context_sec": args.chain_context_sec if args.melody_chain else None,
              "model": model_name, "segments": seg_records,
              "trim_silence": {"enabled": args.trim_silence,
                               "threshold_db": args.trim_threshold_db,
                               "pad_ms": args.trim_pad_ms},
              "beat_align": {"enabled": args.beat_align, "joints": align_log},
              "groove_lock": {"enabled": args.groove_lock is not None,
                              "mode": args.groove_lock,
                              "anchor": (GROOVE_LOCK_ANCHOR if args.groove_lock == "uniform"
                                         else (f"{GROOVE_LOCK_CORE} + 分级密度词表"
                                               if args.groove_lock == "arc" else None))},
              "raw_path": str(raw_path), "final_path": str(final_path),
              "post_probe": probe,
              "note": note}
    rep_path = args.outdir / "stitch_report.json"
    rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[fulltrack] 报告 → {rep_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
