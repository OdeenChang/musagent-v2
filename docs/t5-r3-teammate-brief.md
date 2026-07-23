# T5 R3 任务书（B 机 · 2026-07-23，排队在 M1-mini 完成后执行）

> 目标：验证**生成侧织体锁定杠杆（groove-lock）**——解决第三轮人评"段落风格不一样、接缝可辨"。
> 前置：M1-mini 已回传（避免算力冲突）；A 机已把 `--groove-lock` 做进 run_fulltrack.py 并双向回归通过。

## 一、实验设计（严格单变量）

| 变量 | R2（对照，已完成） | R3（本轮） |
|---|---|---|
| 基础提示词 | v2（style_prompt_v2.json） | **同 R2** |
| seed 链 | 20260722–29 | **同 R2** |
| 段计划 | 8 段 179.9s | **同 R2** |
| 段后缀 | 结构能量词 | 结构能量词 **+ 织体锚**（`same drum groove and bass line, consistent instrumentation throughout`，`--groove-lock` 自动追加） |
| 拼接 | 裸拼 + loudnorm | **+ `--trim-silence --beat-align`**（人评已终审通过的工艺，本轮起随生成一同启用） |

判定：

1. **主判定（人评终审）**：R3 vs R2 接缝可辨度（用户试听）；
2. **客观护栏**：CLAP ≥ 0.29（不能为修断点把风格分修没了）；硬指标全过；boundary_check 不应比 R2 修剪版显著变差；
3. 若 groove-lock 反而削弱（CLAP 掉线或人评无改善）→ 回退，杠杆留痕判死，断点问题接受现状进 V2。

## 二、执行命令（仓库根目录，全程一条）

```bash
python skills/style-prompt/scripts/run_fulltrack.py assets/track-ooden/style_prompt_v2.json \
  --brief assets/track-ooden/brief.json \
  --outdir outputs/brief-20260721-oden-r3 \
  --groove-lock --trim-silence --beat-align
```

- 预计 1.5–2 小时（与 R2 同量级）；librosa 已在 requirements 锁版内；
- 跑前可 `--plan-only --groove-lock` 确认 8 段 prompt 尾部都带 `same drum groove...` 锚且 est_total=179.9s；
- 然后 QA：`python skills/track-qa/scripts/run_qa.py assets/track-ooden/brief.json --round 3`（沿用 R2 的 QA 流程与阈值 0.29，多个候选路径时把 r3 的 full_track.wav 喂给它）。

## 三、回传

`python assets/track-ooden/pack_t5.py --outdir outputs/brief-20260721-oden-r3 --segments`

把 zip 发回即可。A 机负责：归档 t5-round3、boundary/tempo 复测、三轮对照文档更新、出 R2/R3 双试听件给用户终审。

## 四、诚实约定

- **不许为让接缝更顺而改 seed 或动基础提示词**——单变量纪律，差值要能归因到织体锚；
- CLAP 若 < 0.29 照实回传 qa_report，失败也是数据；
- 若中途报 librosa 相关错误，说明 beat-align 环境异常，改跑 `--groove-lock --trim-silence`（去掉 --beat-align）并在日志注明。
