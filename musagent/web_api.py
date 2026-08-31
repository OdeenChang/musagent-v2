# -*- coding: utf-8 -*-
"""
web_api.py — MusAgent 创作流 HTTP API + 新前端宿主（2026-08-09 前端重构）

替代 Gradio 的创作四步流，后端逻辑零改动——只是把 app.py 里的 Gradio 回调
（do_draft/do_revise/do_generate/do_pick）换成 REST + 后台 job，红线全保留：
evaluate_candidate 门槛口径唯一 / token 不进日志 / 决策原文落 decision_log.jsonl。

端点一览：
  GET  /                          → static/index.html（ChatGPT 风单文件前端）
  GET  /api/health                → 环境自检（引擎/模型/ffmpeg/大脑）
  GET|POST|DELETE /api/brain      → 大脑配置（~/.config/musagent/brain.json）
  POST /api/brain/test            → 大脑连通性测试
  POST /api/chat/draft            → 一句话 → 新会话 + 大脑简报（决策点1）
  POST /api/chat/revise           → 自然语言反馈 → 修订 prompt
  POST /api/chat/generate         → N 抽生成（后台 job，决策点2 前置）
  GET  /api/chat/jobs/{job_id}    → 生成进度轮询
  POST /api/chat/pick             → 拍板 → loudness_fix → mp3 → 交付（决策点3）
  GET  /api/chat/{sid}/history    → 对话线程回放（events 表重建）
  GET  /api/sessions              → 历史会话侧栏列表
  GET  /api/audio?path=...        → 音频服务（限 outputs/sessions 内）

启动：python musagent/web_api.py  →  http://127.0.0.1:8000
开发模式：MUSAGENT_FAKE_ENGINE=1 用 ffmpeg 合成音频打桩（无 GPU 机器可测全链路）
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # 允许直接 python musagent/web_api.py

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from musagent.db import DB
from musagent.orchestrator import tools
from musagent.orchestrator.brain import Brain, BrainError, _load_credentials
from musagent.orchestrator.loop import (
    COPY_EXEMPT_GRIDS, GATE_COPY_PCT, GATE_UNIQUE_RATIO,
    DecisionLog, DRAFT_SCHEMA, REVIEW_SCHEMA, SYSTEM_PROMPT,
    TRIM_BUFFER_SEC, TRIM_MIN_SEC,
    as_bool, evaluate_candidate,
)
from musagent.paths import muq_submodel_status

REPO = Path(__file__).resolve().parent.parent
SESSIONS = REPO / "outputs" / "sessions"
STATIC = Path(__file__).resolve().parent / "static"
BRAIN_CFG_FILE = Path.home() / ".config" / "musagent" / "brain.json"

GRID_CHOICES = ["钢琴小品", "律动电子", "氛围", "吉他摇滚", "国风", "自由"]
FAKE_ENGINE = os.environ.get("MUSAGENT_FAKE_ENGINE") == "1"

# session_id 严格白名单 + 路径收容（2026-08-09 安全复审 #1：
# 原 SESSIONS/body.session_id 直接拼，"../../" 可穿出会话根）
import re as _re
_SID_RE = _re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _session_dir(sid: str) -> Path:
    """session_id → 会话目录，越界一律 404/400，绝不碰 SESSIONS 外的路径。"""
    if not _SID_RE.fullmatch(sid or ""):
        raise HTTPException(400, "非法 session_id")
    sdir = (SESSIONS / sid).resolve()
    if not sdir.is_relative_to(SESSIONS.resolve()) or not sdir.is_dir():
        raise HTTPException(404, "会话不存在")
    return sdir

app = FastAPI(title="MusAgent · 音乐工坊")

# ---- SQLite（同 app.py 口径：任何故障不许阻断生成，降级为仅文件留痕）----
_db = None


def _get_db():
    global _db
    if _db is None:
        try:
            _db = DB()
        except Exception:
            _db = False
    return _db or None


def _db_call(sess: dict | None, fn, *args, **kwargs):
    d = _get_db()
    if not d:
        return None
    try:
        return fn(d, *args, **kwargs)
    except Exception as e:  # noqa: BLE001
        if sess and sess.get("log"):
            try:
                sess["log"].emit("db_error", error=str(e)[:200])
            except Exception:
                pass
        return None


# ---- 大脑配置（与 app.py 同一文件同一格式，token 永不出现在任何响应/日志）----

def _load_brain_cfg() -> dict | None:
    if BRAIN_CFG_FILE.exists():
        try:
            cfg = json.loads(BRAIN_CFG_FILE.read_text(encoding="utf-8"))
            if cfg.get("base_url") and cfg.get("token"):
                return cfg
        except Exception:
            pass
    return None


def _env_brain_cfg() -> dict | None:
    try:
        base, token, model = _load_credentials()
        return {"base_url": base, "token": token, "model": model}
    except BrainError:
        return None


def _get_brain() -> Brain:
    cfg = _load_brain_cfg()
    if cfg:
        return Brain(base_url=cfg["base_url"], token=cfg["token"],
                     model=cfg.get("model"))
    return Brain()  # 环境变量兜底；没有则 Brain 构造抛 BrainError → 400


def _mask(token: str) -> str:
    return token[:4] + "…" + token[-4:] if token and len(token) > 8 else "已配置"


# ---- 会话 ----

def _new_session(need: str) -> dict:
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    d = SESSIONS / ts
    n = 1
    while d.exists():  # 秒级连点撞目录追加序号
        n += 1
        d = SESSIONS / f"{ts}-{n}"
    d.mkdir(parents=True, exist_ok=True)
    return {"id": d.name, "dir": str(d), "need": need,
            "log": DecisionLog(d / "decision_log.jsonl")}


def _audio_url(path: str | Path) -> str:
    from urllib.parse import quote
    return "/api/audio?path=" + quote(str(path))


def _star_rating(ev: dict, grid_val: str | None, loop_based: bool) -> int:
    """五星制评分（2026-08-30 用户拍板）：五项体检各值一星，一项不达标扣一星，
    前端只显示星星不显示拒因（措辞太硬，红字劝退）。豁免口径与门槛完全一致：
    copy 系两项在 loop_based/律动电子格不扣；mid_gap/hf_seg 的 fail_flags 本身
    已按格控管（非强制格不置位），直接信任。floor=1 星：响了的歌不给零蛋。"""
    m = ev.get("metrics") or {}
    ff = ev.get("fail_flags") or {}
    stars = 5
    if not (loop_based or grid_val in COPY_EXEMPT_GRIDS):
        if m.get("copy_pct", 0) > GATE_COPY_PCT:
            stars -= 1
        if m.get("unique_ratio", 1) < GATE_UNIQUE_RATIO:
            stars -= 1
    if ff.get("tail_dead"):
        stars -= 1
    if ff.get("mid_gap"):
        stars -= 1
    if ff.get("hf_seg"):
        stars -= 1
    return max(stars, 1)


# ---------- 环境自检 ----------

@app.get("/api/health")
def health():
    try:
        fv = subprocess.run(["ffmpeg", "-version"], capture_output=True,
                            text=True, timeout=10)
        ffmpeg_ok = fv.returncode == 0
        filters = subprocess.run(["ffmpeg", "-hide_banner", "-filters"],
                                 capture_output=True, text=True, timeout=15).stdout
        rubberband = "rubberband" in filters
        lame = "libmp3lame" in subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"], capture_output=True,
            text=True, timeout=15).stdout
    except Exception:
        ffmpeg_ok = rubberband = lame = False
    muq_ok, muq_why = muq_submodel_status()
    brain_ok = bool(_load_brain_cfg() or _env_brain_cfg())
    return {
        "ffmpeg": ffmpeg_ok,
        "rubberband": rubberband,   # False 时 ending_fix 自动降级 atempo，非致命
        "libmp3lame": lame,         # False 时交付只出 wav 不出 mp3
        "muq_models": muq_ok,
        "muq_why": muq_why,
        "brain_configured": brain_ok,
        "fake_engine": FAKE_ENGINE,
    }


# ---------- 大脑配置 ----------

class BrainIn(BaseModel):
    base_url: str
    token: str
    model: str | None = None


@app.get("/api/brain")
def get_brain_cfg():
    cfg = _load_brain_cfg()
    if cfg:
        return {"source": "自定义配置", "base_url": cfg["base_url"],
                "model": cfg.get("model"), "token_masked": _mask(cfg["token"])}
    env = _env_brain_cfg()
    if env:
        return {"source": "环境变量", "base_url": env["base_url"],
                "model": env["model"], "token_masked": _mask(env["token"])}
    return {"source": "未配置", "base_url": "", "model": "", "token_masked": ""}


@app.post("/api/brain")
def save_brain_cfg(body: BrainIn):
    base_url = body.base_url.strip().rstrip("/")
    token = body.token.strip()
    if not base_url or not token:
        raise HTTPException(400, "base_url 和 API key 必填")
    cfg = {"base_url": base_url, "model": (body.model or "").strip() or None,
           "token": token}
    BRAIN_CFG_FILE.parent.mkdir(parents=True, exist_ok=True)
    BRAIN_CFG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2),
                              encoding="utf-8")
    BRAIN_CFG_FILE.chmod(0o600)
    return {"saved": True, "base_url": base_url, "model": cfg["model"]}


@app.delete("/api/brain")
def clear_brain_cfg():
    BRAIN_CFG_FILE.unlink(missing_ok=True)
    return {"cleared": True}


# 安全复审 #2 说明（SSRF 指控→不修）：本端点的功能就是"测试用户自己填的
# LLM 服务地址"，本机单用户工具，调用者与被调者同一人；限制私网/localhost
# 会误杀 one-api/ollama 等自托管网关（合法主场景）。风险已在 README 声明。
class BrainTestIn(BaseModel):
    """测试端点专用：三字段全可空（{} = 测已保存/环境变量配置）。
    不能用 BrainIn——它的必填校验会把空 body 拦成 422，兜底链永远到不了
    （2026-08-09 自检实抓）。"""
    base_url: str | None = None
    token: str | None = None
    model: str | None = None


@app.post("/api/brain/test")
def test_brain(body: BrainTestIn | None = None):
    """连通性测试，响应必须带 source——"测的是哪份配置"对用户明示
    （2026-08-09 用户实抓：表单全空时静默兜底 env，界面上"没输入也成功"，
    不知道测的是什么，视为 bug）。"""
    base_url = (body.base_url.strip() if body and body.base_url else "")
    token = (body.token.strip() if body and body.token else "")
    model = (body.model.strip() if body and body.model else "")
    if base_url or token:
        # 填了就必须填全——只填一半按表单错误处理，不许静默混用兜底
        if not (base_url and token):
            raise HTTPException(400, "base_url 和 API key 要填就一起填")
        source = "本次填写"
    else:
        cfg = _load_brain_cfg()
        source = "已保存的配置"
        if not cfg:
            cfg = _env_brain_cfg()
            source = "环境变量"
        if not cfg:
            raise HTTPException(400, "尚未配置大脑：填 base_url + API key 再测")
        base_url, token = cfg["base_url"], cfg["token"]
        model = model or cfg.get("model") or ""
    try:
        t0 = datetime.now()
        Brain(base_url=base_url, token=token, model=model or None,
              timeout=30).think("你是连通性测试探针。", "只回复两个字：正常",
                                max_tokens=256)
        dt = (datetime.now() - t0).total_seconds()
        return {"ok": True, "seconds": round(dt, 1), "source": source,
                "base_url": base_url, "model": model or None}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300], "source": source,
                "base_url": base_url}


# ---------- 决策点1：草拟简报 ----------

class DraftIn(BaseModel):
    need: str = Field(max_length=2000)


@app.post("/api/chat/draft")
def chat_draft(body: DraftIn):
    need = body.need.strip()
    if not need:
        raise HTTPException(400, "先输入一句话需求")
    try:  # 先验大脑再建会话——否则每次未配置的点击产一个只有 intake 的孤儿目录
        brain = _get_brain()
    except BrainError as e:
        raise HTTPException(400, f"大脑未配置：{e}——先点左下角 ⚙ 设置 API")
    sess = _new_session(need)
    sess["log"].emit("intake", need=need)
    try:
        draft = brain.think_json(
            SYSTEM_PROMPT,
            f"用户需求：{need}\n\n按此 schema 输出：\n{DRAFT_SCHEMA}")
    except BrainError as e:
        raise HTTPException(502, f"大脑调用失败：{str(e)[:300]}")
    rec = sess["log"].emit("draft", **draft)
    _db_call(sess, DB.upsert_session, sess["id"], need,
             grid=draft.get("grid"), loop_based=draft.get("loop_based"),
             status="drafted", dir=sess["dir"])
    _db_call(sess, DB.add_draft, sess["id"], draft.get("prompt_en", ""),
             rationale=draft.get("rationale", ""),
             expected_risk=draft.get("expected_risk", ""))
    _db_call(sess, DB.add_event, sess["id"], "draft", rec)
    # 未知格归一"自由"（豁免/强制口径不许随 UI 分叉）
    raw_grid = draft.get("grid")
    grid_val = raw_grid if raw_grid in GRID_CHOICES[:-1] else "自由"
    return {
        "session_id": sess["id"],
        "grid": grid_val,
        "grid_note": ("" if grid_val == raw_grid or not raw_grid
                      else f"大脑给了未知格「{raw_grid}」，已按自由处理"),
        "prompt_en": draft.get("prompt_en", ""),
        "rationale": draft.get("rationale", ""),
        "expected_risk": draft.get("expected_risk", ""),
        "loop_based": as_bool(draft.get("loop_based")),
        "grid_choices": GRID_CHOICES,
    }


class ReviseIn(BaseModel):
    session_id: str = Field(max_length=64)
    prompt: str = Field(max_length=4000)
    feedback: str = Field(max_length=2000)


@app.post("/api/chat/revise")
def chat_revise(body: ReviseIn):
    if not body.feedback.strip():  # 与 Gradio 版口径对齐（app.py:177），空反馈不许惊动大脑
        raise HTTPException(400, "反馈为空——说点要改的方向再发")
    sdir = _session_dir(body.session_id)
    sess = {"id": body.session_id, "dir": str(sdir),
            "log": DecisionLog(sdir / "decision_log.jsonl")}
    try:
        rev = _get_brain().think_json(
            SYSTEM_PROMPT,
            f"当前 prompt：{body.prompt}\n用户反馈：{body.feedback}\n\n"
            "按反馈修订 prompt（遵守铁律），按此 schema 输出"
            "（verdict 固定 retry_prompt）：\n" + REVIEW_SCHEMA)
    except BrainError as e:
        raise HTTPException(502, f"大脑调用失败：{str(e)[:300]}")
    new_prompt = rev.get("prompt_en", body.prompt)
    rec = sess["log"].emit("revise", feedback=body.feedback, old=body.prompt,
                           new=new_prompt, reason=rev.get("reason", ""))
    _db_call(sess, DB.add_draft, body.session_id, new_prompt,
             rationale=f"修订：{rev.get('reason', '')}")
    _db_call(sess, DB.add_event, body.session_id, "revise", rec)
    return {"prompt_en": new_prompt, "reason": rev.get("reason", "")}


# ---------- 决策点2：N 抽生成（后台 job + 进度轮询）----------

JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()

PER_SONG_SEC = 40.0  # 朋友机实测单首 wall（装载 ~30s + 采样 ~9s）


class GenerateIn(BaseModel):
    session_id: str = Field(max_length=64)
    prompt: str = Field(max_length=4000)
    grid: str = "自由"
    n: int = 3
    seed0: int = 4200
    loop_based: bool = False


def _fake_generate(outdir: Path, seed: int) -> str:
    """无 GPU 开发桩：ffmpeg 合成 95s 变奏音频（真实跑 evaluate_candidate）。"""
    outdir.mkdir(parents=True, exist_ok=True)
    wav = outdir / "output.wav"
    fc = (f"sine=frequency={380 + seed % 7 * 40}:duration=95[a];"
          f"sine=frequency={520 + seed % 5 * 30}:duration=95[b];"
          f"[a][b]amix=2,volume=0.25,tremolo=f=4:d=0.6,"
          f"aformat=channel_layouts=stereo")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", fc, str(wav)],
                   check=True, timeout=60)
    return str(wav)


def _generate_job(job_id: str, sess: dict, body: GenerateIn):
    """顺序抽 N 首：generate → evaluate → 尾部死寂自动手术（口径与 app.py 一致）。"""
    job = JOBS[job_id]
    try:  # 外层兜底（2026-08-10 自检 #1）：线程崩了 job 不许永驻 running，否则该会话永久 409
        _generate_job_inner(job, sess, body)
    except Exception as e:
        job["status"] = "error"
        job["message"] = f"生成任务异常中断：{str(e)[:300]}——重新开抽即可"
        try:
            sess["log"].emit("job_crash", error=str(e)[:300])
        except Exception:
            pass


def _generate_job_inner(job: dict, sess: dict, body: GenerateIn):
    grid_val = None if body.grid == "自由" else body.grid
    loop_based = body.loop_based
    confirm_rec = sess["log"].emit("confirm_draft", prompt=body.prompt, grid=body.grid)
    _db_call(sess, DB.confirm_draft, body.session_id, body.prompt)
    _db_call(sess, DB.add_event, body.session_id, "confirm_draft", confirm_rec)
    # 未过检自动补抽（2026-08-30 用户拍板：未达标作品不该端给用户拍板，
    # 每个未过检候选换新 seed 补抽一次，上限 2N 抽防全灭场景无限烧卡；
    # 不合格原曲仍完整留痕+入库，前端收进「草稿箱」折叠区）
    seeds = [body.seed0 + i for i in range(body.n)]
    max_attempts = body.n * 2
    passes = 0
    i = 0
    while i < len(seeds):
        seed = seeds[i]
        # i >= body.n 的是补抽签（seeds 前 n 个是原始抽，后面全是 retry 追加）。
        # 2026-08-31 用户拍板：补抽不对用户说"未过检重抽"，统一讲"为冲五星多试一次"
        msg = f"第 {i+1}/{len(seeds)} 抽（seed {seed}）生成中"
        if i >= body.n:
            msg += " · ✨ 为冲五星多试一次"
        job.update(current_seed=seed, message=msg)
        gdir = Path(sess["dir"]) / f"cand_{seed}"
        t0 = time.time()
        try:
            if FAKE_ENGINE:
                wav = _fake_generate(gdir, seed)
                gen = {"audio_path": wav, "engine": "fake-ffmpeg",
                       "gen_seconds": round(time.time() - t0, 1), "seed": seed}
            else:
                gen = tools.generate(prompt=body.prompt, seed=seed, outdir=gdir)
            ev = evaluate_candidate(gen["audio_path"], grid=grid_val,
                                    loop_based=loop_based)
            # 尾部死寂自动剪尾（ADR-0011：剪尾取代 ending_fix 治死寂——ending_fix
            # 是治戛然而止的渐慢缝合，拉伸静音只得更长静音，2026-08-12 实证
            # 15.3s→15.9s 越治越糟。fail_flags 结构化判定"唯一失败=尾部死寂"，
            # tail_gap_start 落刀锚点，复检走同一 evaluate_candidate 口径零改动）
            ff = ev.get("fail_flags") or {}
            surgery = None
            if (not ev["gates_ok"] and ff.get("tail_dead")
                    and not (ff.get("struct") or ff.get("mid_gap")
                             or ff.get("hf_seg"))):
                gap_start = ff.get("tail_gap_start")
                if gap_start is None:
                    surgery = {"kind": "tail_trim",
                               "error": "fail_flags 缺 tail_gap_start，无法落刀"}
                    sess["log"].emit("tail_trim", seed=seed, **surgery)
                elif gap_start - TRIM_BUFFER_SEC < TRIM_MIN_SEC:
                    surgery = {"kind": "tail_trim", "skipped": True,
                               "note": f"剪完仅 {gap_start - TRIM_BUFFER_SEC:.1f}s "
                                       f"< {TRIM_MIN_SEC:.0f}s 下限（残品不交付，ADR-0011）",
                               "before": ev["gates_why"]}
                    sess["log"].emit("tail_trim", seed=seed, **surgery)
                else:
                    trimmed = gdir / "tail_trimmed.wav"
                    try:
                        tr = tools.tail_trim(gen["audio_path"], trimmed, gap_start,
                                             buffer_sec=TRIM_BUFFER_SEC,
                                             min_sec=TRIM_MIN_SEC)
                        if tr.get("skipped"):
                            surgery = {"kind": "tail_trim", "skipped": True,
                                       "note": tr.get("skip_reason", "剪完不足下限"),
                                       "before": ev["gates_why"]}
                        else:
                            ev2 = evaluate_candidate(trimmed, grid=grid_val,
                                                     loop_based=loop_based)
                            surgery = {"kind": "tail_trim",
                                       "before": ev["gates_why"],
                                       "after": ev2["gates_why"],
                                       "after_ok": ev2["gates_ok"],
                                       "trim_from_sec": tr.get("trim_from_sec"),
                                       "trim_to_sec": tr.get("trim_to_sec")}
                            if ev2["gates_ok"]:
                                ev = ev2
                                gen = {**gen, "audio_path": str(trimmed)}
                        sess["log"].emit("tail_trim", seed=seed, **surgery)
                    except Exception as se:  # 剪尾失败不炸批次
                        surgery = {"kind": "tail_trim", "error": str(se)[:300]}
                        sess["log"].emit("tail_trim", seed=seed, error=str(se)[:300])
            stars = _star_rating(ev, grid_val, loop_based)
            cand = {"seed": seed, "wav_url": _audio_url(gen["audio_path"]),
                    "gen_seconds": gen.get("gen_seconds"), "stars": stars,
                    "metrics": ev["metrics"], "gates_why": ev["gates_why"],
                    "gates_ok": ev["gates_ok"], "surgery": surgery}
            if ev["gates_ok"]:
                passes += 1
            elif len(seeds) < max_attempts:
                retry_seed = body.seed0 + len(seeds)
                seeds.append(retry_seed)
                cand["retried_as"] = retry_seed
                job["retries"] = job.get("retries", 0) + 1  # 前端据此弹"为冲五星多试"气泡
                sess["log"].emit("auto_retry", seed=seed, retry_seed=retry_seed,
                                 why=ev["gates_why"][:200])
            sess["log"].emit("candidate", seed=seed, stars=stars,
                             gen_seconds=cand["gen_seconds"],
                             metrics=ev["metrics"], jury=ev.get("jury"),
                             gates_ok=ev["gates_ok"], gates_why=ev["gates_why"])
            _db_call(sess, DB.add_candidate, body.session_id, seed,
                     prompt=body.prompt, wav_path=str(gen["audio_path"]),
                     engine=gen.get("engine"), gen_seconds=cand["gen_seconds"],
                     metrics=ev["metrics"], jury=ev.get("jury"),
                     gates_ok=ev["gates_ok"], gates_why=ev["gates_why"])
            _db_call(sess, DB.set_status, body.session_id, "generated")
            job["candidates"].append(cand)
        except Exception as e:  # 单抽失败不炸全批，留痕继续
            sess["log"].emit("generate_error", seed=seed, error=str(e)[:300])
            job["errors"].append({"seed": seed, "error": str(e)[:300]})
        i += 1
        job["done"] = i
        job["passes"] = passes
    job["status"] = "done" if job["candidates"] else "error"
    job["message"] = (f"{passes}/{body.n} 首过检（未过检的也列出，听感你拍板）"
                      if job["candidates"] else "本批全部生成失败，看 decision_log")


@app.post("/api/chat/generate")
def chat_generate(body: GenerateIn):
    if body.grid not in GRID_CHOICES:  # 安全复审 #3：格白名单，与 draft 归一同口径
        raise HTTPException(400, f"未知格「{body.grid}」，可选：{GRID_CHOICES}")
    sdir = _session_dir(body.session_id)
    if not (body.prompt or "").strip():
        raise HTTPException(400, "prompt 为空")
    n = max(1, min(int(body.n), 6))
    body.n = n
    # 全局防并发（2026-08-10 自检：GPU 就一张，跨会话双开 = 两个推理子进程抢卡 OOM；
    # 口径与 Gradio 版 concurrency_limit=1 对齐，排队不如拒快）
    with JOBS_LOCK:
        for j in JOBS.values():
            if j.get("status") == "running":
                raise HTTPException(409, "已有生成任务在跑（GPU 单卡排队），跑完这轮再开")
        # 顺手清理 1h 前的已完成 job（JOBS 是内存字典，不清会随长跑胀大）
        for jid in [k for k, v in JOBS.items()
                    if v.get("status") != "running"
                    and time.time() - v.get("started", 0) > 3600]:
            del JOBS[jid]
        job_id = uuid.uuid4().hex[:12]
        JOBS[job_id] = {"status": "running", "session_id": body.session_id,
                        "total": n, "target": n, "done": 0, "passes": 0,
                        "retries": 0,
                        "current_seed": body.seed0,
                        "candidates": [], "errors": [], "started": time.time(),
                        "message": "排队中"}
    sess = {"id": body.session_id, "dir": str(sdir),
            "log": DecisionLog(sdir / "decision_log.jsonl")}
    threading.Thread(target=_generate_job, args=(job_id, sess, body),
                     daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/chat/jobs/{job_id}")
def job_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "job 不存在或已过期")
    elapsed = time.time() - job["started"]
    # ETA 按"还欠几首过检"估（补抽是概率事件，按最乐观算；宁少报不多报）
    remaining = max(0, job.get("target", job["total"]) - job.get("passes", 0))
    eta = max(0.0, PER_SONG_SEC * remaining)
    return {**job, "elapsed": round(elapsed), "eta": round(eta)}


# ---------- 决策点3：拍板交付 ----------

class PickIn(BaseModel):
    session_id: str
    seed: int


def _to_mp3(wav: Path) -> Path | None:
    mp3 = wav.with_suffix(".mp3")
    try:
        proc = subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(wav), "-codec:a", "libmp3lame", "-q:a", "2", str(mp3)],
            capture_output=True, text=True, timeout=120)
        return mp3 if proc.returncode == 0 and mp3.exists() else None
    except Exception:
        return None


@app.post("/api/chat/pick")
def chat_pick(body: PickIn):
    sdir = _session_dir(body.session_id)
    # 候选 wav 从 DB 取（权威）；DB 挂了退回目录扫描
    wav = None
    gates_why = None
    try:  # 2026-08-10 自检：裸查走安全壳口径，DB 故障不许 500，落目录扫描兜底
        d = _get_db()
        if d:
            row = d.conn.execute(
                "SELECT wav_path, gates_ok, gates_why FROM candidates "
                "WHERE session_id=? AND seed=?",
                (body.session_id, body.seed)).fetchone()
            if row:
                wav = row["wav_path"]
                # 2026-08-30 用户拍板（当日反转"未过检不许交付"）：任何候选都可
                # 拍板交付，机检只做建议不封锁；人压过机检要留痕供评审溯源
                if not row["gates_ok"]:
                    gates_why = row["gates_why"]
    except Exception:
        pass
    if not wav:  # 兜底：目录约定（先剪尾版/手术版后原版，ADR-0011）
        for cand in (sdir / f"cand_{body.seed}" / "tail_trimmed.wav",
                     sdir / f"cand_{body.seed}" / "ending_fixed.wav",
                     sdir / f"cand_{body.seed}" / "output.wav"):
            if cand.exists():
                wav = str(cand)
                break
    if not wav or not Path(wav).exists():
        raise HTTPException(404, f"找不到 seed {body.seed} 的候选音频")
    sess = {"id": body.session_id, "dir": str(sdir),
            "log": DecisionLog(sdir / "decision_log.jsonl")}
    fixed = sdir / "final.wav"
    try:
        tools.loudness_fix(wav, fixed)
        probe = tools.audio_probe(fixed)
    except Exception as e:
        raise HTTPException(500, f"交付处理失败：{str(e)[:300]}")
    mp3 = _to_mp3(fixed)
    rec = sess["log"].emit("deliver", chosen_seed=body.seed,
                           final_wav=str(fixed), probe=probe,
                           **({"override_gates": True, "gates_why": gates_why}
                              if gates_why else {}))
    _db_call(sess, DB.mark_chosen, body.session_id, body.seed)
    _db_call(sess, DB.add_delivery, body.session_id, str(fixed),
             chosen_seed=body.seed, probe=probe)
    _db_call(sess, DB.add_event, body.session_id, "deliver", rec)
    _db_call(sess, DB.set_status, body.session_id, "delivered")
    manifest = {"session": body.session_id, "chosen_seed": body.seed,
                "probe": probe, "mp3": str(mp3) if mp3 else None,
                "final_wav": str(fixed)}
    (sdir / "final_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"seed": body.seed, "probe": probe,
            "override_gates": bool(gates_why), "gates_why": gates_why,
            "wav_url": _audio_url(fixed),
            "mp3_url": _audio_url(mp3) if mp3 else None}


# ---------- 历史回放 ----------

@app.get("/api/sessions")
def list_sessions():
    d = _get_db()
    if not d:
        return []
    try:  # 2026-08-10 自检：DB 损坏时侧栏降级为空列表，不许整个 500
        return [dict(r) for r in d.conn.execute(
            """SELECT s.id, s.created_at, s.need, s.grid, s.status,
                      (SELECT COUNT(*) FROM candidates c WHERE c.session_id=s.id) AS n_candidates,
                      d.chosen_seed
               FROM sessions s
               LEFT JOIN deliveries d ON d.id=(SELECT MAX(id) FROM deliveries WHERE session_id=s.id)
               ORDER BY s.id DESC LIMIT 100""")]
    except Exception:
        return []


@app.get("/api/chat/{sid}/history")
def chat_history(sid: str):
    """decision_log.jsonl → 对话线程。双轨制里文件轨是主（events 表只镜像了
    draft/revise/confirm/deliver 四类，intake/candidate 只在文件里），
    历史回放必须以文件为准才能拿到完整线程。"""
    sdir = _session_dir(sid)
    recs = []
    log_path = sdir / "decision_log.jsonl"
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    msgs = []
    # 剪尾/尾奏手术事件按 seed 索引，候选卡回放带出留痕（ADR-0011）
    surg_by_seed = {}
    for r in recs:
        if r.get("phase") in ("tail_trim", "ending_fix"):
            surg_by_seed[r.get("seed")] = {
                k: v for k, v in r.items() if k not in ("ts", "phase", "seed")}
    for r in recs:
        phase = r.get("phase")
        if phase == "intake":
            msgs.append({"role": "user", "kind": "need", "text": r.get("need", "")})
        elif phase == "draft":
            msgs.append({"role": "agent", "kind": "draft", "grid": r.get("grid"),
                         "prompt_en": r.get("prompt_en", ""),
                         "rationale": r.get("rationale", ""),
                         "expected_risk": r.get("expected_risk", "")})
        elif phase == "revise":
            msgs.append({"role": "user", "kind": "feedback", "text": r.get("feedback", "")})
            msgs.append({"role": "agent", "kind": "revise",
                         "prompt_en": r.get("new", ""), "reason": r.get("reason", "")})
        elif phase == "candidate":
            wav = sdir / f"cand_{r.get('seed')}" / "output.wav"
            use = wav
            if r.get("gates_ok"):  # 过检候选优先放剪尾/手术版（ADR-0011）
                for alt in (sdir / f"cand_{r.get('seed')}" / "tail_trimmed.wav",
                            sdir / f"cand_{r.get('seed')}" / "ending_fixed.wav"):
                    if alt.exists():
                        use = alt
                        break
            msgs.append({"role": "agent", "kind": "candidate",
                         "seed": r.get("seed"), "gates_ok": r.get("gates_ok"),
                         "gates_why": r.get("gates_why", ""),
                         "stars": r.get("stars"),
                         "metrics": r.get("metrics") or {},
                         "surgery": surg_by_seed.get(r.get("seed")),
                         "wav_url": _audio_url(use) if use.exists() else None})
        elif phase == "generate_error":
            msgs.append({"role": "status", "kind": "error",
                         "text": f"seed {r.get('seed')} 生成失败：{r.get('error', '')[:120]}"})
        elif phase == "deliver":
            wav = sdir / "final.wav"
            mp3 = sdir / "final.mp3"
            msgs.append({"role": "agent", "kind": "deliver",
                         "seed": r.get("chosen_seed"), "probe": r.get("probe") or {},
                         "override_gates": bool(r.get("override_gates")),
                         "gates_why": r.get("gates_why"),
                         "wav_url": _audio_url(wav) if wav.exists() else None,
                         "mp3_url": _audio_url(mp3) if mp3.exists() else None})
    return {"session_id": sid, "messages": msgs}


@app.delete("/api/chat/{sid}")
def delete_chat_session(sid: str):
    """删除整条历史会话（2026-08-31 用户要）：DB 级联删 + 会话目录连 wav 一起清。
    幂等——目录已不在但 DB 还有行也照删；正在生成的会话不许删
    （GPU 子进程还在往里写文件，删了炸批次）。"""
    if not _SID_RE.fullmatch(sid or ""):
        raise HTTPException(400, "非法 session_id")
    with JOBS_LOCK:
        for j in JOBS.values():
            if j.get("status") == "running" and j.get("session_id") == sid:
                raise HTTPException(409, "这个会话正在生成中，跑完再删")
    sdir = (SESSIONS / sid).resolve()
    if not sdir.is_relative_to(SESSIONS.resolve()):
        raise HTTPException(400, "非法 session_id")
    d = _get_db()
    if d:
        try:
            d.delete_session(sid)
        except Exception as e:
            raise HTTPException(500, f"DB 删除失败：{str(e)[:200]}")
    shutil.rmtree(sdir, ignore_errors=True)
    return {"ok": True}


@app.get("/api/audio")
def serve_audio(path: str):
    """音频服务：只允许 outputs/sessions 内（防路径穿越）。
    不传 filename —— 否则 Content-Disposition: attachment; filename=final.mp3
    会压掉前端 <a download="用户歌名.mp3">（2026-08-10 用户实抓：
    命名框填了白填，下载下来永远叫 final.mp3）。"""
    base = SESSIONS.resolve()
    f = Path(path).resolve()
    if not f.is_relative_to(base) or not f.is_file():
        raise HTTPException(404, "音频不存在")
    media = "audio/mpeg" if f.suffix == ".mp3" else "audio/wav"
    return FileResponse(f, media_type=media)


# ---------- 静态前端 ----------

@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


def main():
    import socket

    import uvicorn

    # 2026-08-26 Windows 客户端配套：MUSAGENT_HOST=0.0.0.0 允许局域网访问。
    # 默认仍锁 127.0.0.1（单机软件口径不变）；0.0.0.0 时提示本机局域网 IP。
    host = os.environ.get("MUSAGENT_HOST", "127.0.0.1")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        if s.connect_ex(("127.0.0.1", 8000)) == 0:
            print("=" * 56)
            print("  端口 8000 已被占用 —— 服务很可能已经在运行")
            print("  请直接访问:  http://127.0.0.1:8000")
            print("=" * 56)
            sys.exit(0)
    if FAKE_ENGINE:
        print("⚠️  MUSAGENT_FAKE_ENGINE=1：开发打桩模式，音频为 ffmpeg 合成")
    if host != "127.0.0.1":
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                lan_ip = s.getsockname()[0]
            print(f"🌐 局域网模式：客户端访问 http://{lan_ip}:8000")
        except OSError:
            pass
    uvicorn.run(app, host=host, port=8000)


if __name__ == "__main__":
    main()
