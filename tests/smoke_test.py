# -*- coding: utf-8 -*-
"""
smoke_test.py — MusAgent 冒烟回归（2026-08-09 审查沉淀）

配方/阈值/门槛任何变更后跑一遍，防退步。零 GPU 依赖：
ffmpeg（PATH）+ librosa/pyloudnorm/soundfile 即可全项跑通。

用法：python tests/smoke_test.py
退出码：0 全过；1 有失败项。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = ""):
    print(f"  {'✅' if cond else '❌'} {name}" + (f" — {detail}" if detail else ""))
    if not cond:
        FAILED.append(name)


def t_db():
    print("[1/6] DB 持久层")
    from musagent.db import DB
    with tempfile.TemporaryDirectory() as td:
        db = DB(Path(td) / "t.db")
        db.upsert_session("s1", need="测试", grid="钢琴小品", status="drafting")
        db.add_draft("s1", "p", rationale="r")
        db.confirm_draft("s1", "p2")
        db.add_candidate("s1", 4201, metrics={"copy_pct": 0.04, "unique_ratio": 0.34},
                         gates_ok=True, gates_why="gates ok")
        db.add_candidate("s1", 4202, metrics={"copy_pct": 0.9}, gates_ok=False,
                         gates_why="copy_pct超标")
        db.add_delivery("s1", "/x/final.wav", chosen_seed=4201,
                        probe={"loudness_lufs": -14.1, "overall_pass": True})
        rows = db.session_summary()
        r = dict(rows[0])
        check("summary 聚合", r["n_candidates"] == 2 and r["n_pass"] == 1
              and r["chosen_seed"] == 4201 and r["status"] == "delivered", str(r))
        db.delete_session("s1")
        check("级联删除", db.session_summary() == [])
        db.close()


def _ffmpeg_available() -> bool:
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=10)
        return True
    except Exception:
        return False


def t_audio_chain():
    print("[2/6] 音频工具链（audio_probe → loudness_fix 闭环）")
    if not _ffmpeg_available():
        check("ffmpeg 在位", False, "PATH 无 ffmpeg，跳过（朋友机走 bat 注入）")
        return
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "src.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=95",
             "-af", "volume=0.3,aformat=channel_layouts=stereo",
             "-ar", "44100", str(src)], check=True, timeout=120)
        from musagent.orchestrator import tools
        probe = tools.audio_probe(src)
        check("probe 判不合格（-29 LUFS 应 fail）",
              probe["duration_pass"] and not probe["loudness_pass"]
              and not probe["overall_pass"], json.dumps(probe))
        fixed = Path(td) / "fixed.wav"
        tools.loudness_fix(src, fixed)
        probe2 = tools.audio_probe(fixed)
        check("loudness_fix 闭环后全过", bool(probe2["overall_pass"]),
              f"LUFS={probe2['loudness_lufs']} TP={probe2['true_peak_dbtp']}")


def t_gates():
    print("[3/6] 门槛接缝 evaluate_candidate（前后端共用口径）")
    if not _ffmpeg_available():
        check("ffmpeg 在位", False, "跳过")
        return
    try:
        import librosa  # noqa: F401
    except ImportError:
        check("librosa 在位", False, "跳过门槛用例")
        return
    from musagent.orchestrator.loop import evaluate_candidate
    with tempfile.TemporaryDirectory() as td:
        loop_wav = Path(td) / "loop.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=95",
             "-af", "volume=0.3,aformat=channel_layouts=stereo",
             str(loop_wav)], check=True, timeout=120)
        r1 = evaluate_candidate(loop_wav, grid="钢琴小品")
        check("机械重复拒收", not r1["gates_ok"] and "copy_pct" in r1["gates_why"],
              r1["gates_why"][:50])
        dead = Path(td) / "dead.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(loop_wav), "-af", "volume=0:enable='gte(t,89)'",
             str(dead)], check=True, timeout=120)
        r2 = evaluate_candidate(dead, grid="钢琴小品")
        check("尾部死寂全格拒收", not r2["gates_ok"] and "尾部死寂" in r2["gates_why"],
              r2["gates_why"][:60])
        r3 = evaluate_candidate(loop_wav, grid="律动电子")
        check("豁免格口径", r3["gates_ok"], r3["gates_why"][:50])


def t_tail_trim():
    """剪尾（ADR-0011）：尾寂锚点 → 缓冲截断 → 尾寂消除；残品下限拦截。"""
    print("[4/6] 尾寂剪尾（ADR-0011）")
    if not _ffmpeg_available():
        check("ffmpeg 在位", False, "跳过")
        return
    try:
        import librosa  # noqa: F401
        import soundfile as sf
    except ImportError:
        check("librosa/soundfile 在位", False, "跳过剪尾用例")
        return
    from musagent.orchestrator.loop import (
        TRIM_BUFFER_SEC, TRIM_MIN_SEC, evaluate_candidate)
    from musagent.tools.tail_trim import _UnderFloor, tail_trim
    with tempfile.TemporaryDirectory() as td:
        # 80s 音 + 15s 死寂 = 95s（复刻 2026-08-12 用户会话 seed 4200 形态）
        dead = Path(td) / "deadtail.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=95",
             "-af", "volume=0:enable='gte(t,80)',aformat=channel_layouts=stereo",
             str(dead)], check=True, timeout=120)
        r1 = evaluate_candidate(dead, grid="钢琴小品")
        ff = r1.get("fail_flags") or {}
        check("尾寂判出且锚点≈80s",
              bool(ff.get("tail_dead"))
              and ff.get("tail_gap_start") is not None
              and abs(ff["tail_gap_start"] - 80) < 3,
              f"tail_gap_start={ff.get('tail_gap_start')}")
        if ff.get("tail_gap_start") is None:
            return
        trimmed = Path(td) / "trimmed.wav"
        tail_trim(dead, trimmed, ff["tail_gap_start"])
        y, sr = sf.read(str(trimmed))
        d = len(y) / sr
        expect = ff["tail_gap_start"] - TRIM_BUFFER_SEC
        check("剪后时长=缝起点-缓冲", abs(d - expect) < 0.5,
              f"{d:.2f}s（期望≈{expect:.2f}s）")
        check("剪后时长 ≥ 75s 下限", d >= TRIM_MIN_SEC)
        r2 = evaluate_candidate(trimmed, grid="钢琴小品")
        check("剪后尾寂消除",
              not (r2.get("fail_flags") or {}).get("tail_dead"),
              r2["gates_why"][:60])
        # 残品下限：缝起点 50s → 剪完 47.5s < 75，不许剪（ADR-0011 残品不交付）
        try:
            tail_trim(dead, Path(td) / "t2.wav", 50.0)
            check("残品下限拦截", False, "未抛 _UnderFloor")
        except _UnderFloor as e:
            check("残品下限拦截", True, str(e))


def t_admin_api_import():
    print("[5/6] admin_api 可导入 + 回填函数在位")
    try:
        from musagent import admin_api
        check("admin_api 导入", True)
        check("backfill_from_logs 在位", hasattr(admin_api, "backfill_from_logs"))
    except Exception as e:  # noqa: BLE001
        check("admin_api 导入", False, str(e)[:200])


def t_backfill_robust():
    """畸形日志回填（双审复审 #1/#5/#20 固化）：缺 seed 候选、无 ts 事件、
    坏 JSON 行、旧 loop 无 chosen_seed 的 deliver——都不许崩，且重启幂等。"""
    print("[6/6] 回填鲁棒性（畸形日志夹具）")
    with tempfile.TemporaryDirectory() as td:
        sdir = Path(td) / "outputs" / "sessions" / "badcase-001"
        sdir.mkdir(parents=True)
        lines = [
            {"ts": "2026-08-01T10:00:00", "phase": "intake", "need": "畸形测试"},
            {"ts": "2026-08-01T10:00:01", "phase": "draft", "prompt_en": "p",
             "grid": "钢琴小品", "loop_based": "false"},
            "{坏JSON行",
            {"phase": "candidate", "gen_seconds": 15.0},  # 缺 seed
            {"phase": "candidate", "seed": 4201, "metrics": {"copy_pct": 0.04},
             "gates_ok": True, "gates_why": "gates ok"},  # 无 ts
            {"phase": "round", "round": 2, "seed": 4202,
             "metrics": {"copy_pct": 0.3}, "gates_ok": True},
            {"phase": "deliver", "chosen_round": 2,
             "final_wav": "/x/final.wav", "probe": {"loudness_lufs": -14.0}},
        ]
        (sdir / "decision_log.jsonl").write_text(
            "\n".join(l if isinstance(l, str) else json.dumps(l, ensure_ascii=False)
                      for l in lines), encoding="utf-8")
        (sdir / "final_manifest.json").write_text("{}", encoding="utf-8")
        os.environ["MUSAGENT_DB"] = str(Path(td) / "t.db")
        from musagent import admin_api
        from musagent.db import DB
        admin_api.SESSIONS_DIR = sdir.parent
        db = DB()
        try:
            admin_api.backfill_from_logs(db)
            s = db.conn.execute("SELECT * FROM sessions WHERE id='badcase-001'").fetchone()
            check("畸形日志不崩且会话入库", s is not None)
            cands = db.conn.execute(
                "SELECT seed FROM candidates WHERE session_id='badcase-001'").fetchall()
            check("缺 seed 候选跳过、正常候选入库",
                  sorted(r["seed"] for r in cands) == [4201, 4202],
                  str([r["seed"] for r in cands]))
            dels = db.conn.execute(
                "SELECT chosen_seed FROM deliveries WHERE session_id='badcase-001'").fetchall()
            check("旧 loop deliver 按 chosen_round 还原 seed",
                  [r["chosen_seed"] for r in dels] == [4202],
                  str([r["chosen_seed"] for r in dels]))
            n1 = db.conn.execute(
                "SELECT COUNT(*) c FROM events WHERE session_id='badcase-001'").fetchone()["c"]
            admin_api.backfill_from_logs(db)  # 重启再来一轮
            n2 = db.conn.execute(
                "SELECT COUNT(*) c FROM events WHERE session_id='badcase-001'").fetchone()["c"]
            check("无 ts 事件幂等（不重复插入）", n1 == n2, f"{n1} vs {n2}")
        finally:
            db.close()
            os.environ.pop("MUSAGENT_DB", None)


def main() -> int:
    print(f"MusAgent 冒烟回归 · {REPO}\n")
    t_db()
    t_audio_chain()
    t_gates()
    t_tail_trim()
    t_admin_api_import()
    t_backfill_robust()
    print()
    if FAILED:
        print(f"❌ {len(FAILED)} 项失败：{FAILED}")
        return 1
    print("✅ 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
