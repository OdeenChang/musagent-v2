# -*- coding: utf-8 -*-
"""
admin_api.py — MusAgent 会话管理台后端（PRD: docs/prd-admin-console.md）

FastAPI 单文件。REST 六表 + 背景图设置 + 生产模式挂载 frontend/dist。
红线（留痕纪律）：candidates 指标列与 events 全表无修改端点。

启动：python musagent/admin_api.py  →  http://127.0.0.1:8000
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # 允许直接 python musagent/admin_api.py

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from musagent.db import DB

REPO = Path(__file__).resolve().parent.parent
DIST = REPO / "frontend" / "dist"
BG_DIR = REPO / "outputs" / "assets"
SESSIONS_DIR = REPO / "outputs" / "sessions"
BG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

app = FastAPI(title="MusAgent Admin Console")
_db: DB | None = None


def db() -> DB:
    global _db
    if _db is None:
        _db = DB()
        backfill_from_logs(_db)
    return _db


def backfill_from_logs(d: DB) -> int:
    """启动回填（2026-08-09 审查 P0 修复）：扫 outputs/sessions/*/decision_log.jsonl，
    把生成前台产生的会话/候选/交付/事件幂等补进 SQLite。
    幂等口径：sessions 按 id upsert（existed 只补 dir/manifest_path，不压人工修改）；
    events 以 (phase, ts, payload哈希) 去重（无 ts 事件也不会重复——后端复审 #5）；
    candidates 以 (session_id, seed) 去重；deliveries 以 (session_id, chosen_seed) 去重。
    单个会话解析失败打印跳过，不拖死整体（后端复审 #1）。"""
    if not SESSIONS_DIR.exists():
        return 0
    n_new = 0
    for sdir in sorted(SESSIONS_DIR.iterdir()):
        try:
            n_new += _backfill_one(d, sdir)
        except Exception as e:  # noqa: BLE001
            print(f"[admin_api] 回填跳过 {sdir.name}: {e}")
    if n_new:
        print(f"[admin_api] 回填 {n_new} 个历史会话（outputs/sessions → SQLite）")
    return n_new


def _backfill_one(d: DB, sdir: Path) -> int:
    import hashlib
    log_path = sdir / "decision_log.jsonl"
    if not sdir.is_dir() or not log_path.exists():
        return 0
    sid = sdir.name
    recs = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            recs.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    if not recs:
        return 0
    intake = next((r for r in recs if r.get("phase") == "intake"), {})
    draft = next((r for r in recs if r.get("phase") == "draft"), {})
    need = intake.get("need") or "(无 intake 记录)"
    existed = one(d.conn.execute("SELECT id, status FROM sessions WHERE id=?", (sid,)))
    if existed:
        # 只补事实列，不压管理台人工改的 need/grid/status（后端复审 #6）
        d.conn.execute(
            "UPDATE sessions SET dir=?, manifest_path=? WHERE id=?",
            (str(sdir),
             str(sdir / "final_manifest.json")
             if (sdir / "final_manifest.json").exists() else None, sid))
        d.conn.commit()
    else:
        d.upsert_session(sid, need=need, grid=draft.get("grid"),
                         loop_based=draft.get("loop_based"),
                         status=("delivered" if (sdir / "final_manifest.json").exists()
                                 else "generated"),
                         dir=str(sdir),
                         created_at=intake.get("ts") or sid,
                         manifest_path=str(sdir / "final_manifest.json")
                         if (sdir / "final_manifest.json").exists() else None)

    def _evkey(phase, payload):
        # 去重键的 ts 取 payload 自带的（缺省 None），不取列值——add_event 会给
        # 无 ts 事件补 _now()，用列值永远匹配不上（冒烟 [5/5] 实测抓获）
        blob = hashlib.md5(json.dumps(payload, ensure_ascii=False,
                                      sort_keys=True, default=str).encode()).hexdigest()
        return (phase, payload.get("ts") if isinstance(payload, dict) else None, blob)

    seen_ev = set()
    for r in d.conn.execute(
            "SELECT phase, payload FROM events WHERE session_id=?", (sid,)):
        try:
            seen_ev.add(_evkey(r["phase"], json.loads(r["payload"])))
        except (json.JSONDecodeError, TypeError):
            continue
    for r in recs:
        key = _evkey(r.get("phase", "?"), r)
        if key not in seen_ev:
            d.add_event(sid, r.get("phase", "?"), r)
            seen_ev.add(key)
    if draft.get("prompt_en") and not one(d.conn.execute(
            "SELECT 1 FROM drafts WHERE session_id=?", (sid,))):
        d.add_draft(sid, draft["prompt_en"],
                    rationale=draft.get("rationale", ""),
                    expected_risk=draft.get("expected_risk", ""))
    seen_seeds = {r["seed"] for r in d.conn.execute(
        "SELECT seed FROM candidates WHERE session_id=?", (sid,))}
    for r in recs:
        if r.get("phase") not in ("candidate", "round"):
            continue
        seed = r.get("seed")
        if seed is None or seed in seen_seeds:  # 缺 seed 的畸形事件跳过（#1）
            continue
        d.add_candidate(sid, seed=seed,
                        round_no=r.get("round"),
                        prompt=r.get("prompt"),
                        gen_seconds=r.get("gen_seconds"),
                        metrics=r.get("metrics"), jury=r.get("jury"),
                        gates_ok=r.get("gates_ok"),
                        gates_why=r.get("gates_why"),
                        created_at=r.get("ts"))
        seen_seeds.add(seed)
    seen_del = {r["chosen_seed"] for r in d.conn.execute(
        "SELECT chosen_seed FROM deliveries WHERE session_id=?", (sid,))}
    for r in recs:
        if r.get("phase") != "deliver":
            continue
        # 旧版 loop deliver 无 chosen_seed：按 chosen_round 找对应 round 事件还原（#2/#13）
        cseed = r.get("chosen_seed")
        if cseed is None and r.get("chosen_round") is not None:
            rd = next((x for x in recs if x.get("phase") == "round"
                       and x.get("round") == r["chosen_round"]), None)
            cseed = rd.get("seed") if rd else None
        if cseed is None:
            cseed = f"round{r.get('chosen_round')}"  # 兜底去重键，互不误并
        if cseed in seen_del:
            continue
        d.add_delivery(sid, r.get("final_wav") or str(sdir / "final.wav"),
                       chosen_round=r.get("chosen_round"),
                       chosen_seed=cseed if isinstance(cseed, int) else None,
                       probe=r.get("probe"))
        seen_del.add(cseed)
    return 0 if existed else 1


def rows(cur: sqlite3.Cursor) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def one(cur: sqlite3.Cursor) -> dict | None:
    r = cur.fetchone()
    return dict(r) if r else None


# ---------- 会话 ----------

class SessionIn(BaseModel):
    id: str | None = None
    need: str
    grid: str | None = None
    loop_based: bool | None = None


class SessionUp(BaseModel):
    need: str | None = None
    grid: str | None = None
    status: str | None = None
    loop_based: bool | None = None


@app.get("/api/sessions")
def list_sessions():
    # 交付取每个会话最新一条（MAX(d.id) 收敛一对多 JOIN，2026-08-09 审查修复：
    # 原 LEFT JOIN deliveries 在多交付时取任意行且重复计数候选）
    return rows(db().conn.execute(
        """SELECT s.id, s.created_at, s.need, s.grid, s.loop_based, s.status, s.dir,
                  (SELECT COUNT(*) FROM candidates c WHERE c.session_id = s.id) AS n_candidates,
                  (SELECT COUNT(*) FROM candidates c WHERE c.session_id = s.id AND c.gates_ok=1) AS n_pass,
                  d.chosen_seed, d.loudness_lufs, d.overall_pass
           FROM sessions s
           LEFT JOIN deliveries d ON d.id = (SELECT MAX(id) FROM deliveries WHERE session_id = s.id)
           ORDER BY s.id DESC"""))


@app.post("/api/sessions", status_code=201)
def create_session(body: SessionIn):
    sid = body.id or datetime.now().strftime("%Y%m%d-%H%M%S")
    if one(db().conn.execute("SELECT 1 FROM sessions WHERE id=?", (sid,))):
        raise HTTPException(409, f"会话 {sid} 已存在")
    db().upsert_session(sid, need=body.need, grid=body.grid,
                        loop_based=body.loop_based, status="drafting")
    return {"id": sid}


def _get_session_or_404(sid: str) -> dict:
    s = one(db().conn.execute("SELECT * FROM sessions WHERE id=?", (sid,)))
    if not s:
        raise HTTPException(404, f"会话 {sid} 不存在")
    return s


@app.get("/api/sessions/{sid}")
def session_detail(sid: str):
    s = _get_session_or_404(sid)
    c = db().conn
    return {
        "session": s,
        "drafts": rows(c.execute(
            "SELECT * FROM drafts WHERE session_id=? ORDER BY id", (sid,))),
        "candidates": rows(c.execute(
            "SELECT * FROM candidates WHERE session_id=? ORDER BY seed", (sid,))),
        "deliveries": rows(c.execute(
            "SELECT * FROM deliveries WHERE session_id=? ORDER BY id", (sid,))),
        "release_packs": rows(c.execute(
            "SELECT * FROM release_packs WHERE session_id=? ORDER BY id", (sid,))),
    }


@app.put("/api/sessions/{sid}")
def update_session(sid: str, body: SessionUp):
    _get_session_or_404(sid)
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "没有要改的字段")
    if "loop_based" in fields:
        fields["loop_based"] = int(fields["loop_based"])
    sql = ", ".join(f"{k}=?" for k in fields)
    db().conn.execute(f"UPDATE sessions SET {sql} WHERE id=?",
                      (*fields.values(), sid))
    db().conn.commit()
    return _get_session_or_404(sid)


@app.delete("/api/sessions/{sid}")
def delete_session(sid: str):
    _get_session_or_404(sid)
    db().delete_session(sid)
    return {"deleted": sid}


# ---------- 草稿 ----------

class DraftIn(BaseModel):
    prompt_en: str
    rationale: str = ""
    expected_risk: str = ""
    confirmed: bool = False
    confirmed_prompt: str | None = None


@app.post("/api/sessions/{sid}/drafts", status_code=201)
def add_draft(sid: str, body: DraftIn):
    _get_session_or_404(sid)
    did = db().add_draft(sid, prompt_en=body.prompt_en, rationale=body.rationale,
                         expected_risk=body.expected_risk, confirmed=body.confirmed,
                         confirmed_prompt=body.confirmed_prompt)
    return {"id": did}


@app.put("/api/drafts/{did}")
def update_draft(did: int, body: DraftIn):
    cur = db().conn.execute(
        """UPDATE drafts SET prompt_en=?, rationale=?, expected_risk=?,
                             confirmed=?, confirmed_prompt=? WHERE id=?""",
        (body.prompt_en, body.rationale, body.expected_risk,
         int(body.confirmed), body.confirmed_prompt, did))
    db().conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, f"草稿 {did} 不存在")
    return {"id": did}


@app.delete("/api/drafts/{did}")
def delete_draft(did: int):
    db().delete_row("drafts", did)
    return {"deleted": did}


# ---------- 候选（指标列红线：不可改） ----------

class CandidateUp(BaseModel):
    chosen: bool | None = None
    # gates_why 是判定留痕，与指标列同属红线（2026-08-09 审查：原可改，已移除）


@app.put("/api/candidates/{cid}")
def update_candidate(cid: int, body: CandidateUp):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(400, "没有要改的字段（指标列按留痕纪律不可改）")
    if "chosen" in fields:
        fields["chosen"] = int(fields["chosen"])
    sql = ", ".join(f"{k}=?" for k in fields)
    cur = db().conn.execute(f"UPDATE candidates SET {sql} WHERE id=?",
                            (*fields.values(), cid))
    db().conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, f"候选 {cid} 不存在")
    return {"id": cid}


@app.delete("/api/candidates/{cid}")
def delete_candidate(cid: int):
    db().delete_row("candidates", cid)
    return {"deleted": cid}


@app.get("/api/candidates")
def list_candidates(grid: str | None = None, gates_ok: bool | None = None):
    sql = """SELECT c.*, s.grid, s.need FROM candidates c
             JOIN sessions s ON s.id = c.session_id WHERE 1=1"""
    args: list = []
    if grid:
        sql += " AND s.grid=?"
        args.append(grid)
    if gates_ok is not None:
        sql += " AND c.gates_ok=?"
        args.append(int(gates_ok))
    sql += " ORDER BY c.session_id DESC, c.seed"
    return rows(db().conn.execute(sql, args))


# ---------- 交付 ----------

@app.delete("/api/deliveries/{did}")
def delete_delivery(did: int):
    db().delete_row("deliveries", did)
    return {"deleted": did}


# ---------- 留痕（只读） ----------

@app.get("/api/sessions/{sid}/events")
def list_events(sid: str):
    _get_session_or_404(sid)
    evs = rows(db().conn.execute(
        "SELECT id, ts, phase, payload FROM events WHERE session_id=? ORDER BY id",
        (sid,)))
    for e in evs:
        try:
            e["payload"] = json.loads(e["payload"])
        except (json.JSONDecodeError, TypeError):
            pass
    return evs


# ---------- 背景图设置 ----------

@app.post("/api/settings/background")
async def upload_background(file: UploadFile):
    ext = Path(file.filename or "bg.jpg").suffix.lower()
    if ext not in BG_EXTS:
        raise HTTPException(400, f"仅支持 {'/'.join(BG_EXTS)}")
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:  # 20MB 上限（前端复审 #11：原无限+整读内存）
        raise HTTPException(413, "图片超过 20MB 上限")
    BG_DIR.mkdir(parents=True, exist_ok=True)
    for old in BG_DIR.glob("bg.*"):
        if old.suffix.lower() in BG_EXTS:
            old.unlink()
    dest = BG_DIR / f"bg{ext}"
    dest.write_bytes(data)
    db().set_setting("background", dest.name)
    return {"background": dest.name}


@app.get("/api/settings/background")
def get_background():
    name = db().get_setting("background")
    if not name:
        raise HTTPException(404, "未设置背景图")
    path = BG_DIR / name
    if not path.exists():
        raise HTTPException(404, "背景图文件丢失")
    return FileResponse(path)


@app.delete("/api/settings/background")
def reset_background():
    name = db().get_setting("background")
    if name:
        p = BG_DIR / name
        if p.exists():
            p.unlink()
    db().set_setting("background", None)
    return {"background": None}


# ---------- 生产模式：前端构建产物 + SPA 深链接回退 ----------

if DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        # /api/* 拼错要 404 而不是回 index.html（前端复审 #8）；
        # resolve 后必须仍在 DIST 内（防 .. 路径穿越，后端复审 #11）
        if full_path.startswith("api/") or full_path.startswith("api\\"):
            raise HTTPException(404, "未知 API 路径")
        base = DIST.resolve()
        f = (DIST / full_path).resolve()
        if full_path and f.is_file() and f.is_relative_to(base):
            return FileResponse(f)
        return FileResponse(DIST / "index.html")


def main():
    import socket

    import uvicorn

    # 2026-08-10 自检 #2：管理台挪 8010——8000 是新网页主界面（web_api），
    # 同端口时先起者占坑、后到者提示误导，用户访问到错误服务
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        if s.connect_ex(("127.0.0.1", 8010)) == 0:
            print("=" * 56)
            print("  端口 8010 已被占用 —— 管理台很可能已经在运行")
            print("  请直接访问:  http://127.0.0.1:8010")
            print("  如需重启, 先到原终端 Ctrl+C 关闭旧实例再启动")
            print("=" * 56)
            sys.exit(0)
    uvicorn.run(app, host="127.0.0.1", port=8010)


if __name__ == "__main__":
    main()
