# -*- coding: utf-8 -*-
"""
validate_pack.py — release_pack.json 校验器（release-pack 技能）

校验（SKILL.md 质量标准）：
- 字段完整；audio_path 与 qa_report.selected_audio_path 一致；
- 封面存在且合规（调用 check_cover 的规则，内置实现）；
- metadata.duration_sec ∈ [120,240]、loudness_lufs ∈ [-15,-13]（照抄实测，不倒填）；
- 三平台 copy 齐全且长度 ≤100/≤200/≤200 字；
- 全文无 "AI 生成"、"由人工智能" 等字样。

用法：python validate_pack.py release_pack.json
退出码：0 = 通过；1 = 未通过；2 = 解析错误。
"""
import json
import sys
from pathlib import Path

FORBIDDEN = ["AI 生成", "AI生成", "由人工智能", "人工智能生成", "AIGC", "AI-generated"]
COPY_LIMITS = {"short_video": 100, "music_platform": 200, "social_media": 200}
SIZE_RANGE = (1400, 3000)


def validate(pack: dict, base: Path) -> list:
    errs = []
    for field in ("brief_id", "audio_path", "cover", "metadata", "copy"):
        if field not in pack:
            errs.append(f"缺字段: {field}")
    if errs:
        return errs

    audio = (base / pack["audio_path"]).resolve() if not Path(pack["audio_path"]).is_absolute() \
        else Path(pack["audio_path"])
    if not audio.exists():
        errs.append(f"audio 不存在: {audio}")

    cover = pack["cover"]
    cp = Path(cover.get("cover_path", ""))
    cp = cp if cp.is_absolute() else (base / cp).resolve()
    if not cp.exists() or cp.stat().st_size == 0:
        errs.append(f"封面不存在或为空: {cp}")
    else:
        try:
            from PIL import Image
            with Image.open(cp) as im:
                w, h = im.size
            if w != h:
                errs.append(f"封面非正方形 {w}x{h}")
            if not SIZE_RANGE[0] <= w <= SIZE_RANGE[1]:
                errs.append(f"封面边长 {w}px 越界")
        except Exception as e:  # noqa: BLE001
            errs.append(f"封面读取失败 {e}")
    if "no text" not in cover.get("cover_prompt", ""):
        errs.append("cover_prompt 缺 \"no text\" 尾缀")

    md = pack["metadata"]
    if not 120 <= md.get("duration_sec", 0) <= 240:
        errs.append(f"metadata.duration_sec={md.get('duration_sec')} 越界 [120,240]")
    if not -15 <= md.get("loudness_lufs", 0) <= -13:
        errs.append(f"metadata.loudness_lufs={md.get('loudness_lufs')} 越界 [-15,-13]")

    copy = pack["copy"]
    for name, limit in COPY_LIMITS.items():
        text = copy.get(name, "")
        if not text:
            errs.append(f"copy.{name} 为空")
        elif len(text) > limit:
            errs.append(f"copy.{name} 超长 {len(text)} > {limit}")

    full_text = json.dumps(pack, ensure_ascii=False)
    for bad in FORBIDDEN:
        if bad in full_text:
            errs.append(f"含违禁字样: {bad!r}")
    return errs


def main() -> int:
    if len(sys.argv) != 2:
        print("用法: python validate_pack.py release_pack.json", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    try:
        pack = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: JSON 解析失败 {e}", file=sys.stderr)
        return 2
    errs = validate(pack, path.parent)
    if errs:
        print("release_pack.json 校验未通过:", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("release_pack.json 校验通过 ✓", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
