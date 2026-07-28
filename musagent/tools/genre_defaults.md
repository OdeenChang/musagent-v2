# 五风格默认参数表（genre_defaults）

> music-brief 第 3 步默认值表的扩展版。`build_brief.py` 内置精简版；本文件供人工审改时查用。

## pop（华语流行）

- BPM：[90, 125]（抒情慢歌 90-100，中板 100-115，快歌 115-125）
- 调式：C / G / F 大调（明亮）；A / E 小调（抒情）
- 结构：intro-verse1-chorus1-verse2-chorus2-bridge-chorus3-outro
- 典型场景：通勤、深夜歌单、KTV、短视频 BGM

## guofeng（国风）

- BPM：[65, 95]（婉约 65-75，叙事 75-85，豪情 85-95）
- 调式：D / G 五声调式（宫/羽调式）
- 结构：intro-verse1-chorus1-verse2-chorus2-instrumental-chorus3-outro（instrumental 段给民乐 solo）
- 典型场景：影视 OST、游戏配乐、传统节日、汉服/国潮内容

## electronic（电子）

- BPM：[120, 135]（氛围 120-126，舞曲 126-135）
- 调式：A / F# 小调
- 结构：intro-buildup-drop-breakdown-drop-outro（chorus 计票规则：drop 视作高潮段，等价 hook）
- 典型场景：运动、夜驾、派对、游戏直播

## hiphop（嘻哈）

- BPM：[75, 95]（boom bap 85-95，trap 75-85，lofi 75-80）
- 调式：C / D 小调
- 结构：intro-verse1-hook1-verse2-hook2-bridge-hook3-outro
- 典型场景：态度表达、叙事说唱、深夜 emo、vlog BGM

## city_pop（City Pop）

- BPM：[95, 115]（慵懒 95-105，律动 105-115）
- 调式：A / E 大调（明亮复古）；F# / C# 小调（夜行感）
- 结构：intro-verse1-chorus1-verse2-chorus2-bridge-chorus3-outro
- 典型场景：都市夜驾、咖啡馆、度假公路、复古歌单

## 通用硬指标（写死，勿改）

- `target_duration_sec = [120, 240]`
- `target_loudness_lufs = -14`
- `target_peak_dbtp = -1`

用户给出冲突要求（如"要 5 分钟"）时以本表为准，原诉求记入 `scenario` 备注。
