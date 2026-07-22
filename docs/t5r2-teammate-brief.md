# T5 Round 2 任务书 · 致 B 机队友（及其 AI）

> 任务：用强化后的 v2 提示词重跑《午夜关东煮》整曲 + QA 闭环 round 2，回传产物。
> 前置：你已完成 T5 R1（环境、模型权重、CLAP 权重全部就绪）。权限约定不变：产出经 QQ 发 xuxuyang，A 机入库。

---

## 0. 背景一句话

R1 整曲 CLAP 0.2441，距校准线 0.29 差 0.046，归因 prompt_weak。A 机已按归因产出 `style_prompt_v2.json`（核心 funk tag 强化、删人声干扰 tag；**seed 不变**，与 R1 是唯一变量对照实验）。R2 全程约 1.5–2 小时，步骤与 R1 几乎相同，只有三处差异（**下文加粗处**）。

## 1. 与 R1 的三处差异（先读）

1. **输入换成 `assets/track-ooden/style_prompt_v2.json`**（v1 文件保留不动，是对照组）；
2. **输出目录换成 `outputs/brief-20260721-oden-r2`**——不要覆盖 R1 的 `outputs/brief-20260721-oden`，评审要对照两轮；
3. **QA 命令加 `--prior`** 指向 R1 报告，让 round 编号正确记为 2。

## 2. 执行步骤

**Step 0 · 同步（3 分钟）**
```powershell
git pull   # 到最新 main（含 style_prompt_v2.json 与新版 pack_t5.py）；失败就向 xuxuyang 要 zip
```
- ✅ 检查点：`assets/track-ooden/style_prompt_v2.json` 存在；`assets/track-ooden/pack_t5.py` 内能搜到 `_loudfix`。
- ⚠️ 不要改任何 JSON，尤其 seed（v2 与 R1 同 seed 是对照设计）。

**Step 1 · 段计划冒烟（2 分钟）**
```powershell
python skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt_v2.json --brief assets/track-ooden/brief.json --plan-only
```
- ✅ 检查点：8 段、`est_total_sec ≈ 179.9`；每段 prompt 以 `japanese city pop, 80s funk, funky slap bass groove, ...` 开头。

**Step 2 · 整曲生成（约 80 分钟挂机）**
```powershell
python -u skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt_v2.json --brief assets/track-ooden/brief.json --outdir outputs/brief-20260721-oden-r2 --target-sec 180
```
- ✅ 检查点同 R1：8 个 seg wav + full_track.wav + stitch_report.json，复检 duration_pass=True。

**Step 3 · QA 闭环 round 2（约 15 分钟）**
```powershell
python -u skills/track-qa/scripts/run_qa.py --candidates outputs/brief-20260721-oden-r2/full_track.wav --brief assets/track-ooden/brief.json --style assets/track-ooden/style_prompt_v2.json --lyrics assets/track-ooden/lyrics.json --prior outputs/brief-20260721-oden/qa_report.json --out outputs/brief-20260721-oden-r2/qa_report.json
```
- ✅ 检查点：`qa_report.json` 里 `"round": 2`；`clap_style_score` 与 R1 的 0.2441 比较并记入日志；
- 退出码 1 仍不是崩溃；若 verdict=pass（CLAP ≥ 0.29）循环即收敛，如实回传。

**Step 4 · 一键打包回传**
```powershell
python assets/track-ooden/pack_t5.py --outdir outputs/brief-20260721-oden-r2 --segments
```
- 新版脚本会自动带上 `full_track_loudfix.wav`（QA 实际打分候选）；
- 把 `t5_handoff_时间戳.zip` 发给 xuxuyang，**并注明这是 R2**（A 机按轮次归档）。

## 3. 时间预算与已知问题

与 R1 完全相同：Step 0–1 约 5 分钟、Step 2 约 80 分钟（首段 warmup 已含）、Step 3 约 15 分钟、Step 4 约 2 分钟。T1–T3 踩坑清单（warmup / GBK / numpy==2.3.5 / 休眠 / `python -u` / 内存 8GB / HF symlink）继续有效，见 `docs/t5-teammate-brief.md` 第 5 节。

## 4. 纪律（与 R1 相同）

不改输入、不改 seed、失败不重跑挑选；R2 若仍 fail，归因报告本身就是下一轮输入，如实回传即可。
