# -*- coding: utf-8 -*-
"""
db.py — MusAgent SQLite 持久层（2026-08-06 新增）

把 orchestrator/app 的运行数据落库，替代"只能翻 decision_log.jsonl"的查询方式。
库文件默认在 outputs/musagent.db（可用 MUSAGENT_DB 环境变量覆盖）。

表结构对齐后端数据流（loop.py / ui/app.py）：
  sessions    一次"一句话需求"的完整会话（= outputs/sessions/<ts>/）
  drafts      大脑草稿 + 用户确认后的 prompt（决策点1）
  candidates  每次抽卡生成 + 结构指标 + 评审团判定（loop 的 round / app 的 candidate）
  deliveries  拍板交付：final.wav + 硬指标终检（决策点2/3）
  events      decision_log.jsonl 全量镜像（留痕纪律不进 SQL 列，原样存 payload）
  release_packs  FR8 物料包元数据

用法：
  from musagent.db import DB
  db = DB()                      # 打开/建库
  db.upsert_session(...)         # 各表都有 insert 辅助函数
  db.conn.execute("SELECT ...")  # 或直接 SQL
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = REPO / "outputs" / "musagent.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id            TEXT PRIMARY KEY,          -- 会话目录名，如 20260802-171352
    created_at    TEXT,                      -- ISO 时间
    need          TEXT NOT NULL,             -- 用户一句话需求
    grid          TEXT,                      -- 风格格：钢琴小品/律动电子/氛围/吉他摇滚/国风/NULL=自由
    loop_based    INTEGER,                   -- 大脑声明的 loop 乐种豁免标记（0/1）
    status        TEXT NOT NULL DEFAULT 'drafting',
                  -- drafting → drafted → generated → delivered / exhausted / failed
    dir           TEXT,                      -- 会话目录绝对路径
    manifest_path TEXT
);

CREATE TABLE IF NOT EXISTS drafts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id     TEXT NOT NULL REFERENCES sessions(id),
    created_at     TEXT,
    prompt_en      TEXT NOT NULL,            -- 大脑草拟的英文 prompt
    rationale      TEXT,                     -- 大脑理由（中文）
    expected_risk  TEXT,
    confirmed      INTEGER NOT NULL DEFAULT 0, -- 决策点1 用户是否确认
    confirmed_prompt TEXT                    -- 用户确认/手改后的最终 prompt
);

CREATE TABLE IF NOT EXISTS candidates (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id    TEXT NOT NULL REFERENCES sessions(id),
    round_no      INTEGER,                   -- loop 模式轮次；app 模式为 NULL
    seed          INTEGER NOT NULL,
    prompt        TEXT,                      -- 本抽实际使用的 prompt
    wav_path      TEXT,
    engine        TEXT,
    gen_seconds   REAL,
    -- 结构指标（tools.structure_metrics 口径）
    duration_sec  REAL,
    hard_cuts     INTEGER,
    max_z         REAL,
    periodic_cuts INTEGER,
    copy_pct      REAL,
    unique_ratio  REAL,
    -- 门槛判定（loop._passes_gates + 评审团强制线）
    gates_ok      INTEGER,
    gates_why     TEXT,
    jury_json     TEXT,                      -- ear_jury 原始读数（JSON）
    chosen        INTEGER NOT NULL DEFAULT 0, -- 决策点2 被拍板
    created_at    TEXT
);
CREATE INDEX IF NOT EXISTS idx_candidates_session ON candidates(session_id);
CREATE INDEX IF NOT EXISTS idx_candidates_copy_pct ON candidates(copy_pct);

CREATE TABLE IF NOT EXISTS deliveries (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id     TEXT NOT NULL REFERENCES sessions(id),
    chosen_round   INTEGER,
    chosen_seed    INTEGER,
    final_wav      TEXT,
    -- 硬指标终检（audio_probe 口径：-14±1 LUFS / true peak < -1 dBTP / 95s）
    loudness_lufs   REAL,
    true_peak_dbtp  REAL,
    duration_sec    REAL,
    duration_pass   INTEGER,
    peak_pass       INTEGER,
    loudness_pass   INTEGER,
    overall_pass    INTEGER,
    created_at      TEXT
);

CREATE TABLE IF NOT EXISTS events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    ts         TEXT,
    phase      TEXT NOT NULL,     -- intake/draft/revise/confirm_draft/candidate/round/review/accept/deliver/...
    payload    TEXT NOT NULL      -- 该行 JSONL 原文
);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id, phase);

CREATE TABLE IF NOT EXISTS release_packs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   TEXT NOT NULL REFERENCES sessions(id),
    title        TEXT,
    cover_status TEXT,
    pack_path    TEXT,
    created_at   TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class DB:
    """MusAgent SQLite 持久层。线程不安全（与 gradio 单线程用法一致）。"""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or os.environ.get("MUSAGENT_DB", DEFAULT_DB_PATH))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        # check_same_thread=False：FastAPI 任意线程池 worker 都可能用到这条连接（本地单用户，无并发写）
        # WAL + busy_timeout（2026-08-09 双审）：app(:7860) 与 admin(:8000) 双进程
        # 共写同一库，撞锁时 admin 端点不再直接 500；线程安全由 _lock 兜底
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA busy_timeout=5000")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        import threading
        self._lock = threading.RLock()

    # ---- 候选 ----

    def mark_chosen(self, session_id: str, seed: int):
        """决策点2 拍板：同会话旧 chosen 清零后置位（2026-08-09 前端复审：
        原 UI 裸 SQL 只置不清，重复拍板管理台看到多条 chosen=1）。"""
        with self._lock:
            self.conn.execute("UPDATE candidates SET chosen=0 WHERE session_id=?",
                              (session_id,))
            self.conn.execute(
                "UPDATE candidates SET chosen=1 WHERE session_id=? AND seed=?",
                (session_id, seed))
            self.conn.commit()

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    # ---- sessions ----

    def upsert_session(self, session_id: str, need: str, grid: str | None = None,
                       loop_based: bool | None = None, status: str = "drafting",
                       dir: str | None = None, created_at: str | None = None,
                       manifest_path: str | None = None):
        self.conn.execute(
            """INSERT INTO sessions (id, created_at, need, grid, loop_based, status, dir, manifest_path)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(id) DO UPDATE SET
                 need=excluded.need, grid=excluded.grid, loop_based=excluded.loop_based,
                 status=excluded.status, dir=excluded.dir, manifest_path=excluded.manifest_path""",
            (session_id, created_at or _now(), need, grid,
             _b(loop_based),
             status, dir, manifest_path))
        self.conn.commit()

    def set_status(self, session_id: str, status: str):
        self.conn.execute("UPDATE sessions SET status=? WHERE id=?",
                          (status, session_id))
        self.conn.commit()

    # ---- drafts ----

    def add_draft(self, session_id: str, prompt_en: str, rationale: str = "",
                  expected_risk: str = "", confirmed: bool = False,
                  confirmed_prompt: str | None = None) -> int:
        cur = self.conn.execute(
            """INSERT INTO drafts (session_id, created_at, prompt_en, rationale,
                                   expected_risk, confirmed, confirmed_prompt)
               VALUES (?,?,?,?,?,?,?)""",
            (session_id, _now(), prompt_en, rationale, expected_risk,
             int(confirmed), confirmed_prompt))
        self.conn.commit()
        return cur.lastrowid

    def confirm_draft(self, session_id: str, confirmed_prompt: str):
        self.conn.execute(
            """UPDATE drafts SET confirmed=1, confirmed_prompt=?
               WHERE id = (SELECT MAX(id) FROM drafts WHERE session_id=?)""",
            (confirmed_prompt, session_id))
        self.conn.commit()

    # ---- candidates ----

    def add_candidate(self, session_id: str, seed: int,
                      round_no: int | None = None, prompt: str | None = None,
                      wav_path: str | None = None, engine: str | None = None,
                      gen_seconds: float | None = None,
                      metrics: dict | None = None, jury: dict | None = None,
                      gates_ok: bool | None = None, gates_why: str | None = None,
                      chosen: bool = False, created_at: str | None = None) -> int:
        m = metrics or {}
        cur = self.conn.execute(
            """INSERT INTO candidates
               (session_id, round_no, seed, prompt, wav_path, engine, gen_seconds,
                duration_sec, hard_cuts, max_z, periodic_cuts, copy_pct, unique_ratio,
                gates_ok, gates_why, jury_json, chosen, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (session_id, round_no, seed, prompt, wav_path, engine, gen_seconds,
             m.get("duration_sec"), m.get("hard_cuts"), m.get("max_z"),
             None if m.get("periodic_cuts") is None else int(m["periodic_cuts"]),
             m.get("copy_pct"), m.get("unique_ratio"),
             None if gates_ok is None else int(gates_ok), gates_why,
             json.dumps(jury, ensure_ascii=False) if jury else None,
             int(chosen), created_at or _now()))
        self.conn.commit()
        return cur.lastrowid

    # ---- deliveries ----

    def add_delivery(self, session_id: str, final_wav: str,
                     chosen_round: int | None = None, chosen_seed: int | None = None,
                     probe: dict | None = None) -> int:
        p = probe or {}
        cur = self.conn.execute(
            """INSERT INTO deliveries
               (session_id, chosen_round, chosen_seed, final_wav,
                loudness_lufs, true_peak_dbtp, duration_sec,
                duration_pass, peak_pass, loudness_pass, overall_pass, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (session_id, chosen_round, chosen_seed, final_wav,
             p.get("loudness_lufs"), p.get("true_peak_dbtp"), p.get("duration_sec"),
             _b(p.get("duration_pass")), _b(p.get("peak_pass")),
             _b(p.get("loudness_pass")), _b(p.get("overall_pass")), _now()))
        self.conn.execute("UPDATE sessions SET status='delivered' WHERE id=?",
                          (session_id,))
        self.conn.commit()
        return cur.lastrowid

    # ---- events / release_packs ----

    def add_event(self, session_id: str, phase: str, payload: dict,
                  ts: str | None = None):
        self.conn.execute(
            "INSERT INTO events (session_id, ts, phase, payload) VALUES (?,?,?,?)",
            (session_id, ts or payload.get("ts") or _now(), phase,
             json.dumps(payload, ensure_ascii=False)))
        self.conn.commit()

    def add_release_pack(self, session_id: str, title: str,
                         cover_status: str, pack_path: str):
        self.conn.execute(
            """INSERT INTO release_packs (session_id, title, cover_status, pack_path, created_at)
               VALUES (?,?,?,?,?)""",
            (session_id, title, cover_status, pack_path, _now()))
        self.conn.commit()

    # ---- settings ----

    def get_setting(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM settings WHERE key=?",
                                (key,)).fetchone()
        return row["value"] if row else None

    def set_setting(self, key: str, value: str | None):
        if value is None:
            self.conn.execute("DELETE FROM settings WHERE key=?", (key,))
        else:
            self.conn.execute(
                "INSERT INTO settings (key, value) VALUES (?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value))
        self.conn.commit()

    # ---- 删除（管理台用） ----

    def delete_session(self, session_id: str):
        """级联删会话及全部子表行（events 留痕也一并删——删的是整个会话）。"""
        for t in ("drafts", "candidates", "deliveries", "events",
                  "release_packs", "sessions"):
            self.conn.execute(f"DELETE FROM {t} WHERE "
                              + ("id" if t == "sessions" else "session_id")
                              + "=?", (session_id,))
        self.conn.commit()

    def delete_row(self, table: str, row_id: int):
        """按自增 id 删子表单行（drafts/candidates/deliveries/release_packs）。"""
        assert table in ("drafts", "candidates", "deliveries", "release_packs")
        self.conn.execute(f"DELETE FROM {table} WHERE id=?", (row_id,))
        self.conn.commit()

    # ---- 常用查询 ----

    def session_summary(self) -> list[sqlite3.Row]:
        """每个会话一行：需求/风格格/状态/候选数/过门槛数/最新交付响度。"""
        return self.conn.execute(
            """SELECT s.id, s.need, s.grid, s.status,
                      (SELECT COUNT(*) FROM candidates c WHERE c.session_id = s.id) AS n_candidates,
                      (SELECT COUNT(*) FROM candidates c WHERE c.session_id = s.id AND c.gates_ok=1) AS n_pass,
                      d.chosen_seed, d.loudness_lufs, d.overall_pass
               FROM sessions s
               LEFT JOIN deliveries d ON d.id = (SELECT MAX(id) FROM deliveries WHERE session_id = s.id)
               ORDER BY s.id""").fetchall()


def _b(v):
    """宽松布尔归一 → 0/1/None。兼容 bool、0/1、"true"/"false" 字符串。"""
    if v is None:
        return None
    if isinstance(v, str):
        return int(v.strip().lower() in ("1", "true", "yes"))
    return int(bool(v))
