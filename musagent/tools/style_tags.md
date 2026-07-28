# 风格包完整 tag 库（style_tags）

> `scripts/build_style_prompt.py` 内置五包的精简版；本文件是全量参考，供人工调整与回环改 prompt 时查用。
> 五类 tag：核心 / 乐器 / 情绪 / 制作 / 排除。组装规则见 SKILL.md（核心→乐器≤4→情绪1-2→人声→制作）。

## pop（华语流行）

- 核心：mandarin pop, emotional ballad, c-pop
- 乐器：piano, strings, acoustic guitar, soft drums, warm bass
- 情绪：heartfelt, bittersweet, warm, uplifting, nostalgic
- 制作：modern polished production, clean vocal mix, radio-ready
- 排除：growl, edm drop, atonal, distorted guitar, trap 808
- 示例：
  1. "Mandarin pop ballad, heartfelt piano, soaring strings, warm vocal"
  2. "C-pop love song, acoustic guitar, sweet female vocal, summer breeze mood"
  3. "Emotional mandarin pop, piano and cello, late night lonely mood, modern polish"

## guofeng（国风）

- 核心：chinese traditional, guofeng, chinese folk
- 乐器：guzheng, dizi, erhu, pipa, chinese opera drums, xiao
- 情绪：heroic jianghu, misty longing, festive joyful, desolate frontier
- 制作：cinematic traditional production, pentatonic melody, wide reverb
- 排除：trap 808, edm synth, distorted guitar, four-on-the-floor
- 示例：
  1. "Guofeng ballad, guzheng and dizi lead, pentatonic melody, cinematic drums"
  2. "Chinese traditional heroic theme, erhu and pipa, jianghu epic mood"
  3. "Misty Jiangnan folk, xiao flute, gentle guzheng, rain mood"

## electronic（电子）

- 核心：electronic, synthwave, melodic dance
- 乐器：analog synth, sidechain pads, drum machine, arpeggiator, sub bass
- 情绪：neon midnight, euphoric, weightless dreamy, high-energy
- 制作：crisp digital production, wide stereo, sidechain pump
- 排除：acoustic folk, live band, guzheng, erhu
- 示例：
  1. "Melodic electronic, analog synth arps, four-on-the-floor, wide pads"
  2. "Cyberpunk synthwave, retro arpeggios, midnight drive mood, neon"
  3. "Festival EDM, massive buildup and drop, euphoric crowd energy"

## hiphop（嘻哈）

- 核心：hip hop, boom bap, trap
- 乐器：808 bass, vinyl crackle, rhodes, sampled chops, hi-hat rolls
- 情绪：confident attitude, brotherhood nostalgia, 3am emo, hometown memories
- 制作：dusty lo-fi production, punchy drums, deep low end
- 排除：orchestral ballad, metal, acoustic folk
- 示例：
  1. "Boom bap hip hop, dusty Rhodes, vinyl crackle, deep 808, laid-back flow"
  2. "Trap beat, heavy 808 slides, dark confident mood, hi-hat rolls"
  3. "Lofi hip hop, mellow rhodes, rain on window, 3am emo mood"

## city_pop（City Pop）

- 核心：japanese city pop, 80s funk
- 乐器：funky slap bass groove, electric piano, muted guitar chops, gated reverb drums, brass stabs（2026-07-23 T5 R2 实证排序与强化，CLAP 0.2441→0.5703）
- 情绪：neon night drive, lazy afternoon, retro heartbreak, coastal breeze
- 制作：polished retro production, tape warmth, glossy sheen
- 排除：trap, growl, edm drop, distorted guitar, lo-fi, muffled
- 人声：MusicGen 器乐通道下**人声 tag 为干扰项**（R2 实证删除后 CLAP 大涨），器乐生成不要加 vocal 描述
- 示例：
  1. "Japanese city pop, 80s funk groove, e-piano, slap bass, retro sheen"
  2. "City pop night drive, neon coastline mood, funky bass, smooth vocal"
  3. "Retro disco heartbreak, vintage synths, old dancehall mood"

## 融合搭配禁忌

- guofeng × trap/808：CLAP 与听感均易崩，禁止同现；
- electronic × acoustic folk 乐器：除非 brief 明确"民谣电子"，否则互斥；
- city_pop × trap：city_pop 排除项已含 trap；
- 融合风格（sub_genre）只取 1–2 个 tag 混入，核心 tag 永远属于主 genre。
