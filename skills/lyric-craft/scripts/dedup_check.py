# -*- coding: utf-8 -*-
"""
dedup_check.py — 歌词片段查重（lyric-craft 技能，对应评测 M4：查重，Wave 2 交付）

方法（SKILL.md 查重自检）：
- 将歌词与语料统一归一化（去标点/空白/段标，仅保留字母数字与汉字，小写）；
- 对每行歌词做 8 字滑窗 n-gram，与常见歌词语料（references/common_lyrics_corpus.txt）
  的全部 n-gram 集合比对；任一 n-gram 命中即视为复刻片段；
- dup_rate = 命中字符数（合并重叠区间）/ 归一化总字符数；阈值 ≤ 0.10（暂定，待 V2 全量校准）。

语料说明：内置语料为「方法验证级」小样本（60 条高传唱度片段），非全量曲库；
可用 --corpus 指定更大语料，扩展方式见语料文件头部注释。

用法：
  python dedup_check.py lyrics.json [--json] [--corpus 语料路径] [--n 8] [--threshold 0.10]
退出码：0 = dup_rate ≤ 阈值；1 = 超标；2 = 输入/语料错误。
"""
import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_N = 8
DEFAULT_THRESHOLD = 0.10  # 暂定阈值：小语料下 0 命中为常态，校准计划见 evaluation.md M4
DEFAULT_CORPUS = Path(__file__).resolve().parent.parent / "references" / "common_lyrics_corpus.txt"


def normalize(text: str) -> str:
    """去标点/空白，仅保留字母数字与汉字，统一小写。"""
    return "".join(ch for ch in text.lower() if ch.isalnum())


def parse_lines(lyrics: dict) -> list:
    """返回 [(section, line)]；优先 sections 字段，否则解析 lyrics_text 的 [段名] 标记。"""
    if lyrics.get("sections"):
        return [(s["name"], ln) for s in lyrics["sections"]
                for ln in s.get("lines", []) if ln.strip()]
    out, name = [], "untitled"
    for line in lyrics.get("lyrics_text", "").splitlines():
        line = line.strip()
        m = re.match(r"^\[(.+?)\]", line)
        if m:
            name = m.group(1).strip().lower()
            rest = line[m.end():].strip(" （）()")
            if rest:
                out.append((name, rest))
        elif line and not line.startswith("（"):
            out.append((name, line))
    return out


def load_corpus(path: Path, n: int) -> dict:
    """语料 -> {n-gram: 示例来源行}。行首 # 为注释，空行忽略。"""
    grams = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        s = normalize(raw)
        for i in range(len(s) - n + 1):
            grams.setdefault(s[i:i + n], raw)
    return grams


def check(lyrics: dict, corpus_grams: dict, n: int, threshold: float) -> dict:
    hits, total_chars, matched_chars = [], 0, 0
    for section, line in parse_lines(lyrics):
        s = normalize(line)
        total_chars += len(s)
        spans = [(i, i + n) for i in range(len(s) - n + 1)
                 if s[i:i + n] in corpus_grams]
        if not spans:
            continue
        # 合并重叠区间，避免重复计字符
        merged = []
        for lo, hi in sorted(spans):
            if merged and lo <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
            else:
                merged.append((lo, hi))
        matched_chars += sum(hi - lo for lo, hi in merged)
        for lo, hi in merged:
            frag = s[lo:hi]
            gram_hit = next(s[i:i + n] for i in range(lo, hi - n + 1)
                            if s[i:i + n] in corpus_grams)
            hits.append({"section": section, "line": line, "fragment": frag,
                         "corpus_source": corpus_grams[gram_hit]})
    rate = round(matched_chars / total_chars, 4) if total_chars else 0.0
    return {"dup_rate": rate, "matched_chars": matched_chars, "total_chars": total_chars,
            "n_gram": n, "threshold": threshold, "pass": rate <= threshold, "hits": hits}


def main() -> int:
    ap = argparse.ArgumentParser(description="歌词片段查重（对常见歌词语料做滑窗 n-gram 比对）")
    ap.add_argument("lyrics", help="lyrics.json 路径")
    ap.add_argument("--json", action="store_true", help="输出命中片段清单 JSON")
    ap.add_argument("--corpus", default=str(DEFAULT_CORPUS), help="语料路径（默认内置 references 语料）")
    ap.add_argument("--n", type=int, default=DEFAULT_N, help="滑窗 n-gram 长度，默认 8")
    ap.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD, help="dup_rate 合格线，默认 0.10")
    args = ap.parse_args()

    try:
        lyrics = json.load(open(args.lyrics, encoding="utf-8"))
        corpus_path = Path(args.corpus)
        if not corpus_path.is_file():
            raise FileNotFoundError(f"语料不存在：{corpus_path}")
        corpus_grams = load_corpus(corpus_path, args.n)
        if not corpus_grams:
            raise ValueError(f"语料为空或所有片段短于 {args.n} 字：{corpus_path}")
        result = check(lyrics, corpus_grams, args.n, args.threshold)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    else:
        print(f"dup_rate={result['dup_rate']} ({result['matched_chars']}/{result['total_chars']} 字符) "
              f"阈值≤{result['threshold']} → {'PASS' if result['pass'] else 'FAIL'}", flush=True)
        for h in result["hits"]:
            print(f"  ✗ [{h['section']}] 「{h['fragment']}」 ≈ 语料「{h['corpus_source']}」", flush=True)
        if not result["hits"]:
            print("  ✓ 无命中片段", flush=True)
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
