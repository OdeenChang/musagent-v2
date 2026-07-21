# -*- coding: utf-8 -*-
"""
check_cover.py — 封面合规校验（release-pack 技能）

规则（SKILL.md）：正方形、边长 ∈ [1400, 3000]px、文件存在且非空。

用法：python check_cover.py cover.png
退出码：0 = 通过；1 = 不合规；2 = 文件问题。
"""
import sys
from pathlib import Path

SIZE_RANGE = (1400, 3000)


def main() -> int:
    if len(sys.argv) != 2:
        print("用法: python check_cover.py <cover.png>", file=sys.stderr)
        return 2
    p = Path(sys.argv[1])
    if not p.exists() or p.stat().st_size == 0:
        print(f"ERROR: 文件不存在或为空 {p}", file=sys.stderr)
        return 2
    try:
        from PIL import Image
        with Image.open(p) as im:
            w, h = im.size
    except ImportError:
        print("ERROR: 缺依赖 Pillow（pip install pillow）", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: 无法读取图片 {e}", file=sys.stderr)
        return 2

    errs = []
    if w != h:
        errs.append(f"非正方形 {w}x{h}")
    if not SIZE_RANGE[0] <= w <= SIZE_RANGE[1]:
        errs.append(f"边长 {w}px 不在 [{SIZE_RANGE[0]}, {SIZE_RANGE[1]}]")
    if errs:
        print("封面不合规:", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"封面合规 ✓ {w}x{h}px", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
