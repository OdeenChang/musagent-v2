# T6 任务书 · 致 B 机队友（及其 AI）

> 任务：旋律接力实验——用 `--melody-chain` 新模式重跑《午夜关东煮》整曲，验证"断点割裂"的修复效果，回传产物。
> 前置：你已完成 T5 R1（R2 可能在进行中；T6 与 R2 不冲突，产物目录不同）。权限约定不变：产出经 QQ 发 xuxuyang。

---

## 0. 背景一句话

R1 人评确认断点割裂主因是"各段独立生成、音乐内容不连续"。`run_fulltrack.py` 新增 **--melody-chain 旋律接力模式**：换 musicgen-melody 模型，每段生成时把**前一段末尾 8 秒音频**作为旋律条件，让和声/旋律轮廓跨段延续。T6 是引擎杠杆实验（R2 是提示词杠杆，两轮数据拼成对照链）。

## 1. 输入（全部在仓库，git pull 到最新 main）

| 文件 | 作用 |
|---|---|
| `assets/track-ooden/style_prompt_v2.json` | 提示词（与 R2 相同，隔离引擎变量；若 A 机根据 R2 结果另发指示，以新指示为准） |
| `assets/track-ooden/brief.json` / `lyrics.json` | 创作简报与歌词（不动） |
| `assets/track-ooden/t6_chain_smoke.py` | 接力链路冒烟（**Step 1 必跑**） |
| `skills/style-prompt/scripts/run_fulltrack.py` | 已含 `--melody-chain` 模式 |

⚠️ **新模型下载**：`facebook/musicgen-melody` 首次运行下载约 6GB，预留磁盘与时间（与 musicgen-medium 同缓存目录，不重复占 medium 的空间）。

## 2. 执行步骤

**Step 0 · 同步（3 分钟）**
```powershell
git pull   # 含 --melody-chain 版 run_fulltrack.py 与 t6_chain_smoke.py
```
- ✅ 检查点：`python -c "from transformers import MusicgenMelodyForConditionalGeneration; print('ok')"` 不报错。

**Step 1 · 接力链路冒烟（约 5 分钟 + 首次下载，必跑）**
```powershell
cd assets\track-ooden
python -u t6_chain_smoke.py
```
- ✅ 检查点：出现 `[smoke] PASS：两条路径均通`，目录下有两个 4s wav；
- ❌ 若报错：**不要开跑整曲**，把终端完整输出发回 A 机（API 路径问题 A 机修）。

**Step 2 · 整曲旋律接力生成（约 80–95 分钟挂机）**
```powershell
cd 仓库根目录
python -u skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt_v2.json --brief assets/track-ooden/brief.json --outdir outputs/brief-20260721-oden-t6-chain --target-sec 180 --melody-chain
```
- 段 0 纯文本生成，段 1–7 终端会带"（接力条件）"标记；首段 warmup 依旧属正常；
- ✅ 检查点：`outputs/brief-20260721-oden-t6-chain/` 下 8 个 seg wav + full_track.wav + stitch_report.json，报告里 `"mode": "melody_chain"`。

**Step 3 · QA 闭环（约 15 分钟）**
```powershell
python -u skills/track-qa/scripts/run_qa.py --candidates outputs/brief-20260721-oden-t6-chain/full_track.wav --brief assets/track-ooden/brief.json --style assets/track-ooden/style_prompt_v2.json --lyrics assets/track-ooden/lyrics.json --prior <上一步报告> --out outputs/brief-20260721-oden-t6-chain/qa_report.json
```
- `<上一步报告>`：若 `outputs/brief-20260721-oden-r2/qa_report.json` 存在就用它，否则用 `outputs/brief-20260721-oden/qa_report.json`（保证 round 编号连续记账）；
- 退出码 1 不是崩溃，verdict 如实回传。

**Step 4 · 一键打包回传**
```powershell
python assets/track-ooden/pack_t5.py --outdir outputs/brief-20260721-oden-t6-chain --segments
```
- 把 zip 发给 xuxuyang，**注明是 T6 接力版**（A 机按轮次归档）。

## 3. A 机回传后做什么（你知道即可）

对照三份 stitch/qa 报告：R1（独立+v1 提示词）/ R2（独立+v2）/ T6（接力+v2）——引擎杠杆与提示词杠杆各自归因；断点客观脚本会再跑一遍对照接缝数据，人评由用户试听确认。

## 4. 时间预算与已知问题

| 环节 | 预计耗时 |
|---|---|
| Step 0–1（含首次模型下载） | 10–40 分钟（视网速） |
| Step 2 生成 | ~80–95 分钟（接力条件略慢于独立模式） |
| Step 3 QA | ~15 分钟 |
| Step 4 打包 | 2 分钟 |

T1–T3 踩坑清单全部继续有效（见 `docs/t5-teammate-brief.md` 第 5 节）。新增：

1. **接力条件含鼓/贝斯**：官方提示低频条件会略降生成质量（Demucs 分离暂未引入，是后续杠杆）——若整曲明显劣于 R2，如实记录即是有价值数据；
2. **冒烟必须先跑**：melody 模型的 API 路径与 medium 不同，Step 1 五分钟排除，不要直接开 80 分钟整曲。

## 5. 纪律

不改输入 JSON、不改 seed（与 R1/R2 同链，对照设计）、失败不重跑挑选；任何异常终端输出完整回传。
