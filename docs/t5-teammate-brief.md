# T5 任务书 · 致 B 机队友（及其 AI）

> 任务：整曲实测——用 `run_fulltrack.py` 把目标歌曲《午夜关东煮》（City Pop × 雨夜便利店）生成 180s 整曲（8 段交叉淡化拼接），再跑 `run_qa.py` 完成质检闭环，回传产物。
> 前置阅读：`docs/collab-workflow.md`、`docs/teammate-onboarding.md`。**权限约定与 T3 完全相同**：你没有仓库写权限，产出经 QQ 发给 xuxuyang，A 机入库。

---

## 0. 背景一句话

T3 基线已定稿（M3 通过线 = 0.2900，`run_qa.py` 的 CLAP 阈值已校准为 0.29）。T5 是整曲拼接管线的**首次端到端实测**，产物同时是 Wave 2"功能闭环"的评审证据和 Wave 3 展示页要接的真实整曲。

## 1. 输入（全部已在仓库，你不需要写任何代码）

`git pull` 到最新 main（或向 xuxuyang 要 zip 包），确认以下文件存在：

| 文件 | 作用 |
|---|---|
| `assets/track-ooden/brief.json` | 创作简报（8 段曲式结构，已校验） |
| `assets/track-ooden/lyrics.json` | 完整歌词（押韵率 0.8696、重复度 0，已实测） |
| `assets/track-ooden/style_prompt.json` | 编译后英文提示词（seed 已固定 20260722，8 段 seed 链可复现） |
| `assets/track-ooden/pack_t5.py` | 回传一键打包 |

⚠️ **不要改这三个 JSON 的任何字段**（尤其 seed）；评测纪律与 T3 相同：失败如实记录，不重跑挑选。

## 2. 执行步骤（每步有检查点）

**Step 0 · 准备（5 分钟）**
1. 用 T2/T3 的同一个 Python 环境（numpy 2.3.5 那套，无需重装）；
2. ✅ 检查点：`python -c "import torch, laion_clap, pyloudnorm, soundfile, transformers"` 不报错；上述 4 个文件在仓库里存在。

**Step 1 · 段计划冒烟（2 分钟，不耗算力）**
```powershell
python skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt.json --brief assets/track-ooden/brief.json --plan-only
```
- ✅ 检查点：输出 8 个段（intro/verse1/chorus1/verse2/chorus2/bridge/chorus3/outro），`est_total_sec ≈ 179.9`；每段 prompt 尾部带结构后缀（如 `chorus climax, full energy`）。

**Step 2 · 整曲生成（约 80 分钟挂机）**
```powershell
python -u skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt.json --brief assets/track-ooden/brief.json --outdir outputs/brief-20260721-oden --target-sec 180
```
- 首段 warmup 约 2x 耗时属正常（T3 已验证），**不要杀进程**；挂机前 `powercfg /change standby-timeout-ac 0`；
- ✅ 检查点：`outputs/brief-20260721-oden/` 下有 8 个 `seg_XX_*.wav` + `full_track.wav` + `stitch_report.json`；终端末行复检 `dur=179~180s duration_pass=True`。

**Step 3 · QA 闭环（约 15 分钟）**
```powershell
python -u skills/track-qa/scripts/run_qa.py --candidates outputs/brief-20260721-oden/full_track.wav --brief assets/track-ooden/brief.json --style assets/track-ooden/style_prompt.json --lyrics assets/track-ooden/lyrics.json --out outputs/brief-20260721-oden/qa_report.json
```
- ✅ 检查点：生成 `qa_report.json`，内含 `verdict` 与 `clap_style_score`；
- ⚠️ **退出码 1（verdict=fail）不是崩溃**，是正常的测量结果——fail 的归因回环本身就是交付物，照样打包回传；
- CLAP 阈值已是校准后的 **0.29**（= M3 通过线），不再是旧初值 0.60。

**Step 4 · 一键打包回传**
```powershell
python assets/track-ooden/pack_t5.py --outdir outputs/brief-20260721-oden
```
- 产出 `t5_handoff_时间戳.zip`，**发给 xuxuyang 即完成 T5**；
- 想连 8 个分段 wav 一起传加 `--segments`（多约 13MB，默认不打）。

## 3. 回传清单（zip 内应有）

| 文件 | 说明 |
|---|---|
| `stitch_report.json` | 段计划/每段 seed/耗时/拼接后复检 |
| `qa_report.json` | track-qa 闭环结果（verdict、CLAP、归因） |
| `full_track.wav` | loudnorm 后整曲（约 11MB） |
| 终端日志（如有） | 把终端输出顺手存 txt 放进 outdir 再打，排障用 |

## 4. 时间预算

| 环节 | 预计耗时 |
|---|---|
| Step 0 准备 | 5 分钟 |
| Step 1 段计划 | 2 分钟 |
| Step 2 生成 | ~80 分钟（首段 warmup 已含） |
| Step 3 QA | ~15 分钟 |
| Step 4 打包 | 2 分钟 |

合计约 1.5–2 小时，可一次挂机跑完 Step 2–3。

## 5. 已知问题（T1–T3 踩坑全部适用，新增 8/9 两条）

1. **首条 warmup ≈ 2x 耗时**：JIT/线程池初始化，不是故障；
2. **PowerShell GBK 崩溃**：脚本已强制 UTF-8；异常就先 `$env:PYTHONIOENCODING='utf-8'`；
3. **numpy 版本**：必须 `numpy==2.3.5`（仓库根 requirements.txt 已锁定）；
4. **系统休眠**：挂机前 `powercfg /change standby-timeout-ac 0`；
5. **看不到进度**：用 `python -u` 启动，或看 outdir 里分段 wav 的新增时间；
6. **内存**：MusicGen-medium 推理约 8.4GB，确保 8GB 以上空闲；
7. **HF symlink 警告**：无功能影响，`setx HF_HUB_DISABLE_SYMLINKS_WARNING 1` 可关；
8. **CLAP 打 180s 整曲比 30s 慢数倍**（分块处理），属正常；若极端情况下内存不足，把 full_track.wav 裁 30s 代打并在日志里注明"整曲 CLAP 为裁段近似"（诚实记录）；
9. **段间和声不保证连续**：设计约定（transformers 版无音频条件续写），交叉淡化+统一 loudnorm 是当前对策。试听时把明显断点的位置（大约第几秒）记在回传日志里——这正是 T5 要采集的指标之一。

## 6. 常见问题

- **某段生成卡死/内存爆**：Ctrl+C 后整曲重跑（分段无断点续跑，8 段约 80 分钟重来）；把卡死段号记在日志里。
- **qa verdict=fail**：不回改、不重跑，如实打包。A 机会按归因决定下一轮是改 style_prompt 还是改结构。
- **full_track.wav 缺失（loudnorm 失败）**：pack_t5.py 会自动改收 `full_track_raw.wav` 并提示，不用手工处理。
