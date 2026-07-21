# -*- coding: utf-8 -*-
"""
gen_cover.py — 封面生成封装（release-pack 技能）

设计：脚本不内置任何图像模型密钥。两种后端：
  1) --from-file <image>：已有图片（由 A 机图像生成插件/第三方工具产出），
     本脚本负责缩放到目标尺寸、转 PNG、然后跑 check_cover 校验（当前默认）。
  2) 远程 API 后端：TODO（Wave 2 接入时实现 --backend api 并配置环境变量）。

用法：
  python gen_cover.py --prompt "<cover_prompt>" --out cover.png --size 3000 \
      --from-file raw_cover.png
退出码：0 = 产出且校验通过；1 = 校验失败；2 = 输入/环境问题。
"""
import argparse
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def main() -> int:
    ap = argparse.ArgumentParser(description="封面生成封装")
    ap.add_argument("--prompt", required=True, help="封面描述（记录用，校验含 no text 尾缀）")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--size", type=int, default=3000)
    ap.add_argument("--from-file", type=Path, help="已有图片路径（缩放后作为封面）")
    args = ap.parse_args()

    if "no text" not in args.prompt:
        print("ERROR: prompt 缺 \"no text\" 尾缀（SKILL.md 约定）", file=sys.stderr)
        return 2
    if not args.from_file:
        print("ERROR: 当前仅支持 --from-file 后端；API 后端待 Wave 2 接入", file=sys.stderr)
        return 2
    if not args.from_file.exists():
        print(f"ERROR: 源图不存在 {args.from_file}", file=sys.stderr)
        return 2

    try:
        from PIL import Image
        with Image.open(args.from_file) as im:
            side = min(im.size)
            left = (im.width - side) // 2
            top = (im.height - side) // 2
            im.crop((left, top, left + side, top + side)) \
              .resize((args.size, args.size), Image.LANCZOS) \
              .save(args.out, "PNG")
    except ImportError:
        print("ERROR: 缺依赖 Pillow", file=sys.stderr)
        return 2

    r = subprocess.run([sys.executable, str(SCRIPTS / "check_cover.py"), str(args.out)],
                       capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip(), flush=True)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
