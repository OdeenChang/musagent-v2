# V2 全量任务书（B 机 · 草案 2026-07-24）——M1 正式测量：20 条整曲端到端

> **状态：草案，三个前置输入未齐不生效**（见第〇节）。本草稿按最新实测数据预置命令、
> 分批与算力估算，前置条件满足后 A 机出正式版并随包附全部冻结输入。

## 〇、前置输入（草案冻结点，正式版逐项打勾）

1. **groove-lock 模式**：✅ 已定 **uniform**（2026-07-27 R4 人评不过回退，见 assets/track-ooden/t5-round4/human_review.md）；另：段计划版本待 R5 乐句网格实验结论（正式版时标注）；
2. **pop 包版本**：pop-probe 胜出版本固化进 `GENRE_PACKS["pop"]`（现版本在 M1-mini 两轮实测 1/4，不可带病上量）；
3. **M1-mini-v3 过门**：全 20 条 10s 复测 ≥60% 才排本任务（40–60% 继续修，<40% 回炉——如实升级）。

## 一、测量目标（对照 docs/evaluation.md）

- **M1 端到端成功率 ≥70%（≥14/20）**：无需人工干预，最终产出通过 **M2 硬指标**（时长 120–240s、-14±1 LUFS、peak <-1 dBTP）+ **M4 歌词质量**（押韵率 ≥60%、查重 PASS、主题一致性 LLM ≥4）；
- **M3 风格一致性**（过程指标，双口径记录）：CLAP vs style_prompt（agent 闭环原生口径）+ CLAP vs 测试集 clap_target（冻结口径，与 M1-mini 各轮可比）；
- 失败条目不删不瞒，逐条归因记录（评测纪律第 3 条）。

## 二、冻结输入（A 机随正式包提供，B 机不改一个字）

| 输入 | 内容 | 冻结依据 |
|---|---|---|
| testset-v1.json | 20 条 instruction + clap_target + seed | Wave 1 冻结 |
| seed 链 | 段 seed = item seed + 段序号（管线原生机制） | T5 同机制可复现 |
| **lyrics-frozen/** | 20 份歌词（每份 rhyme≥60% + dedup PASS 后冻结） | B 机无 LLM，歌词 A 机预写 |
| 编译器 | build_brief / build_style_prompt（pop 固化版） | pop-probe 选型留痕 |
| 命令模板 | 见第三节，GLMODE 已锁 uniform | R3/R4 验证过的三步模式 |

## 三、单条命令序列（item_id=N，已验证模式）

```bash
# ① 编译链（秒级）
python skills/music-brief/scripts/build_brief.py "<instruction>" --out item_N/brief.json
python skills/style-prompt/scripts/build_style_prompt.py item_N/brief.json lyrics-frozen/item_N.json --out item_N/style_prompt.json
#   style_prompt.json 的 params.seed 手工置为测试集 seed（4200+N）

# ② 整曲生成 + 拼接（≈50min/条，新速度）
python skills/style-prompt/scripts/run_fulltrack.py item_N/style_prompt.json \
  --brief item_N/brief.json --outdir item_N --target-sec 180 --groove-lock uniform
python skills/style-prompt/scripts/run_fulltrack.py item_N/style_prompt.json \
  --brief item_N/brief.json --outdir item_N --restitch-from item_N \
  --trim-silence --beat-align --groove-lock uniform

# ③ QA + M4（≈2min；run_qa 输入为拼接产物 full_track.wav，响度补救由 run_qa 自动产出 _loudfix）
python skills/track-qa/scripts/run_qa.py --candidates item_N/full_track.wav \
  --brief item_N/brief.json --style item_N/style_prompt.json --out item_N/qa_report.json
python skills/lyric-craft/scripts/rhyme_check.py lyrics-frozen/item_N.json
python skills/lyric-craft/scripts/dedup_check.py lyrics-frozen/item_N.json
python skills/track-qa/scripts/clap_score.py item_N/full_track_loudfix.wav --text "<clap_target>"
```

正式包附 `m1_fullrun.py` 编排脚本自动串以上步骤（断点续跑、逐条落盘、双口径汇总），手工序列仅作排障参考。

## 四、分批方案（断点续跑，批间 checkpoint 回传）

| 批 | 条目 | 新速度估算（165s/10s 实测） | 旧速度估算（554s/10s） |
|---|---|---|---|
| B1 | #1–5 | ≈4.5h | ≈14h |
| B2 | #6–10 | ≈4.5h | ≈14h |
| B3 | #11–15 | ≈4.5h | ≈14h |
| B4 | #16–20 | ≈4.5h | ≈14h |
| 合计 | 20 条 | **≈18h** | ≈56h |

- 速度以 v2 实测为准的假设待队友确认（log 无 CUDA 记录）；**B1 实跑后按实际耗时校准后续批排期**，不提前承诺；
- 每批跑完即回传该批 JSON+log（不等全量），A 机边跑边分析，发现系统性问题可提前叫停修；
- 失败重试：QA verdict=fail 的条目按 failure_attribution 走一轮修复重生成（track 级 max 2 轮），重试记录全留痕；重试计入该批时间外的追加队列。

## 五、回传什么（每批一包）

`outputs/v2-full/batchK/` 下全部 JSON + log：逐条 brief.json、style_prompt.json、stitch_report.json、qa_report.json、clap_target 复测结果、rhyme/dedup 报告、批次汇总 m1-full-results.json；**wav 不回传**（每条 ≈370MB 采样率 192k，本地留底，A 机抽查时单独要）。

## 六、诚实约定

1. 冻结输入（测试集/seed/歌词/编译器）运行期间一律不改；发现问题记录待 A 机决策；
2. QA fail / 生成报错 / 爆音条目**照实回传不重生**（编排脚本的正式重试轮除外，且重试前后版本都保留）；
3. 任何手工干预（跳段、改 prompt、重抽 seed）必须在 log 注明，否则该条按失败计；
4. 卡死超 60 分钟的段：Ctrl+C 记条目+段号，重跑续跑，log 注明。

## 七、跑完 A 机做什么

汇总 M1（≥14/20?）+ M2/M3/M4 全指标 → 按 evaluation.md 第 4 节模板出 Wave 2 正式成绩单 → 与 T3 基线、T2 对照组、M1-mini 各轮做完整对照 → 更新 README 与 evaluation.md → 决定 Wave 3 交互版排期。
