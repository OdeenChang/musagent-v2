# T3 任务书 · 致 B 机队友（及其 AI）

> 任务：执行 V1 基线实验（20 条测试集裸提示词生成 + 自动打分），把结果文件回传 A 机。
> 前置阅读：`docs/collab-workflow.md`（协作总则）、`docs/teammate-onboarding.md`（环境）。本文以 T3 为准。

---

## 0. 先读：仓库权限约定（重要）

1. **你没有仓库写权限，也不要去申请**。平台的 write:repository 令牌统一由 A 机持有和管理，不外发、不代填。
2. 你 AI 提的两个选项（自己生成令牌 / 把令牌给它）**都不采用**。同步方式 = **文件回传**：你把产出的文件通过 QQ 发给 xuxuyang，A 机负责入库和 push。
3. 你本地的 commit `5def7d2` **不用再 push**。仓库远端已是 `9e4c0c4`（你的日志已被 A 机合并入库）。请把本地仓库当作只读参考，以本次 zip 里的最新文件为准。
4. T2 的 3 个脚本还没入库，请**随本次结果一起回传**（见第 3 节清单），A 机补录。

## 1. 任务内容（T3 = V1 基线）

用 MusicGen-medium 跑评测细则规定的基线：20 条中文原始指令**逐字不改**直接做提示词，每条生成 1 次 30s 音频，然后自动跑 QA + CLAP 打分。这是 M3 指标的"对照组"，数据质量直接决定后续所有轮次的提分证明力。

所有需要的文件都已在新 zip 的 `assets/baseline/` 里，**脚本已写好，你不需要写任何代码**：

| 文件 | 作用 |
|---|---|
| `testset-v1.json` | 20 条测试集（含固定种子、CLAP 目标描述） |
| `t3_baseline.py` | 生成 + 打分一体脚本（断点续跑） |
| `baseline-report.md` | 报告模板（A 机回填，你不用管） |

## 2. 执行步骤（每步有检查点）

**Step 0 · 准备（5 分钟）**
1. 解压新 zip 到一个新目录，如 `E:\musagent-t3\`（**不要**在旧仓库目录上覆盖，保留旧目录里的 T2 wav 资产）；
2. 用你跑 T2 的同一个 Python 环境（numpy 2.3.5 那套，无需重装）；
3. ✅ 检查点：`python --version` 显示 3.13.x，`python -c "import torch, laion_clap, pyloudnorm, soundfile"` 不报错。

**Step 1 · 生成（实测约 3 小时 + 首条 warmup，可分批挂机）**
```powershell
cd E:\musagent-t3\assets\baseline
python -u t3_baseline.py generate --start 1 --end 5    # 第 1 批：流行，约 45 分钟（-u 防输出缓冲）
python t3_baseline.py generate --start 6 --end 10    # 第 2 批：国风+电子前半
python t3_baseline.py generate --start 11 --end 15   # 第 3 批：电子后半+嘻哈前半
python t3_baseline.py generate --start 16 --end 20   # 第 4 批：嘻哈后半+City Pop
```
- 中断没关系：**重跑同一命令会自动跳过已完成的 wav**，从断点继续；
- 每批结束 ✅ 检查点：`wav\` 目录里应有对应数量的 `baseline_XX.wav`，终端每条都有"完成 ... 耗时"行；
- ⚠️ **不要**改测试集、提示词、种子、max_new_tokens；某条效果差也**不重试**（"每条 1 次不挑选"是评测纪律，效果差正是基线要记录的数据）。

**Step 2 · 打分（约 10 分钟）**
```powershell
python t3_baseline.py score
```
- ✅ 检查点：终端末尾出现"汇总：20 条 | CLAP 均值 ..."且生成 `t3-results.json`；
- CLAP 权重你 T1 时已下载，会直接命中缓存。

**Step 3 · 一键打包回传（见下节）**

## 3. 回传方式（一键，不要手工挑文件）

```powershell
python pack_handoff.py
```

自动收集：`t3-results.json` + `gen-meta.json` + 每风格 1 个代表 wav + 终端日志（如有），产出一个 `handoff_时间戳.zip`，**把这个 zip 发给 xuxuyang 即完成回传**。
（另有 T2 欠账的 3 个脚本在旧目录，单独发一次即可，此后不再欠。）

## 4. 时间预算与排期（按 B 机实测修正）

| 环节 | 预计耗时 |
|---|---|
| Step 0 准备 | 5 分钟 |
| Step 1 生成（4 批） | ~45 分钟/批（**首条有 warmup，约 18 分钟属正常，不要杀进程**；新版脚本已内置 2s dummy 预热） |
| Step 2 打分 | ~10 分钟 |
| Step 3 打包回传 | 2 分钟 |

## 5. 已知问题（B 机 T1–T3 全程实测踩坑，先看再跑）

1. **首条 warmup ≈ 2x 耗时**：PyTorch CPU 首次推理的 JIT/线程池初始化，T3 #01 实测 1098s vs 后续 547s——**不是故障**；新版脚本已自动 dummy 预热。
2. **PowerShell GBK 编码崩溃**：脚本打印特殊符号会被 GBK 拦下。修复版已强制 UTF-8 + 全 ASCII 标记；如用旧脚本，先 `$env:PYTHONIOENCODING='utf-8'`。
3. **numpy 版本**：必须 `numpy==2.3.5`（Anaconda 默认 1.26.x 会让 torch 崩溃，2.5.x 会让 numba 崩）。仓库根 `requirements.txt` 已锁定。
4. **系统休眠中断**：挂机前执行 `powercfg /change standby-timeout-ac 0`，合盖休眠会暂停进程（断点续跑已验证可靠，恢复后自动跳过已完成条目）。
5. **后台任务看不到输出**：PowerShell 5.1 管道缓冲严重，`flush=True` 也穿不透——用 `python -u` 启动，或直接看 `wav\` 目录文件新增时间判断进度。
6. **内存**：MusicGen-medium 推理约 8.4GB，确保 8GB 以上空闲。
7. **HF symlink 警告**：Windows 未开开发者模式时每下载必刷长警告，无功能影响；`setx HF_HUB_DISABLE_SYMLINKS_WARNING 1` 可关闭。

## 6. 常见问题

- **某条生成到一半卡死/内存爆**：直接 Ctrl+C，重跑同一条命令，已完成的不会重跑；把卡死的条目编号记在终端日志里。
- **CLAP 打分某条 FAIL**：不处理、不重跑，如实记录——基线就是要暴露裸提示词的短板。
- **终端看不到进度**：见"已知问题"第 5 条。
