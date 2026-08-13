# c7 摇滚格精选批次 · C 机任务书

> 2026-07-29 · 主线（B 机）→ C 机
> 用途双重：① 吉他摇滚格终选池 ② **机器耳朵评审团校准集**（24 条带听判标签的样本，用于定自动质检阈值）
> 预计耗时：24 条 × ~40s ≈ 16 分钟（双路并行 ~10 分钟）

---

## 1. 任务一句话

用 **ACE-Step** 跑 4 个摇滚场景 × **每场景 6 个种子** = **24 条 95s 整曲**，prompt 逐字照抄下表（**一个字都不要改**，这是 c5 纠偏后验证过的配方，校准集要求 prompt 固定、只有种子在变）。

## 2. 引擎与参数（与 c5 完全相同）

| 项 | 值 |
|---|---|
| 引擎 | ACE-Step（offload 关 / compile 关 / chunked 开，即你 c5 的定型配置） |
| 时长 | 95s |
| 人声 | 无（instrumental） |
| 后处理 | **不要做任何后处理**（不要响度归一、不要 EQ——原始 wav 直接回传，归一在主线侧做） |

## 3. 任务清单（prompt 逐字照抄）

### 场景 D13 · 公路夜奔 · seeds 5301–5306
```
instrumental classic rock, blues-based, driving electric guitar, vintage 70s rock tone, fuzz lead, energetic drums, 120 bpm
```

### 场景 D14 · 老城酒吧 · seeds 5311–5316
```
instrumental blues rock, slow 65 bpm, smoky late night bar jam, wah guitar, laid-back shuffle groove, relaxed
```

### 场景 D15 · 逆光登台 · seeds 5321–5326
```
instrumental rock anthem, mid-tempo 100 bpm, soaring electric guitar solo, triumphant, big finale
```

### 场景 D16 · 天台烟花 · seeds 5331–5336
```
instrumental guitar rock, slow 70 bpm, warm analog tube amp tone, emotional farewell, wistful soaring lead, bittersweet
```

## 4. 文件命名（强制纯 ASCII，上次 tar 中文名乱码的教训）

```
D13_s5301.wav
D13_s5302.wav
...
D16_s5336.wav
```

目录结构随意，扁平最好。

## 5. manifest.json（照 c5 格式）

每条记录：group / id / scene / seed / prompt / duration / gen_seconds / wall_seconds。
不需要 structure_metrics（主线侧统一算）。示例：

```json
{
  "engine": "ACE-Step @ 5080laptop（offload关/compile关）",
  "duration_sec": 95,
  "note": "c7 摇滚格精选批次：c5 配方 × 6 seeds，评审团校准集",
  "items": [
    {"group": "D", "id": 13, "scene": "公路夜奔", "seed": 5301,
     "prompt": "instrumental classic rock, blues-based, ...",
     "duration": 94.92, "gen_seconds": 26.2, "wall_seconds": 37.5}
  ]
}
```

## 6. 打包回传

- zip 或 tar 均可（文件名已纯 ASCII，两种格式都不会乱码）
- 包名建议：`c7-rock-curation.zip`
- 内容 = 24 个 wav + manifest.json

## 7. 如果某条生成失败

记录失败 seed 和报错，**不要私自换 prompt 重试**——校准集要求prompt 严格一致，失败的洞本身也是数据。换 seed 补齐即可（用 5399 开头的备用号段，manifest 里注明是补跑）。
