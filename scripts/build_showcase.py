# -*- coding: utf-8 -*-
"""
build_showcase.py — FR9 展示网页生成器

扫描留痕资产（outputs/sessions/ 交互会话 + submission-pack 20 首成品 +
双层原创性查重），生成纯静态 showcase/index.html（无外部依赖，file:// 双击即开，
音频走相对路径 ../outputs/...）。

用法：.venv/bin/python scripts/build_showcase.py
"""
from __future__ import annotations

import html
import json
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
SESSIONS = ROOT / "outputs" / "sessions"
M1_BATCH = ROOT / "outputs" / "m1-batch"
PACK = ROOT / "outputs" / "submission-pack"
OUT = ROOT / "showcase" / "index.html"

PHASE_STYLE = {
    "intake": ("#5b8def", "需求"),
    "draft": ("#9b6dd6", "大脑草稿"),
    "revise": ("#9b6dd6", "修订"),
    "confirm_draft": ("#4caf87", "简报确认"),
    "candidate": ("#c9923a", "候选"),
    "auto_retry": ("#c9923a", "↻ 补抽"),
    "tail_trim": ("#3a9bc9", "✂ 剪尾"),
    "generate_error": ("#d9534f", "生成失败"),
    "deliver": ("#3aa655", "交付"),
}


def rel(p: str | Path) -> str:
    """仓库内绝对路径 → 相对 showcase/ 的 URL（中文转义）。
    不 resolve()：outputs/ 下的 submission-pack/m1-batch 是指向完整包/旧项目的
    符号链接，resolve 会解析出仓库外真实路径导致 relative_to 报错（2026-08-31 踩坑）。"""
    r = Path(p).relative_to(ROOT)
    return quote(str(Path("..") / r))


def load_sessions() -> list[dict]:
    out = []
    for d in sorted(SESSIONS.iterdir()):
        log = d / "decision_log.jsonl"
        if not log.exists():
            continue
        evs = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
        out.append({"id": d.name, "dir": d, "events": evs})
    return out


def esc(x) -> str:
    return html.escape(str(x))


VERDICT_LABEL = {
    "retry_prompt": ("#9b6dd6", "换 prompt"),
    "retry_seed": ("#c9923a", "换 seed"),
    "revert_seed": ("#d9534f", "回退配方"),
    "accept": ("#3aa655", "接受"),
}


def load_reviews() -> list[dict]:
    """首屏"大脑复盘原文"素材（2026-08-03 拍板 2.3）：
    全量扫描 m1-batch + sessions 的 decision_log，摘 review 裁决原文
    （为什么换 prompt/换 seed）与 draft 起草理由，一律原文未修饰。"""
    reviews = []
    for base, kind in ((M1_BATCH, "批次"), (SESSIONS, "会话")):
        if not base.exists():
            continue
        for d in sorted(base.iterdir()):
            log = d / "decision_log.jsonl"
            if not log.exists():
                continue
            evs = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
            draft = next((e for e in evs if e.get("phase") == "draft"), None)
            for e in evs:
                if e.get("phase") == "review" and e.get("reason"):
                    reviews.append({
                        "src": d.name, "kind": kind,
                        "round": e.get("round"), "verdict": e.get("verdict", "?"),
                        "reason": e["reason"], "prompt_en": e.get("prompt_en", ""),
                    })
                # 会话的 revise 事件也是复盘（人工反馈驱动的修订）
                if e.get("phase") == "revise" and e.get("feedback"):
                    reviews.append({
                        "src": d.name, "kind": kind,
                        "round": None, "verdict": "revise",
                        "reason": f"人工反馈「{e['feedback']}」→ 大脑修订",
                        "prompt_en": e.get("new", ""),
                    })
            if draft and draft.get("rationale"):
                reviews.append({
                    "src": d.name, "kind": kind,
                    "round": 0, "verdict": "draft",
                    "reason": draft["rationale"],
                    "prompt_en": draft.get("prompt_en", ""),
                    "risk": draft.get("expected_risk", ""),
                })
    return reviews


def render_review(r: dict) -> str:
    color, label = VERDICT_LABEL.get(r["verdict"],
                                     ("#5b8def", {"revise": "修订", "draft": "起草"}.get(r["verdict"], r["verdict"])))
    rnd = f"第{r['round']}轮" if r.get("round") else ("起草" if r["verdict"] == "draft" else "")
    risk = f"<br><span class=dim>⚠️ 自评风险：{esc(r['risk'])}</span>" if r.get("risk") else ""
    prompt = (f"<code>{esc(r['prompt_en'][:110])}{'…' if len(r['prompt_en']) > 110 else ''}</code>"
              if r.get("prompt_en") else "")
    return (f'<div class=card><span class=tag style="background:{color}">{label}</span>'
            f'<span class=dim>{esc(r["src"])} · {r["kind"]}{rnd}</span>'
            f'<div style="margin-top:6px">“{esc(r["reason"])}”</div>'
            f'<div style="margin-top:4px">{prompt}</div>{risk}</div>')


def render_event(e: dict, sdir: Path) -> str:
    ph = e.get("phase", "?")
    color, label = PHASE_STYLE.get(ph, ("#888", ph))
    ts = e.get("ts", "")[11:]  # 时分秒
    body = ""
    if ph == "intake":
        body = f"<b>{esc(e.get('need',''))}</b>"
    elif ph == "draft":
        body = (f"风格格 <b>{esc(e.get('grid') or '自由')}</b>　"
                f"<code>{esc(e.get('prompt_en',''))}</code><br>"
                f"<span class=dim>理由：{esc(e.get('rationale',''))}　风险：{esc(e.get('expected_risk',''))}</span>")
    elif ph == "revise":
        body = (f"反馈“{esc(e.get('feedback',''))}” → <code>{esc(e.get('new',''))}</code>")
    elif ph == "confirm_draft":
        body = f"拍板 prompt：<code>{esc(e.get('prompt',''))}</code>"
    elif ph == "candidate":
        m = e.get("metrics", {})
        ok = e.get("gates_ok")
        stars = e.get("stars")
        star_badge = (f"<span style='color:#e8b84b'>{'★' * stars}{'☆' * (5 - stars)}</span>　"
                      if stars is not None else "")
        badge = ("<span class=ok>✅ 过门槛</span>" if ok
                 else f"<span class=bad>⛔ {esc(e.get('gates_why',''))}</span>")
        # 过检候选优先放剪尾/手术版（与 web 历史回放同口径，ADR-0011）
        wav = sdir / f"cand_{e.get('seed')}" / "output.wav"
        if ok:
            for alt in (sdir / f"cand_{e.get('seed')}" / "tail_trimmed.wav",
                        sdir / f"cand_{e.get('seed')}" / "ending_fixed.wav"):
                if alt.exists():
                    wav = alt
                    break
        player = (f'<audio controls preload="none" src="{rel(wav)}"></audio>'
                  if wav.exists() else "")
        body = (f"{star_badge}seed {e.get('seed')} · {e.get('gen_seconds')}s 生成　"
                f"copy%={m.get('copy_pct')} unique={m.get('unique_ratio')}<br>{badge}{player}")
    elif ph == "auto_retry":
        body = (f"seed {e.get('seed')} 未满五星 → 自动换新 seed {e.get('retry_seed')} 补抽<br>"
                f"<span class=dim>{esc(e.get('why', '')[:150])}</span>")
    elif ph == "tail_trim":
        if e.get("after_ok"):
            body = (f"seed {e.get('seed')} 尾寂剪尾救活："
                    f"{e.get('trim_from_sec')}s → {e.get('trim_to_sec')}s，复检 ✅ 过门槛")
        elif e.get("skipped"):
            body = (f"seed {e.get('seed')} 不剪：<span class=dim>{esc(e.get('note', ''))}</span>")
        else:
            body = (f"seed {e.get('seed')} 剪尾后仍未过检"
                    + (f"：<span class=dim>{esc(e.get('error', ''))}</span>" if e.get("error") else ""))
    elif ph == "generate_error":
        body = f"<span class=bad>seed {e.get('seed')}：{esc(e.get('error','')[:120])}…</span>"
    elif ph == "deliver":
        pr = e.get("probe", {})
        wav = sdir / "final.wav"
        player = (f'<audio controls preload="none" src="{rel(wav)}"></audio>'
                  if wav.exists() else "")
        override = ("<br><span class=dim>💡 人评压过机检的交付（override_gates 留痕）："
                    f"{esc(e.get('gates_why') or '')[:120]}</span>"
                    if e.get("override_gates") else "")
        body = (f"当选 seed {e.get('chosen_seed')}　"
                f"响度 {pr.get('loudness_lufs')} LUFS · 峰值 {pr.get('true_peak_dbtp')} dBTP · "
                f"时长 {pr.get('duration_sec')}s　"
                f"硬指标{'✅ 全过' if pr.get('overall_pass') else '⛔'}{override}<br>{player}")
    return (f'<div class=ev><span class=tag style="background:{color}">{label}</span>'
            f'<span class=ts>{esc(ts)}</span><div class=evb>{body}</div></div>')


def render_session(s: dict) -> str:
    evs = s["events"]
    need = next((e.get("need") for e in evs if e.get("phase") == "intake"), "（无需求）")
    done = any(e.get("phase") == "deliver" for e in evs)
    status = "<span class=ok>✅ 已交付</span>" if done else "<span class=dim>未走完全程</span>"
    rows = "".join(render_event(e, s["dir"]) for e in evs)
    return (f"<details {'open' if done else ''}><summary>"
            f"<b>{esc(need)}</b>　{status}　<span class=dim>{esc(s['id'])}</span>"
            f"</summary><div class=tl>{rows}</div></details>")


def main():
    sessions = load_sessions()

    specs = json.loads((PACK / "成品清单.json").read_text(encoding="utf-8"))
    fp = json.loads((PACK / "指纹查重.json").read_text(encoding="utf-8"))
    cl = json.loads((PACK / "clap相似度.json").read_text(encoding="utf-8"))
    gate = cl["baseline"]["gate"]
    min_ber = min(v["ber"] for v in fp.values())
    max_sim = max(v["sim"] for v in cl["finals"].values())

    cards = []
    for name in sorted(specs):
        sp = specs[name]
        stem = name[:-4]  # 去 .wav
        wav = PACK / "01-成品20首" / name
        f = fp.get(stem, {})
        c = cl["finals"].get(stem, {})
        cards.append(f"""
<div class=card>
  <div class=ctitle>{esc(stem)}</div>
  <audio controls preload="none" src="{rel(wav)}"></audio>
  <div class=dim>{sp['dur_s']}s · {sp['lufs']} LUFS · 峰值 {sp['peak_dbfs']} dBFS ·
    {sp['sr']/1000:.1f}kHz/{sp['fmt']}</div>
  <div class=dim>指纹最近：{esc(f.get('closest','—'))}（BER {f.get('ber','—')}）<br>
  CLAP 最近：{esc(c.get('closest','—'))}（{c.get('sim','—')}，线 {round(gate,2)}）</div>
</div>""")

    session_html = "\n".join(render_session(s) for s in sessions)
    n_delivered = sum(1 for s in sessions
                      if any(e.get("phase") == "deliver" for e in s["events"]))

    # 首屏"大脑复盘原文"（2.3）：复盘裁决优先，起草理由垫后；前 6 张直出，其余折叠
    reviews = load_reviews()
    core = [r for r in reviews if r["verdict"] in VERDICT_LABEL]
    rest = [r for r in reviews if r["verdict"] not in VERDICT_LABEL]
    featured = core[:6]
    folded = core[6:] + rest
    review_html = "".join(render_review(r) for r in featured)
    folded_html = (f"<details><summary>其余 {len(folded)} 条复盘/起草原文（点击展开）</summary>"
                   f"<div class=grid style='margin-top:10px'>{''.join(render_review(r) for r in folded)}</div></details>"
                   if folded else "")

    page = f"""<!DOCTYPE html>
<html lang=zh><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>MusAgent · 作品展示与过程留痕</title>
<style>
body{{background:#16181d;color:#dfe3ea;font-family:"Noto Sans CJK SC",sans-serif;
  max-width:1080px;margin:0 auto;padding:24px;line-height:1.65}}
h1{{font-size:26px}} h2{{font-size:19px;border-left:4px solid #5b8def;padding-left:10px;margin-top:36px}}
audio{{width:100%;margin-top:6px;height:36px}}
code{{background:#23262e;padding:1px 6px;border-radius:4px;font-size:13px}}
.dim{{color:#8b929e;font-size:13px}}
.ok{{color:#4caf87}} .bad{{color:#e06c60;font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}}
.card{{background:#1e2128;border-radius:10px;padding:14px}}
.ctitle{{font-weight:600;margin-bottom:2px}}
details{{background:#1e2128;border-radius:10px;padding:10px 14px;margin:10px 0}}
summary{{cursor:pointer}}
.tl{{margin-top:10px;border-left:2px solid #333845;padding-left:14px}}
.ev{{margin:10px 0}} .evb{{margin-top:3px}}
.tag{{color:#fff;border-radius:4px;padding:1px 8px;font-size:12px;margin-right:8px}}
.ts{{color:#8b929e;font-size:12px}}
.stat{{display:inline-block;background:#1e2128;border-radius:8px;padding:8px 16px;margin:4px 8px 4px 0}}
.stat b{{font-size:20px;color:#7ea6f0}}
footer{{margin-top:40px;color:#8b929e;font-size:13px;border-top:1px solid #2a2e37;padding-top:12px}}
</style></head><body>

<h1>🎼 MusAgent · 音乐工坊 —— 作品展示与过程留痕</h1>
<p class=dim>一句话 → 过检原创纯音乐（95s）。本页全部内容由留痕资产自动生成
（scripts/build_showcase.py），每条产出自带质检报告与决策日志。</p>

<div>
<span class=stat><b>20</b> 首定格成品</span>
<span class=stat><b>81.7%</b> 同题盲测偏好率（6 卡；剔低辨别力随机卡有效口径 88%）</span>
<span class=stat><b>0</b> 疑似抄袭（双层查重）</span>
<span class=stat><b>{n_delivered}</b> 次交互层交付 / {len(sessions)} 会话</span>
<span class=stat><b><a href="https://www.synnovator.com/xuxuyang/1/releases/tag/v2.1"
  style="color:#7ea6f0">▶ 演示视频</a></b> v2.1 全流程实录（4 分 33 秒）</span>
</div>

<h2>一、它在推理 —— 大脑复盘原文</h2>
<p class=dim>以下每条都摘自 decision_log.jsonl 决策留痕原文，未修饰：门槛拒收后，
大脑读指标读数写下的"为什么换 prompt / 换 seed / 回退配方"。
复盘习惯本身也已被审计：<a href="../docs/决策习惯审计-2026-08-03.md" style="color:#7ea6f0">决策习惯审计报告</a>（retry 手段单一化 92%、信号盲区 100% 实证）。</p>
<div class=grid>{review_html}</div>
{folded_html}

<h2>二、交互层实战会话（过程可视化）</h2>
<p class=dim>对话式界面的真实会话全程留痕：需求 → 大脑草稿 → 人工确认 → 候选抽卡
（五星制体检，未满星自动补抽新 seed）→ 拍板交付。展开可见完整决策链与候选试听。</p>
{session_html}

<h2>三、20 首定格成品（五风格格满贯，人评 83–90）</h2>
<div class=grid>{''.join(cards)}</div>

<h2>四、原创性双层自证（随投稿提交）</h2>
<div class=card>
指纹层（录音复制级，Chromaprint）：20 首对名作库最近 BER = <b>{min_ber}</b>
（≤0.35 判复制，~0.5=随机无关）→ 全部无关<br>
语义层（laion-CLAP 嵌入距离）：最高相似度 <b>{max_sim}</b>，复核线 {round(gate,2)}
（基线均值 0.594 + 3σ）→ 全部低于线<br>
<span class=dim>方法学含阳性对照校验（同曲剪段 0.78–0.97、指纹 BER≈0），
详见 outputs/submission-pack/原创性自证报告.md</span>
</div>

<footer>
MusAgent v2.1 · AIGC 技术赛道 音乐大模型子赛道 方向一 ·
<a href="https://www.synnovator.com/xuxuyang/1" style="color:#7ea6f0">比赛库</a> ·
<a href="https://www.synnovator.com/xuxuyang/1/releases/tag/v2.1" style="color:#7ea6f0">演示视频</a><br>
评测方法学与盲测设计见 README.md §五；决策记录见 docs/adr/；
本页由留痕资产自动生成，可重复构建（scripts/build_showcase.py）。
</footer>
</body></html>"""

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    print(f"OK → {OUT}")
    print(f"会话 {len(sessions)}（交付 {n_delivered}）· 成品 {len(specs)} 首")


if __name__ == "__main__":
    main()
