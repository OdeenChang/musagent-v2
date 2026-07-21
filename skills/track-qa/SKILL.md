---
name: track-qa
description: 对生成音频做自动化质检与迭代控制：ffmpeg/pyloudnorm 硬检测（时长 120–240s、true peak < -1 dBTP、响度 -14±1 LUFS）+ CLAP 风格一致性打分，多候选择优；不合格时输出归因（route_to 决定回环到 lyric-craft 或 style-prompt），最多迭代 3 轮。当音频候选生成完毕、管线进入质检/迭代环节时使用。
---

# track-qa：音频质检、择优与归因回环

## 输入

- 音频候选文件路径列表（必填，通常 2 个，来自 style-prompt 的 `params.candidates`）。
- `brief.json`、`style_prompt.json`、`lyrics.json`（必填）：判定标准与 CLAP 文本参照的来源。
- 历史 `qa_report.json`（可选，回环轮传入）：用于累计 `round` 与跨轮择优。

## 输出

产出 `qa_report.json`：

```json
{
  "brief_id": "brief-20250101-a1b2",
  "round": 1,
  "max_rounds": 3,
  "candidates": [
    {
      "audio_path": "outputs/brief-20250101-a1b2/r1_c1.wav",
      "duration_sec": 183.2, "duration_pass": true,
      "true_peak_dbtp": -1.4, "peak_pass": true,
      "loudness_lufs": -14.2, "loudness_pass": true,
      "clap_style_score": 0.71, "clap_pass": true,
      "overall_pass": true
    }
  ],
  "selected_index": 0,
  "selected_audio_path": "outputs/brief-20250101-a1b2/r1_c1.wav",
  "verdict": "pass",
  "failure_attribution": {
    "category": null,
    "route_to": null,
    "reason": null,
    "fix_suggestion": null
  }
}
```

- `verdict`：`pass` = 存在 `overall_pass` 候选；`fail` = 第 3 轮仍无全过候选。
- `failure_attribution.route_to` ∈ `"lyric-craft"` | `"style-prompt"` | `"music-brief"` | null，决定管线回环目标，字段名与取值全管线一致。

## 工作流程

以下步骤均为低自由度，按序执行，禁止跳过检测直接凭听感下结论。

1. **硬检测**：对每个候选运行 `scripts/audio_probe.py <audio>`（Wave 2 实现），内部命令与判定：
   - 时长：`ffprobe -v error -show_entries format=duration -of json in.wav`；`duration_sec ∈ [120, 240]` → `duration_pass`。
   - True peak：`ffmpeg -i in.wav -af ebur128=peak=true -f null -` 取 peak 值；`true_peak_dbtp < -1` → `peak_pass`（严格小于）。
   - 响度：pyloudnorm `meter.integrated_loudness(samples)`；`loudness_lufs ∈ [-15, -13]`（即 -14±1）→ `loudness_pass`。
2. **响度后处理补救**：仅当响度/削波不过而其余项通过时，运行 `scripts/loudness_fix.py`（Wave 2：`ffmpeg loudnorm=I=-14:TP=-1.5:LRA=11` 两遍法）修复后重测一次；修复成功视为通过，并在候选记录中加 `"loudness_fixed": true`。不改检测阈值。
3. **CLAP 风格一致性**：运行 `scripts/clap_score.py <audio> --text "<style_prompt>"`（Wave 2），取音频 embedding 与 `style_prompt.json.style_prompt` 文本 embedding 的余弦相似度。阈值初始 **0.60**（Wave 2 用基线集校准，须保证优于基线，见 M3）；≥ 阈值 → `clap_pass`。
4. **择优**：`overall_pass = 四项全过`。本轮全过候选中取 `clap_style_score` 最高者为 `selected`；本轮无全过但历史轮有 → 沿用历史最佳并将 `verdict` 置 `pass`（注明来自第几轮）。
5. **归因**（本轮无全过且未达第 3 轮）：按下述决策树填 `failure_attribution`：
   - 时长过短/过长 → `route_to: "style-prompt"`，category `"duration"`，建议调整 `params.duration_sec` 与结构段数。
   - 响度/削波经后处理仍不过 → `route_to: "style-prompt"`，category `"loudness"`，建议在 `negative_prompt` 加强 "clipping, over-compressed" 并换 seed 重生成。
   - CLAP 低分 → 对照 `lyrics.json` 与 `style_prompt.json` 判断错位来源：
     - 歌词题材/用语与风格明显冲突（如国风歌词配 trap）→ `route_to: "lyric-craft"`，category `"lyric_style_mismatch"`。
     - 提示词 tag 不足/冲突 → `route_to: "style-prompt"`，category `"prompt_weak"`，建议指出应强化/删除的具体 tag。
     - 简报主题本身与风格矛盾 → `route_to: "music-brief"`，category `"theme_conflict"`。
   - `fix_suggestion` 必须具体可执行（点名段落、tag、参数），禁止只写"质量不好请重做"。
6. **迭代控制**：`round` 从 1 起；回环后下游技能重新产出，再次送检时 `round += 1`。第 3 轮仍无全过 → `verdict: "fail"`，`selected` 填历史综合最佳（优先硬指标全过、CLAP 最高），随报告说明缺陷项（计入 M1 失败样本）。
7. **时间预算**：服务 M6（端到端 ≤ 10 分钟），单轮质检总耗时应 ≤ 2 分钟；CLAP 打分慢于预期时降级为只对最优候选打分并在报告中注明。

## 质量标准与自检

对应评测指标 **M2（响度/削波/时长）、M3（CLAP 优于基线）、M6（迭代 ≤ 3 轮）**：

- [ ] 三个阈值逐值正确：时长 `[120, 240]` s；true peak `< -1` dBTP；响度 `[-15, -13]` LUFS。
- [ ] 每个候选都有完整七项记录（duration/peak/loudness/clap + 三个 pass 标记 + overall_pass），无凭空缺省。
- [ ] `round ≤ 3`，`max_rounds == 3`。
- [ ] `verdict == "pass"` 时 `selected_audio_path` 文件确实存在且该候选 `overall_pass == true`。
- [ ] 归因时 `route_to` 非空且 `fix_suggestion` 含具体修改对象。

## 与其他技能的衔接

- **输入 ← style-prompt / 生成器**：音频候选 + `style_prompt.json`。
- **输出 → lyric-craft / style-prompt / music-brief**：`failure_attribution` 驱动回环；`brief_id` 全程不变。
- **输出 → release-pack**：`verdict == "pass"` 时的 `qa_report.json` 全量（`selected_audio_path`、实测响度/时长供元数据使用）；`fail` 时不进入 release-pack，向用户报告。

## Wave 2 交付状态（2026-07-21 骨架已实现并冒烟通过）

- ✅ `scripts/audio_probe.py`：时长/true peak/LUFS 三合一检测，输出 JSON（冒烟：3s 测试音正确判 duration fail）。
- ✅ `scripts/loudness_fix.py`：loudnorm 两遍法响度归一化（冒烟：-9.8 → -14.1 LUFS 修复达标）。
- ✅ `scripts/clap_score.py`：CLAP 相似度 CLI（冒烟：L1 样本 0.5532 vs 反例 0.0042，判别显著）。
- ✅ `scripts/run_qa.py`：编排 + 归因决策树 + 报告落盘（冒烟：时长失败正确归因 style-prompt）。
- ✅ `references/baseline_clap.md`：基线分数记录与阈值校准规则（待 T3 数据回填）。
