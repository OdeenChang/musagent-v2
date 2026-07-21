# 中文通押韵部表（rhyme_groups）

> `scripts/rhyme_check.py` 内置分组的完整说明版。依据十三辙简化合并，韵母去声调后同组即通押。

| 辙口 | 韵母（pypinyin strict=False 写法） | 例字 |
|---|---|---|
| 发花 | a / ia / ua | 花、家、话 |
| 梭波 | e / o / uo | 歌、波、火 |
| 乜斜 | ie / üe(ve) | 夜、月 |
| 一七 | i / ü(v) / er / -i | 你、去、儿、子、知 |
| 姑苏 | u | 路、孤 |
| 怀来 | ai / uai | 海、外 |
| 灰堆 | ei / ui(uei) | 泪、回 |
| 遥条 | ao / iao | 桥、笑 |
| 油求 | ou / iu(iou) | 走、旧 |
| 言前 | an / ian / uan / üan(van) | 晚、天、远 |
| 人辰 | en / in / un(uen) / ün(vn) | 深、心、云 |
| 江阳 | ang / iang / uang | 唱、江、望 |
| 中东 | eng / ing / ueng / ong / iong | 风、星、空、勇 |

## 使用约定

- **一韵到底或 ABAB** 均可被脚本接受：相邻或隔行同组即计押韵行；
- guofeng 宽韵：ang/iang/uang（江阳）、ou/iu（油求）、en/in/un（人辰）、an/uan（言前）天然同组，符合 SKILL 的通押要求；
- 多音字取 pypinyin 默认音（strict=False 韵母），个别误标不影响整段比率；
- 纯音乐段（intro/outro/instrumental）与括号内的氛围提示行不计入总行数。
