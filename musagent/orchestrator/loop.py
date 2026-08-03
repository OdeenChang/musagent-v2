# -*- coding: utf-8 -*-
"""
loop.py — 编排器主循环（MusAgent v2.0 · M1）

一句话 → 风格格匹配+稀疏 prompt 草拟（大脑）→ 每轮多候选生成 → 硬指标+结构指标门槛
→ 评审团初筛+copy_pct 择优 → 大脑复盘（继续/换参/回退/交付）→ ≤3 轮收敛 → loudness_fix 交付。

decision_log（JSONL）全程留痕：每轮每阶段一行，含大脑输入摘要/输出原文/
工具读数/决策。v1 的精神继承：如实记录失败。

M0 教训已编码进系统提示词：
  - 稀疏纹理标签（≤12 内容词），堆词降质
  - 有主奏乐器时：乐器约束最前 + 显式排他
  - 禁止抽象情绪长句；情绪靠织体/groove 词传达
  - 已知限制：独奏乐器+剧烈情绪格（引擎天花板，不硬碰）
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from .brain import Brain
from . import tools

MAX_ROUNDS = 3

# 结构指标门槛（calibration 见 evaluation/README.md）
GATE_COPY_PCT = 0.45       # >0.45 = 机械重复投诉区（2026-07-30 c7 校准：0.48/0.53/0.70 三人评全判机械，0.32 以下零投诉）
GATE_UNIQUE_RATIO = 0.10   # <0.1 = 机械重复投诉区

# loop 乐种豁免（2026-07-30 名作参照标定）：disco/house/techno 等 loop 乐种 copy% 无预测力——
# 六首 disco 名作 95s copy% 全部 0.47-0.70（Stayin' Alive 0.57 / Get Lucky 0.65 / I Feel Love 0.64），
# 而用户耳判 s5531 copy 0.974 仍 84 分。大脑在 draft 里声明 loop_based=true 时，
# copy%/unique 门槛降级为观察记录，不拒收。
# 2026-07-30 深夜升级为整格豁免：groove 家族三连反证——
# disco s5632 copy 1.000→87"非常好" vs s5635 0.769→75"过于重复"（反向）；
# 05_s5816 copy 0.144→90 好听；07_s5823 copy 0.925→90"很好听符合题意"；
# 唯一支持票 s5521 0.460→70"机械"。指标与听感零相关，律动电子格整格豁免 copy 系门槛。
COPY_EXEMPT_GRIDS = {"律动电子"}

# M1.5 评审团强制门槛（2026-07-30 c7 校准后启用）：
# ① 尾部死寂=全格拒收（2026-07-30 深夜 01/09/10/12 四连实证：稀疏格豁免对象是"乐句间停顿"，
#    不是"尾巴死掉"；用户定义正确尾奏=最后的音拉长渐弱，不是静默）；
# ② 中段静默缝=密集编曲格拒收；稀疏格（钢琴/氛围/国风）乐句停顿合法（v6b1 6.65s 缝用户验收过），保持观察
JURY_ENFORCE_GRIDS = {"吉他摇滚", "律动电子"}
TAIL_DEAD_SEC = 4.5  # 缝延伸到结尾 4.5s 内=尾部死寂（TAIL_EXEMPT=4s 已吞掉纯尾 4s 内的缝）
# 高频段峰值强制线（2026-07-30 国风批次校准：seg_max≥0.14 三条全被判死 0-78 分，
# 安全区≤0.031（摇滚 fuzz）/0.067（disco 合成）；0.10 取两者之间）
# 2026-07-30 名作参照翻案（限电子格）：One More Time hf_seg 0.142=传世名作——
# 0.10 线系国风原声乐器校准，对电子合成音色过严，律动电子格 hf 降级观察
JURY_HF_SEG_REJECT = 0.10
JURY_HF_OBSERVE_GRIDS = {"律动电子"}

SYSTEM_PROMPT = """你是 MusAgent 的音乐制作编排大脑。产品：一句话需求 → 95 秒原创纯音乐。

你的职责：把用户的情绪叙事需求翻译成英文生成 prompt，并根据指标读数复盘决策。

prompt 铁律（都是实测换来的，违反必翻车）：
1. 稀疏纹理标签：≤12 个内容词，织体/制作/节奏词优先，禁止长句
2. 有主奏乐器时：乐器约束放最前并显式排他（如 "solo grand piano, piano only, ..., no other instruments"）
3. 禁止抽象情绪词（intense/passionate/emotional 等模型不响应）；情绪靠织体词传达
   （如愤怒→low pounding chords, driving ostinato；慵懒→laid-back groove, mellow）
4. 不要堆词：词越多音质越糊
4b. 复杂场景做减法（2026-07-28 茶马古道实测实锤）：同时发声元素 ≤2，靠留白表现辽阔/空间；
    retry 修重复度时禁止加元素（加词越加越糊且降不了 copy%），优先减元素
4c. 国风走合奏顺势（2026-07-29 六轮实测定案）：乐器身份在 95s 内会漂移，"X only"
    独奏锁是 seed 彩票（~1/3 纯度）；笛子是模型最强民乐先验且音色可保真。
    配方用 "guzheng lead" 或 "chinese traditional instrumental" 引导配比，
    dizi/xiao 主导的结果同样可交付（用户已验收）；wooden resonance/plucked 出木质味；
    禁堆 bright crisp + high register（水晶音色+高音堆厚）；排他只许泛化词，禁点名否定
4d. 速度锁：抽象速度词（slow rubato 等）模型不吃，用 BPM 数字（如 slow 65 bpm）；
    禁配 one note at a time / long pauses（会把旋律切碎成音效拼盘）
5. 已知引擎限制：独奏乐器+剧烈情绪的表现力是天花板，遇此需求用织体化处理
   （如加垫底织体、改成律动呈现）并在 rationale 里说明

输出只许一个 JSON 对象。"""

DRAFT_SCHEMA = """{
  "grid": "五格之一：钢琴小品/律动电子/氛围/吉他摇滚/国风（或 null=自由）",
  "loop_based": "true/false：目标是 disco/house/techno 等四踩 loop 乐种时 true（copy% 门槛豁免，名作参照 0.47-0.70 全超标）；funk/rock 等不算",
  "prompt_en": "英文生成 prompt（遵守铁律）",
  "rationale": "中文，为什么这么写（≤80字）",
  "expected_risk": "中文，最可能翻车的点（≤40字）"
}"""

REVIEW_SCHEMA = """{
  "verdict": "accept | retry_prompt | retry_seed | revert_seed",
  "reason": "中文，≤80字",
  "prompt_en": "若 retry_prompt：修订后的 prompt（遵守铁律）；否则原样"
}"""

# 复盘手段选择依据（2026-08-03 决策习惯审计实证，docs/决策习惯审计-2026-08-03.md §2-§3）：
# 审计 24 次复盘：92% 选 retry_prompt，且换 prompt 治机械重复下一轮过线率仅 33%、
# 8/18 例 copy_pct 反而恶化。故给大脑显式手段纪律，而非自由心证：
REVIEW_GUIDANCE = """手段纪律（审计实证，违反史见 decision_log）：
1. 失败信号为音色类（hf_seg/水晶蛇/乐器质感糊）→ retry_seed。prompt 铁律治不了音色，只有种子彩票
2. 失败信号为机械重复类（copy_pct/unique_ratio）→ retry_prompt，且只许减元素不许加元素
3. 若上次 retry_prompt 后指标反而恶化 → revert_seed（回退到历史 copy_pct 最低的 prompt 换 seed 重抽），
   承认改词失败，不要在错误方向上继续加词
4. 配方本身没有明确被拒级缺陷、只是运气差 → retry_seed 直接再抽"""


class DecisionLog:
    """JSONL 留痕。每行一个事件，崩溃可复盘。"""

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, phase: str, **fields):
        rec = {"ts": datetime.now().isoformat(timespec="seconds"),
               "phase": phase, **fields}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _passes_gates(metrics: dict, loop_based: bool = False,
                  grid: str | None = None) -> tuple[bool, str]:
    """结构指标门槛。返回 (过?, 原因)。
    豁免两路：大脑声明 loop_based（disco/house 等）或整格豁免（律动电子格，三连反证）。"""
    if loop_based or grid in COPY_EXEMPT_GRIDS:
        return True, (f"gates ok（copy 系豁免：copy_pct={metrics['copy_pct']}、"
                      f"unique_ratio={metrics['unique_ratio']} 仅记录）")
    if metrics["copy_pct"] > GATE_COPY_PCT:
        return False, f"copy_pct={metrics['copy_pct']} > {GATE_COPY_PCT}（机械重复区）"
    if metrics["unique_ratio"] < GATE_UNIQUE_RATIO:
        return False, f"unique_ratio={metrics['unique_ratio']} < {GATE_UNIQUE_RATIO}"
    return True, "gates ok"


def evaluate_candidate(wav: str | Path, grid: str | None = None,
                       loop_based: bool = False) -> dict:
    """单候选评估（loop 与交互层共用接缝）：结构指标+评审团 → 门槛判定。
    返回 {metrics, jury, gates_ok, gates_why}。门槛口径与本文件常量一致。"""
    metrics = tools.structure_metrics(wav)
    gates_ok, gates_why = _passes_gates(metrics, loop_based=loop_based, grid=grid)
    try:
        jury = tools.ear_jury(wav)
    except Exception as e:
        jury = {"error": str(e)[:300]}
    jury_seg_hf = (jury.get("hf_energy_ratio", {}).get("seg_max") or 0.0) \
        if isinstance(jury, dict) else 0.0
    hf_enforced = jury_seg_hf > JURY_HF_SEG_REJECT and grid not in JURY_HF_OBSERVE_GRIDS
    gaps = jury.get("silence_gaps") or [] if isinstance(jury, dict) else []
    dur = (jury.get("duration_sec") or 0.0) if isinstance(jury, dict) else 0.0
    tail_dead = any(g["end_sec"] >= dur - TAIL_DEAD_SEC for g in gaps)
    mid_gap = any(g["end_sec"] < dur - TAIL_DEAD_SEC for g in gaps)
    jury_fail = isinstance(jury, dict) and (
        tail_dead
        or (grid in JURY_ENFORCE_GRIDS and mid_gap)
        or hf_enforced)
    if jury_fail:
        why = []
        if tail_dead:
            worst = max((g for g in gaps if g["end_sec"] >= dur - TAIL_DEAD_SEC),
                        key=lambda g: g["dur_sec"])
            why.append(f"尾部死寂 {worst['dur_sec']}s（全格强制）")
        if grid in JURY_ENFORCE_GRIDS and mid_gap:
            why.append("静默缝（密集格强制）")
        if hf_enforced:
            why.append(f"hf_seg={jury_seg_hf}>{JURY_HF_SEG_REJECT}（水晶蛇/炸麦强制）")
        gates_ok = False
        gates_why = "jury: " + "; ".join(why) if gates_why == "gates ok" \
            else f"{gates_why}; jury: " + "; ".join(why)
    return {"metrics": metrics, "jury": jury,
            "gates_ok": gates_ok, "gates_why": gates_why}


def _pick_best(cands: list[dict]) -> dict:
    """多候选择优（2026-08-03 拍板口径：复用 exhausted 兜底逻辑，不发明排序器）：
    评审团初筛（gates_ok）幸存者优先，其中取 copy_pct 最低；全灭则全体中取最低。
    copy_pct 最低=exhausted 兜底同款判据，评审团永不作终审（ADR-0004）——它只是门，不是裁判。"""
    survivors = [c for c in cands if c["gates_ok"]]
    pool = survivors if survivors else cands
    return min(pool, key=lambda c: c["metrics"]["copy_pct"])


def run(need: str, outdir: str | Path, seed: int = 4201,
        brain: Brain | None = None, candidates: int = 2) -> dict:
    """编排主循环。

    need: 用户一句话（中文情绪叙事）
    candidates: 每轮生成候选数（2026-08-03 起默认 2：17s/首成本下择优近乎免费，
        v1 M1-mini 已实证选优 +10pp；择优逻辑见 _pick_best，复用兜底判据）
    返回最终 manifest dict；同时写 decision_log.jsonl + final_manifest.json。
    """
    outdir = Path(outdir).resolve()  # 引擎子进程 cwd=vendor/DiffRhythm，相对路径会被它解析偏（2026-08-03 冒烟实证）
    outdir.mkdir(parents=True, exist_ok=True)
    log = DecisionLog(outdir / "decision_log.jsonl")
    brain = brain or Brain()

    log.emit("intake", need=need, seed=seed, candidates=candidates)
    draft = brain.think_json(
        SYSTEM_PROMPT,
        f"用户需求：{need}\n\n按此 schema 输出：\n{DRAFT_SCHEMA}")
    log.emit("draft", **draft)

    prompt = draft["prompt_en"]
    attempts = []      # 每轮当选代表（择优胜出者）
    all_cands = []     # 全部候选（exhausted 兜底池）
    final = None

    for round_no in range(1, MAX_ROUNDS + 1):
        t0 = time.time()
        cands = []
        for ci in range(candidates):
            cand_seed = seed + (round_no - 1) * candidates + ci
            gen_dir = outdir / f"round{round_no}" / f"cand{ci+1}"
            try:
                gen = tools.generate(prompt=prompt, seed=cand_seed, outdir=gen_dir)
            except Exception as e:
                log.emit("generate_error", round=round_no, candidate=ci + 1,
                         error=str(e)[:500])
                raise
            wav = gen["audio_path"]
            ev = evaluate_candidate(wav, grid=draft.get("grid"),
                                    loop_based=bool(draft.get("loop_based")))
            c = {"round": round_no, "candidate": ci + 1, "prompt": prompt,
                 "seed": cand_seed, "wav": wav, "metrics": ev["metrics"],
                 "jury": ev["jury"], "gates_ok": ev["gates_ok"],
                 "gates_why": ev["gates_why"], "gen_seconds": gen["gen_seconds"]}
            cands.append(c)
            all_cands.append(c)
            log.emit("candidate", **{k: v for k, v in c.items() if k != "wav"},
                     wav=wav)

        best = _pick_best(cands)
        metrics, jury = best["metrics"], best["jury"]
        gates_ok, gates_why = best["gates_ok"], best["gates_why"]
        log.emit("round", round=round_no, picked=best["candidate"],
                 n_candidates=len(cands), prompt=prompt, seed=best["seed"],
                 metrics=metrics, jury=jury,
                 gates_ok=gates_ok, gates_why=gates_why,
                 wall_sec=round(time.time() - t0, 1))
        attempts.append(best)

        if gates_ok:
            final = best
            log.emit("accept", round=round_no, candidate=best["candidate"],
                     reason=f"gates ok（{len(cands)} 候选择优）")
            break

        # 门槛不过：大脑复盘决策（手段纪律见 REVIEW_GUIDANCE，审计实证版）
        review = brain.think_json(
            SYSTEM_PROMPT,
            "用户需求：" + need + "\n\n"
            "本轮生成未过结构指标门槛：\n"
            f"- prompt: {prompt}\n- seed: {best['seed']}\n"
            f"- 指标: {json.dumps(metrics, ensure_ascii=False)}\n"
            f"- 门槛原因: {gates_why}\n"
            f"- 历史尝试: {json.dumps([{'prompt': a['prompt'], 'seed': a['seed'], 'metrics': a['metrics']} for a in attempts], ensure_ascii=False)}\n\n"
            f"{REVIEW_GUIDANCE}\n\n"
            "决策：换 prompt 修订（retry_prompt）/ 只换 seed 再抽（retry_seed）/ "
            "回退到历史最优配方换 seed（revert_seed）？"
            f"按此 schema 输出：\n{REVIEW_SCHEMA}")
        log.emit("review", round=round_no, **review)
        if review["verdict"] == "accept":
            final = best
            break
        if review["verdict"] == "retry_prompt":
            prompt = review["prompt_en"]
        elif review["verdict"] == "revert_seed":
            champion = min(attempts, key=lambda a: a["metrics"]["copy_pct"])
            log.emit("revert", round=round_no,
                     note=f"回退到 round{champion['round']} 配方（copy_pct 最低）",
                     reverted_prompt=champion["prompt"])
            prompt = champion["prompt"]
        # retry_seed：prompt 不变，下轮换 seed
    else:
        # 轮数耗尽：如实记录，取指标最好的候选交付（失败也要留证据链）
        final = min(all_cands, key=lambda a: a["metrics"]["copy_pct"])
        log.emit("exhausted", note=f"{MAX_ROUNDS} 轮未过门槛，取 copy_pct 最低候选交付",
                 chosen_round=final["round"], chosen_candidate=final["candidate"])

    # 交付：响度归一 + 硬指标终检
    fixed = outdir / "final.wav"
    tools.loudness_fix(final["wav"], fixed)
    probe = tools.audio_probe(fixed)
    log.emit("deliver", final_wav=str(fixed), probe=probe,
             chosen_round=final["round"])

    manifest = {
        "need": need, "grid": draft.get("grid"),
        "final_wav": str(fixed), "chosen_round": final["round"],
        "attempts": attempts, "probe": probe,
        "decision_log": str(log.path),
    }
    (outdir / "final_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="MusAgent 编排器主循环")
    ap.add_argument("need", help="一句话需求（中文）")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--seed", type=int, default=4201)
    ap.add_argument("--candidates", type=int, default=2,
                    help="每轮生成候选数（默认 2，择优进人评）")
    args = ap.parse_args()
    m = run(args.need, args.outdir, args.seed, candidates=args.candidates)
    print(json.dumps({"final_wav": m["final_wav"],
                      "chosen_round": m["chosen_round"],
                      "probe": m["probe"]}, ensure_ascii=False, indent=2))
