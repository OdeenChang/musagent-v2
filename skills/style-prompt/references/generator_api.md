# 生成器参数对照（generator_api）

> 当前主通道：本地 MusicGen（facebook/musicgen-medium，transformers）。开源方案已定（Q2）。
> 本表记录 style_prompt.json 字段 → 生成器参数的映射与限制。

## MusicGen（本地，当前使用）

| style_prompt.json 字段 | MusicGen 参数 | 说明 |
|---|---|---|
| `style_prompt` | `processor(text=[...])` | 唯一文本入口；无单独 lyrics 通道（器乐模型） |
| `params.duration_sec` | `max_new_tokens` ≈ duration × 51.2 | 30s≈1536 tokens；当前单次上限约 30s，整曲靠拼接 |
| `params.seed` | `transformers.set_seed()` | 固定后可复现；candidates 之间 seed+i |
| `params.bpm` / `key` | 无直接参数 | 写入 style_prompt 文本（"80 bpm", "A minor"）引导 |
| `exclude_tags` / `negative_prompt` | 无支持 | 仅记录于 gen_log.json；靠 prompt 正向描述规避 |
| `params.candidates` | 循环生成次数 | 每次 set_seed(seed+i) |
| 采样率 | 32000 Hz | `model.config.audio_encoder.sampling_rate` |

## 限制与对策

- **单次时长 ~30s**：M2 要求 120–240s。✅ 已由 `scripts/run_fulltrack.py` 解决（2026-07-21）：按 brief.structure 分配各段时长（verse/chorus 权重 1.0，intro/outro 等 0.5，单段钳制 [8,32]s）→ 逐段独立 seed 生成 → 等功率交叉淡化（sin/cos²，默认 2000ms）→ loudnorm 归一 → audio_probe 复检；产出 full_track.wav + stitch_report.json（seed/耗时全记录）。**已知限制**：transformers 版 MusicGen 无音频条件续写，段间和声连续性不保证，听感断点如实记入报告待人评。
- **无人声**：MusicGen 为器乐模型。带人声整曲预留 DiffRhythm 通道（B 机 32GB 可试），未切换前 M4 歌词指标只做文本侧自检。
- **中文提示词**：MusicGen 对英文响应更稳，style_prompt 必须全英文（build_style_prompt.py 已强制）。

## 备用通道

| 通道 | 状态 | 切换条件 |
|---|---|---|
| DiffRhythm（整曲+人声） | 待 B 机试跑（权重数 GB） | 需要人声/整曲 demos 时 |
| Suno 类 API | 未接入 | 用户另提供账号时 |
| "龙虾"平台算力 | 未接入 | 本地算力不足时 |

## 限流与成本约定

- 本地 CPU：medium 30s ≈ 10 分钟（B 机实测）；批量任务分批执行并记录 gen_log.json 耗时（M6 数据源）。
- 远程 API（如未来接入）：并发 ≤ 2，失败退避 30s 重试 ≤ 3 次，全程记录 seed 与耗时。
