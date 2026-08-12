# -*- coding: utf-8 -*-
"""
release_pack.py — FR8 发布物料包（v1 release-pack 技能迁移 · 纯音乐适配版）

输入交互层会话目录（含 final_manifest.json + decision_log.jsonl），产出：
  release_pack.json（封面记录 + 元数据 + 三平台宣发文案）+ cover.png（若给源图）

v2 与 v1 差异：
  - 无 lyrics.json（纯音乐定死）：标题/简介/文案由大脑从需求+prompt+grid 创作，
    时长/响度等硬数字照抄 probe 实测值（LLM 不许编数字——双轨制防造假）
  - 封面同 v1 两后端设计：当前 --from-file（外部出图，本脚本裁方/缩放/校验），
    API 后端待接入（诚实口径：不假装能自己出图）

CLI：.venv/bin/python -m musagent.tools.release_pack outputs/sessions/<ts> [--cover-src raw.png]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ..orchestrator.brain import Brain

COVER_SIZE = 3000
COVER_MIN, COVER_MAX = 1400, 3000

# 风格格 → 封面风格锚点（v1 SKILL.md 映射的纯音乐版）
GRID_COVER_STYLE = {
    "钢琴小品": "soft impressionist oil painting, muted tones",
    "律动电子": "neon 3D render, retro-futuristic",
    "氛围": "dreamy minimal landscape photography, fog",
    "吉他摇滚": "vintage film photograph, grainy, high contrast",
    "国风": "traditional Chinese ink painting, negative space",
    "自由": "minimal abstract album art",
}

METADATA_SCHEMA = """{
  "title": "作品标题（中文，2-8字，具象意象优先，不堆砌形容词）",
  "artist": "MusAgent",
  "description": "40-120字：一句话点题（主题+风格）+一句场景/情绪+一句目标听众",
  "tags": ["5-8个：风格格中文名 + 风格相关1-2 + 情绪1-2 + 场景1-2"],
  "genre": "英文风格标签（如 piano_solo / city_pop / guofeng）"
}"""

COPY_SCHEMA = """{
  "short_video": "抖音/快手：钩子句（≤30字）+歌名引导+互动指令+3-5个hashtag，≤100字",
  "music_platform": "网易云/QQ音乐：走心简介，点风格与制作细节（可从生成prompt取乐器词翻中文），100-200字，无hashtag",
  "social_media": "微博/小红书/X：话题引入+创作小故事一句+试听引导+互动提问，≤200字"
}"""


def check_cover(path: Path) -> list[str]:
    """v1 check_cover 同款规则：正方形、边长∈[1400,3000]、可读。返回错误列表（空=过）。"""
    errs = []
    if not path.exists() or path.stat().st_size == 0:
        return ["文件不存在或为空"]
    try:
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
    except Exception as e:
        return [f"无法读取图片：{e}"]
    if w != h:
        errs.append(f"非正方形 {w}x{h}")
    if not COVER_MIN <= w <= COVER_MAX:
        errs.append(f"边长 {w}px 不在 [{COVER_MIN},{COVER_MAX}]")
    return errs


def make_cover(src: Path, out: Path, size: int = COVER_SIZE) -> Path:
    """外部源图 → 居中裁方 → 缩放 → PNG（v1 gen_cover --from-file 同款）。"""
    from PIL import Image
    with Image.open(src) as im:
        side = min(im.size)
        left, top = (im.width - side) // 2, (im.height - side) // 2
        im.crop((left, top, left + side, top + side)) \
          .resize((size, size), Image.LANCZOS).save(out, "PNG")
    errs = check_cover(out)
    if errs:
        out.unlink(missing_ok=True)
        raise RuntimeError(f"封面校验失败：{errs}")
    return out


def build(session_dir: str | Path, cover_src: str | Path | None = None,
          brain: Brain | None = None) -> dict:
    sdir = Path(session_dir)
    manifest = json.loads((sdir / "final_manifest.json").read_text(encoding="utf-8"))
    # 兼容自治 loop 会话（2026-08-09 后端复审 #4：loop manifest 无 prompt/session
    # 键，原硬索引 KeyError）——prompt 取最终轮的 attempts[-1]，session 用目录名
    need = manifest["need"]
    prompt = manifest.get("prompt") or manifest["attempts"][-1]["prompt"]
    grid = manifest.get("grid") or "自由"
    probe = manifest["probe"]
    brain = brain or Brain()

    # ① 封面描述（高自由度，LLM；尾缀 no text 为 v1 约定，check 强制）
    style_anchor = GRID_COVER_STYLE.get(grid, GRID_COVER_STYLE["自由"])
    cover_prompt = brain.think(
        "你是专辑封面美术指导。输出只许一行英文画面描述，≤80词。",
        f"为这首纯音乐写封面画面：需求「{need}」，风格格 {grid}，生成 prompt「{prompt}」。\n"
        "要求：1个具象核心画面（场景优先，禁止抽象情绪词堆砌）+ 光线/色调 + 主体 + "
        f"风格锚点 {style_anchor} + 构图词。尾缀固定：no text, no watermark")
    cover_prompt = cover_prompt.strip().strip('"')
    if "no text" not in cover_prompt:
        cover_prompt = cover_prompt.rstrip(". ") + ", no text, no watermark"

    # ② 封面图（低自由度：给源图才落盘，否则诚实记 null + 记录描述供外部出图）
    cover_path = None
    if cover_src:
        cover_path = str(make_cover(Path(cover_src), sdir / "cover.png"))

    # ③ 元数据（LLM 创作文字；硬数字照抄 probe 实测）
    meta = brain.think_json(
        "你是音乐发行编辑。输出只许一个 JSON 对象。",
        f"纯音乐作品：需求「{need}」，风格格 {grid}，生成 prompt「{prompt}」。\n"
        f"按此 schema 产出元数据：\n{METADATA_SCHEMA}")
    # 大脑输出无 schema 强校验，缺字段给兜底（2026-08-09 审查：原 meta['title']
    # 硬索引，LLM 返回合法但缺字段的 JSON 时 KeyError 崩在文案阶段）
    meta.setdefault("title", need[:12] or "未命名")
    meta.setdefault("artist", "MusAgent")
    meta.setdefault("description", f"{grid}纯音乐，{need[:40]}")
    meta.setdefault("tags", [grid])
    meta.setdefault("genre", "instrumental")
    meta.update({
        "duration_sec": probe.get("duration_sec"),
        "loudness_lufs": probe.get("loudness_lufs"),
        "language": "instrumental",
        "explicit": False,
    })

    # ④ 三平台文案（高自由度，LLM；纯音乐无歌词金句可引）
    copy = brain.think_json(
        "你是音乐宣发编辑。输出只许一个 JSON 对象。"
        "文案不出现“AI 生成”字样（平台限流）；不含任何 URL。",
        f"为纯音乐《{meta['title']}》写三平台宣发文案。\n"
        f"需求背景「{need}」，风格格 {grid}，简介「{meta['description']}」，"
        f"制作细节（可取材乐器词翻中文）：{prompt}\n"
        f"按此 schema 输出：\n{COPY_SCHEMA}")
    for k in ("short_video", "music_platform", "social_media"):
        copy.setdefault(k, "")

    pack = {
        "session": manifest.get("session") or sdir.name,
        "audio_path": str(sdir / "final.wav"),
        "cover": {"cover_prompt": cover_prompt, "cover_path": cover_path,
                  "width_px": COVER_SIZE if cover_path else None,
                  "height_px": COVER_SIZE if cover_path else None,
                  "status": "ready" if cover_path else "pending（描述已备，待外部出图后 --cover-src 补）"},
        "metadata": meta,
        "copy": copy,
    }
    (sdir / "release_pack.json").write_text(
        json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    return pack


def main():
    if len(sys.argv) < 2:
        print("用法: python -m musagent.tools.release_pack <session_dir> [--cover-src img]")
        return 2
    sdir = sys.argv[1]
    cover_src = None
    if "--cover-src" in sys.argv:
        cover_src = sys.argv[sys.argv.index("--cover-src") + 1]
    pack = build(sdir, cover_src)
    print(json.dumps({"release_pack": str(Path(sdir) / "release_pack.json"),
                      "cover_status": pack["cover"]["status"],
                      "title": pack["metadata"]["title"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
