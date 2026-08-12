# -*- coding: utf-8 -*-
"""
app.py — MusAgent 交互层（Wave 3 · FR7 对话式 Agent 界面）

Gradio 本地网页：一句话 → 大脑草稿 → 【决策点1 简报确认】→ N 抽生成
→ 评审团/结构指标初筛 → 【决策点2 候选拍板】→ loudness_fix
→ 【决策点3 交付确认】。每个会话落 outputs/sessions/<ts>/，
decision_log.jsonl 逐步留痕（留痕纪律：过程即可视化资产）。

启动：.venv/bin/python -m musagent.ui.app（浏览器自动打开 localhost:7860）
"""
from __future__ import annotations

import os
# socks:// scheme 会让 gradio/httpx 在 import 期就崩（httpx 只认 socks5://），先剥离
for _k in ("ALL_PROXY", "all_proxy", "FTP_PROXY", "ftp_proxy"):
    os.environ.pop(_k, None)

import json
import threading
import time
from datetime import datetime
from pathlib import Path

import gradio as gr

from ..orchestrator.brain import Brain, BrainError, _load_credentials
from ..orchestrator import tools
from ..orchestrator.loop import (
    DecisionLog, DRAFT_SCHEMA, REVIEW_SCHEMA, SYSTEM_PROMPT,
    TRIM_BUFFER_SEC, TRIM_MIN_SEC,
    as_bool, evaluate_candidate,
)
from ..tools import release_pack
from ..db import DB

ROOT = Path(__file__).resolve().parent.parent.parent
SESSIONS = ROOT / "outputs" / "sessions"


# ---- SQLite 接线（2026-08-09 审查 P0 修复：此前 UI 从不写库，管理台是空壳）----
_db = None


def _get_db():
    """懒加载 SQLite。任何故障都不许阻断生成主流程——降级为仅文件留痕。"""
    global _db
    if _db is None:
        try:
            _db = DB()
        except Exception:
            _db = False  # 标记不可用，不再重试
    return _db or None


def _db_call(sess: dict, fn, *args, **kwargs):
    """DB 写操作安全壳：失败留 db_error 事件后继续（双轨制里文件轨是主）。"""
    d = _get_db()
    if not d:
        return None
    try:
        return fn(d, *args, **kwargs)
    except Exception as e:  # noqa: BLE001
        try:
            sess["log"].emit("db_error", error=str(e)[:200])
        except Exception:
            pass
        return None

# 大脑 API 自定义配置：存 ~/.config/musagent/（仓库外——不进网盘备份、不进提交包）
BRAIN_CFG_FILE = Path.home() / ".config" / "musagent" / "brain.json"

BRAIN_PRESETS = {
    "Kimi（月之暗面）": ("https://api.moonshot.cn/anthropic", "k3"),
    "DeepSeek": ("https://api.deepseek.com/anthropic", "deepseek-chat"),
    "智谱 GLM": ("https://open.bigmodel.cn/api/anthropic", "glm-4.6"),
    "自定义": ("", ""),
}


def load_brain_cfg() -> dict | None:
    """读自定义大脑配置（无文件=用环境变量默认）。"""
    if BRAIN_CFG_FILE.exists():
        try:
            cfg = json.loads(BRAIN_CFG_FILE.read_text(encoding="utf-8"))
            if cfg.get("base_url") and cfg.get("token"):
                return cfg
        except Exception:
            pass
    return None


def get_brain(sess: dict) -> Brain:
    """大脑工厂：会话覆盖 > 自定义配置文件 > 环境变量。"""
    cfg = sess.get("brain_cfg") or load_brain_cfg()
    if cfg:
        return Brain(base_url=cfg["base_url"], token=cfg["token"],
                     model=cfg.get("model"))
    return Brain()


def _env_brain_cfg() -> dict | None:
    """环境变量里的现行大脑配置（用于面板预填与测试兜底；不含 token 时返回 None）。"""
    try:
        base, token, model = _load_credentials()
        return {"base_url": base, "token": token, "model": model}
    except BrainError:
        return None


def brain_status_text(cfg: dict | None) -> str:
    if cfg:
        return (f"🧠 当前大脑：**自定义配置** `{cfg['base_url']}` · 模型 `{cfg.get('model') or '默认'}`"
                f"（存于 {BRAIN_CFG_FILE}）")
    env = _env_brain_cfg()
    if env:
        return f"🧠 当前大脑：**环境变量** `{env['base_url']}` · 模型 `{env['model']}`"
    return "🧠 当前大脑：**未配置**——请在下方填写并保存"

CSS = """
.cand-ok {border: 2px solid #4caf50; border-radius: 10px; padding: 8px;}
.cand-bad {border: 2px solid #b0b0b0; border-radius: 10px; padding: 8px; opacity: 0.75;}
"""


GRID_CHOICES = ["钢琴小品", "律动电子", "氛围", "吉他摇滚", "国风", "自由"]


def new_session(need: str) -> dict:
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    d = SESSIONS / f"{ts}"
    n = 1
    while d.exists():  # 秒级连点撞目录（2026-08-09 前端复审）：追加序号防留痕交错
        n += 1
        d = SESSIONS / f"{ts}-{n}"
    d.mkdir(parents=True, exist_ok=True)
    return {"id": d.name, "dir": str(d), "need": need,
            "log": DecisionLog(d / "decision_log.jsonl")}


def do_draft(need: str, sess: dict):
    """决策点1 前置：大脑草拟简报。"""
    need = (need or "").strip()
    if not need:
        raise gr.Error("先输入一句话需求")
    sess = new_session(need)
    sess["log"].emit("intake", need=need)
    brain = get_brain(sess)
    draft = brain.think_json(
        SYSTEM_PROMPT,
        f"用户需求：{need}\n\n按此 schema 输出：\n{DRAFT_SCHEMA}")
    sess["draft"] = draft
    _draft_rec = sess["log"].emit("draft", **draft)
    _db_call(sess, DB.upsert_session, sess["id"], need,
             grid=draft.get("grid"), loop_based=draft.get("loop_based"),
             status="drafted", dir=sess["dir"])
    _db_call(sess, DB.add_draft, sess["id"], draft.get("prompt_en", ""),
             rationale=draft.get("rationale", ""),
             expected_risk=draft.get("expected_risk", ""))
    _db_call(sess, DB.add_event, sess["id"], "draft", _draft_rec)
    # 大脑给的格不在 choices 内一律归"自由"（2026-08-09 前端复审：原样回填会让
    # 豁免/强制口径随 UI 静默分叉）；在状态行如实告知
    raw_grid = draft.get("grid")
    grid_val = raw_grid if raw_grid in GRID_CHOICES[:-1] else "自由"
    grid_note = "" if grid_val == raw_grid or not raw_grid else \
        f"（大脑给了未知格「{raw_grid}」，已按自由处理）"
    return (sess, grid_val,
            draft.get("prompt_en", ""), draft.get("rationale", ""),
            draft.get("expected_risk", ""),
            gr.update(visible=True),
            f"✅ 草稿就绪（loop_based={draft.get('loop_based')}）{grid_note}")


def do_revise(feedback: str, prompt_now: str, sess: dict):
    """按自然语言反馈让大脑修订 prompt。"""
    if not sess.get("draft"):
        raise gr.Error("先草拟")
    feedback = (feedback or "").strip()
    if not feedback:
        raise gr.Error("反馈为空")
    brain = get_brain(sess)
    rev = brain.think_json(
        SYSTEM_PROMPT,
        f"用户需求：{sess['need']}\n"
        f"当前 prompt：{prompt_now}\n"
        f"用户反馈：{feedback}\n\n"
        "按反馈修订 prompt（遵守铁律），按此 schema 输出（verdict 固定 retry_prompt）：\n"
        f"{REVIEW_SCHEMA}")
    new_prompt = rev.get("prompt_en", prompt_now)
    _revise_rec = sess["log"].emit("revise", feedback=feedback, old=prompt_now,
                                  new=new_prompt, reason=rev.get("reason", ""))
    _db_call(sess, DB.add_draft, sess["id"], new_prompt,
             rationale=f"修订：{rev.get('reason', '')}")
    _db_call(sess, DB.add_event, sess["id"], "revise", _revise_rec)
    return sess, new_prompt, f"✏️ 已修订：{rev.get('reason', '')}"


# 本地补丁（2026-08-07，C 机 UX）：do_generate 改为生成器，生成期间持续向下推送
# 状态行（候选 i/N · 已用时长 · 粗略 ETA）。原版靠 gr.Progress 在本机 Gradio 6.17.3
# 上不渲染任何进度指示，用户误以为卡死。只加可视化，判定/留痕逻辑逐行未动。
def do_generate(prompt: str, grid: str, n_cand: int, seed0: int, sess: dict,
                progress=gr.Progress()):
    """N 抽生成 + 初筛。产出候选卡片数据。"""
    if not sess.get("draft"):
        raise gr.Error("先草拟")
    prompt = (prompt or "").strip()
    if not prompt:
        raise gr.Error("prompt 为空")
    sess["prompt"] = prompt
    _confirm_rec = sess["log"].emit("confirm_draft", prompt=prompt, grid=grid)
    _db_call(sess, DB.confirm_draft, sess["id"], prompt)
    _db_call(sess, DB.add_event, sess["id"], "confirm_draft", _confirm_rec)
    loop_based = as_bool(sess["draft"].get("loop_based"))
    grid_val = None if grid == "自由" else grid
    cands = []
    n = int(n_cand)
    PER_SONG_SEC = 40.0  # 本地实测单首 wall（HF 离线后）：装载 ~30s + 采样 ~9s
    idle = [gr.update()] * 12  # 6 卡位 × (audio, text)，中间帧不动
    for i in range(n):
        seed = int(seed0) + i
        progress(i / n, desc=f"生成候选 {i+1}/{n}（seed {seed}）…")
        gdir = Path(sess["dir"]) / f"cand_{seed}"
        box: dict = {}

        def _job():  # 单抽进后台线程，主协程每 2s 刷一次状态行
            try:
                gen = tools.generate(prompt=prompt, seed=seed, outdir=gdir)
                box["ev"] = evaluate_candidate(gen["audio_path"], grid=grid_val,
                                               loop_based=loop_based)
                box["gen"] = gen
                # 尾部死寂自动剪尾（ADR-0011：剪尾取代 ending_fix 治死寂——
                # 拉伸静音只得更长静音，2026-08-12 实证越治越糟；
                # fail_flags 结构化判定"唯一失败=尾部死寂"，复检口径零改动）。
                ff = box["ev"].get("fail_flags") or {}
                if (not box["ev"]["gates_ok"] and ff.get("tail_dead")
                        and not (ff.get("struct") or ff.get("mid_gap")
                                 or ff.get("hf_seg"))):
                    gap_start = ff.get("tail_gap_start")
                    if gap_start is None:
                        box["surgery"] = {"kind": "tail_trim",
                                          "error": "缺 tail_gap_start，无法落刀"}
                    elif gap_start - TRIM_BUFFER_SEC < TRIM_MIN_SEC:
                        box["surgery"] = {"kind": "tail_trim", "skipped": True,
                                          "note": f"剪完仅 {gap_start - TRIM_BUFFER_SEC:.1f}s "
                                                  f"< {TRIM_MIN_SEC:.0f}s 下限（残品不交付）",
                                          "before": box["ev"]["gates_why"]}
                    else:
                        trimmed = gdir / "tail_trimmed.wav"
                        try:
                            tr = tools.tail_trim(gen["audio_path"], trimmed,
                                                 gap_start,
                                                 buffer_sec=TRIM_BUFFER_SEC,
                                                 min_sec=TRIM_MIN_SEC)
                            if tr.get("skipped"):
                                box["surgery"] = {"kind": "tail_trim", "skipped": True,
                                                  "note": tr.get("skip_reason", "剪完不足下限"),
                                                  "before": box["ev"]["gates_why"]}
                            else:
                                ev2 = evaluate_candidate(trimmed, grid=grid_val,
                                                         loop_based=loop_based)
                                box["surgery"] = {"kind": "tail_trim",
                                                  "trimmed_wav": str(trimmed),
                                                  "before": box["ev"]["gates_why"],
                                                  "after_ok": ev2["gates_ok"],
                                                  "after": ev2["gates_why"],
                                                  "trim_from_sec": tr.get("trim_from_sec"),
                                                  "trim_to_sec": tr.get("trim_to_sec")}
                                if ev2["gates_ok"]:
                                    box["ev"] = ev2
                                    box["gen"] = {**gen, "audio_path": str(trimmed)}
                        except Exception as se:  # 剪尾失败不炸批次，按原判定走
                            box["surgery"] = {"kind": "tail_trim",
                                              "error": str(se)[:300]}
            except Exception as e:  # 单抽失败不炸全批，留痕后继续
                box["err"] = e

        th = threading.Thread(target=_job, daemon=True)
        t0 = time.time()
        th.start()
        while th.is_alive():
            el = time.time() - t0
            eta = max(0.0, PER_SONG_SEC * (n - i) - el)
            yield (sess, *idle, gr.update(),
                   f"⏳ 候选 {i+1}/{n} 生成中（seed {seed}）· 已用 {el:.0f}s · "
                   f"本批预计还需 ~{eta:.0f}s")
            time.sleep(2)
        th.join()
        el = time.time() - t0
        if "err" in box:
            sess["log"].emit("generate_error", seed=seed, error=str(box["err"])[:300])
            continue
        gen, ev = box["gen"], box["ev"]
        cand = {"seed": seed, "wav": gen["audio_path"],
                "gen_seconds": gen.get("gen_seconds"),
                "metrics": ev["metrics"], "jury_flags": ev["gates_why"],
                "gates_ok": ev["gates_ok"]}
        if box.get("surgery"):  # 剪尾/尾奏手术留痕（成/败/跳过都留，ADR-0011）
            cand["surgery"] = box["surgery"]
            sess["log"].emit(box["surgery"].get("kind", "ending_fix"),
                             seed=seed, **box["surgery"])
        cands.append(cand)
        sess["log"].emit("candidate", seed=seed, gen_seconds=cand["gen_seconds"],
                         metrics=ev["metrics"], jury=ev.get("jury"),
                         gates_ok=ev["gates_ok"],
                         gates_why=ev["gates_why"])
        _db_call(sess, DB.add_candidate, sess["id"], seed,
                 prompt=prompt, wav_path=str(gen["audio_path"]),
                 engine=gen.get("engine"), gen_seconds=cand["gen_seconds"],
                 metrics=ev["metrics"], jury=ev.get("jury"),
                 gates_ok=ev["gates_ok"], gates_why=ev["gates_why"])
        _db_call(sess, DB.set_status, sess["id"], "generated")
        yield (sess, *idle, gr.update(),
               f"⏳ 候选 {i+1}/{n} 完成（用时 {el:.0f}s），继续下一首…")
    if not cands:
        raise gr.Error("本批全部生成失败，看 decision_log")
    sess["candidates"] = cands
    yield (sess, *render_candidates(cands), gr.update(visible=True),
           f"✅ {len(cands)}/{n} 首生成完毕 — 往下③拍板")


def render_candidates(cands: list):
    """候选 → 各卡片组件值（最多 6 卡位，不足隐藏）。"""
    outs = []
    for i in range(6):
        if i < len(cands):
            c = cands[i]
            m = c["metrics"]
            # 手术状态全可见（2026-08-09 前端复审：原来只显示成功案例）
            surg = c.get("surgery") or {}
            if surg.get("after_ok") and surg.get("kind") == "tail_trim":
                surgery_note = (f"✂ 尾寂已剪（{surg.get('trim_from_sec', '?')}s → "
                                f"{surg.get('trim_to_sec', '?')}s，ADR-0011）\n")
            elif surg.get("after_ok"):
                surgery_note = "🔧 尾奏手术修复\n"
            elif surg.get("skipped"):
                surgery_note = f"✂ 不剪：{surg.get('note', '')[:40]}\n"
            elif surg.get("error"):
                surgery_note = "🔧 修复失败（已按原样呈现）\n"
            elif surg:
                surgery_note = f"🔧 修复未过检（{surg.get('after', '')[:30]}）\n"
            else:
                surgery_note = ""
            info = (f"seed {c['seed']} · {c['gen_seconds']}s 生成\n"
                    f"{surgery_note}"
                    f"copy%={m.get('copy_pct')} unique={m.get('unique_ratio')}\n"
                    f"{'✅ 过门槛' if c['gates_ok'] else '⛔ ' + c['jury_flags']}")
            outs += [gr.update(visible=True, value=c["wav"]),
                     gr.update(visible=True, value=info)]
        else:
            outs += [gr.update(visible=False), gr.update(visible=False)]
    return outs


def do_pick(choice: str, sess: dict):
    """决策点2/3：拍板 → loudness_fix → 终检。"""
    cands = sess.get("candidates") or []
    if not cands:
        raise gr.Error("没有候选")
    try:
        idx = int(choice.split("#")[1]) - 1
        cand = cands[idx]
    except Exception:
        raise gr.Error("先选一个候选")
    fixed = Path(sess["dir"]) / "final.wav"
    tools.loudness_fix(cand["wav"], fixed)
    probe = tools.audio_probe(fixed)
    _deliver_rec = sess["log"].emit("deliver", chosen_seed=cand["seed"],
                                    final_wav=str(fixed), probe=probe)
    _db_call(sess, DB.mark_chosen, sess["id"], cand["seed"])
    _db_call(sess, DB.add_delivery, sess["id"], str(fixed),
             chosen_seed=cand["seed"], probe=probe)
    _db_call(sess, DB.add_event, sess["id"], "deliver", _deliver_rec)
    manifest = {"session": sess["id"], "need": sess["need"], "prompt": sess["prompt"],
                "grid": sess["draft"].get("grid"), "chosen_seed": cand["seed"],
                "candidates": [{k: v for k, v in c.items()} for c in cands],
                "probe": probe, "decision_log": str(sess["log"].path)}
    (Path(sess["dir"]) / "final_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = (f"🎵 交付：seed {cand['seed']}\n"
               f"响度 {probe.get('loudness_lufs')} LUFS · 峰值 {probe.get('true_peak_dbtp')} dBTP"
               f" · 时长 {probe.get('duration_sec')}s\n"
               f"硬指标{'✅ 全过' if probe.get('overall_pass') else '⛔ 有不合格项'}\n"
               f"会话目录：{sess['dir']}")
    return sess, str(fixed), summary, gr.update(visible=True)


def do_pack(sess: dict, cover_img: str | None):
    """决策点3 后：FR8 物料包（封面描述+元数据+三平台文案）。"""
    if not sess.get("dir") or not (Path(sess["dir"]) / "final_manifest.json").exists():
        raise gr.Error("先拍板交付")
    pack = release_pack.build(sess["dir"], cover_src=cover_img or None,
                              brain=get_brain(sess))
    sess["log"].emit("release_pack", title=pack["metadata"]["title"],
                     cover_status=pack["cover"]["status"])
    _db_call(sess, DB.add_release_pack, sess["id"], pack["metadata"]["title"],
             pack["cover"]["status"],
             str(Path(sess["dir"]) / "release_pack.json"))
    m, c = pack["metadata"], pack["copy"]
    cover_line = (f"封面 ✅ {pack['cover']['cover_path']}"
                  if pack["cover"]["cover_path"]
                  else f"封面描述（待外部出图）：{pack['cover']['cover_prompt']}")
    text = (f"📦 《{m['title']}》物料包 → {sess['dir']}/release_pack.json\n\n"
            f"{cover_line}\n\n"
            f"【简介】{m['description']}\n"
            f"【标签】{'、'.join(m['tags'])}\n\n"
            f"【短视频】{c['short_video']}\n\n"
            f"【音乐平台】{c['music_platform']}\n\n"
            f"【社媒】{c['social_media']}")
    return sess, gr.update(value=text, visible=True)


def do_save_brain(base_url: str, model: str, api_key: str, sess: dict):
    """保存自定义大脑配置（仓库外 ~/.config/musagent/brain.json，权限 600）。"""
    base_url, model, api_key = (base_url or "").strip(), (model or "").strip(), (api_key or "").strip()
    if not base_url or not api_key:
        raise gr.Error("base_url 和 API key 必填")
    cfg = {"base_url": base_url.rstrip("/"), "model": model or None, "token": api_key}
    BRAIN_CFG_FILE.parent.mkdir(parents=True, exist_ok=True)
    BRAIN_CFG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    BRAIN_CFG_FILE.chmod(0o600)
    sess["brain_cfg"] = cfg
    if sess.get("log"):
        sess["log"].emit("brain_config", base_url=cfg["base_url"], model=cfg.get("model"))
    return sess, brain_status_text(cfg)


def do_clear_brain(sess: dict):
    """恢复默认（删自定义配置，回环境变量）。"""
    BRAIN_CFG_FILE.unlink(missing_ok=True)
    sess.pop("brain_cfg", None)
    return sess, brain_status_text(None)


def do_test_brain(base_url: str, model: str, api_key: str, sess: dict):
    """连通性测试：兜底链=界面所填 → 已保存配置 → 环境变量。"""
    base_url, model, api_key = (base_url or "").strip(), (model or "").strip(), (api_key or "").strip()
    if not (base_url and api_key):
        cfg = sess.get("brain_cfg") or load_brain_cfg() or _env_brain_cfg()
        if cfg:
            base_url = base_url or cfg["base_url"]
            api_key = api_key or cfg["token"]
            model = model or cfg.get("model") or ""
        else:
            raise gr.Error("填 base_url + API key，或先保存配置")
    try:
        t0 = datetime.now()
        Brain(base_url=base_url, token=api_key, model=model or None,
              timeout=30).think("你是连通性测试探针。", "只回复两个字：正常",
                                max_tokens=256)  # 思考型模型先吃 thinking 额度，给足余量
        dt = (datetime.now() - t0).total_seconds()
        return f"✅ 连接正常（{dt:.1f}s）——{base_url} · 模型 {model or '默认'}"
    except Exception as e:
        return f"⛔ 连接失败：{str(e)[:300]}"


def build_app() -> gr.Blocks:
    with gr.Blocks(title="MusAgent · 音乐工坊") as app:
        gr.Markdown("# 🎼 MusAgent · 音乐工坊\n一句话 → 过检原创纯音乐（95s）。"
                    "三个人工决策点：**简报确认 → 候选拍板 → 交付确认**。")
        sess = gr.State({})

        _init_cfg = load_brain_cfg()
        _init_env = _env_brain_cfg()
        _prefill = _init_cfg or _init_env  # 面板预填现行生效值（base/model；key 不回填）
        with gr.Accordion("🧠 大脑 API 设置（默认走环境变量，可换任何 Anthropic 兼容服务）",
                          open=False):
            brain_status = gr.Markdown(brain_status_text(_init_cfg))
            with gr.Row():
                preset = gr.Dropdown(label="服务商预设", choices=list(BRAIN_PRESETS),
                                     value="Kimi（月之暗面）", scale=1)
                brain_base = gr.Textbox(label="base_url", scale=2,
                                        value=(_prefill or {}).get("base_url")
                                        or BRAIN_PRESETS["Kimi（月之暗面）"][0])
                brain_model = gr.Textbox(label="模型名", scale=1,
                                         value=(_prefill or {}).get("model")
                                         or BRAIN_PRESETS["Kimi（月之暗面）"][1])
            with gr.Row():
                brain_key = gr.Textbox(label="API key", type="password", scale=3,
                                       placeholder="sk-...（保存到 ~/.config/musagent/，不进仓库）")
                test_btn = gr.Button("⚡ 测试连接", scale=1)
                save_btn = gr.Button("💾 保存并启用", variant="primary", scale=1)
                clear_btn = gr.Button("↩ 恢复默认", scale=1)
            brain_test_out = gr.Markdown("")

        with gr.Row():
            need = gr.Textbox(label="一句话需求", scale=3,
                              placeholder="例：雨夜便利店里的孤独感，慢一点的钢琴")
            draft_btn = gr.Button("① 草拟简报", variant="primary", scale=1)
        draft_status = gr.Markdown("")

        with gr.Group(visible=False) as draft_box:
            with gr.Row():
                grid = gr.Dropdown(label="风格格", scale=1, choices=GRID_CHOICES)
                rationale = gr.Textbox(label="大脑理由", interactive=False, scale=2)
                risk = gr.Textbox(label="预期风险", interactive=False, scale=1)
            prompt = gr.Textbox(label="生成 prompt（可直接改）", lines=3)
            with gr.Row():
                feedback = gr.Textbox(label="对大脑说怎么改（自然语言）", scale=3,
                                      placeholder="例：再稀疏一点 / 换成古筝主导")
                revise_btn = gr.Button("↻ 让大脑修订", scale=1)
            revise_status = gr.Markdown("")
            with gr.Row():
                n_cand = gr.Slider(2, 6, value=4, step=1, label="抽卡数")
                seed0 = gr.Number(value=4201, label="起始 seed", precision=0)
                gen_btn = gr.Button("② 确认，开抽", variant="primary")
            gen_status = gr.Markdown("")  # 本地补丁: 生成进度状态行

        with gr.Group(visible=False) as cand_box:
            gr.Markdown("### 候选拍板（③ 选一个交付）")
            audios, infos = [], []
            for i in range(6):
                with gr.Row():
                    a = gr.Audio(label=f"候选 #{i+1}", visible=False, interactive=False)
                    t = gr.Textbox(label="读数", visible=False, interactive=False, lines=3)
                audios.append(a)
                infos.append(t)
            pick = gr.Radio(label="拍板", choices=[f"#{i+1}" for i in range(6)],
                            value="#1")
            pick_btn = gr.Button("③ 拍板交付", variant="primary")

        with gr.Group(visible=False) as final_box:
            final_audio = gr.Audio(label="成品（-14 LUFS 已归一）", interactive=False)
            final_info = gr.Textbox(label="终检", interactive=False, lines=4)
            with gr.Row():
                cover_up = gr.Image(label="封面源图（可选：外部出图后上传，自动裁方 3000px）",
                                    type="filepath", scale=1)
                pack_btn = gr.Button("④ 生成物料包（封面描述+元数据+三平台文案）",
                                     variant="secondary", scale=2)
            pack_out = gr.Textbox(label="物料包", interactive=False, lines=14, visible=False)

        draft_btn.click(do_draft, [need, sess],
                        [sess, grid, prompt, rationale, risk, draft_box, draft_status])
        preset.change(lambda p: BRAIN_PRESETS[p], preset,
                      [brain_base, brain_model])
        save_btn.click(do_save_brain, [brain_base, brain_model, brain_key, sess],
                       [sess, brain_status])
        clear_btn.click(do_clear_brain, [sess], [sess, brain_status])
        test_btn.click(do_test_brain, [brain_base, brain_model, brain_key, sess],
                       brain_test_out)
        revise_btn.click(do_revise, [feedback, prompt, sess],
                         [sess, prompt, revise_status])
        pick_btn.click(do_pick, [pick, sess],
                       [sess, final_audio, final_info, final_box])
        pack_btn.click(do_pack, [sess, cover_up],
                       [sess, pack_out])
        # 生成防并发（2026-08-09 前端复审：生成中再点②会双生成器并发改同一
        # sess["candidates"] + 同 seed 目录互写 + DB 双插）
        gen_btn.click(do_generate, [prompt, grid, n_cand, seed0, sess],
                      [sess, *sum([[a, t] for a, t in zip(audios, infos)], []), cand_box,
                       gen_status], concurrency_limit=1)
    return app


def main():
    app = build_app()
    app.launch(server_name="127.0.0.1", server_port=7860, css=CSS,
               allowed_paths=[str(SESSIONS)], inbrowser=True)


if __name__ == "__main__":
    main()
