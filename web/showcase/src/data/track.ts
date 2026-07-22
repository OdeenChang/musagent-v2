// MusAgent 展示页数据契约（与 skills/*/输出 JSON 对齐）
// 当前为 T5 round 1 真实数据（2026-07-22，B 机执行）：音频是 184s 整曲（m4a 转码自
// full_track.wav）；brief/lyrics 来自 assets/track-ooden/ 入库输入；QA 数值来自
// assets/track-ooden/t5-round1/qa_report.json（verdict=fail 如实展示，归因回环进行中）。

export interface Brief {
  brief_id: string
  raw_input: string
  title_candidates: string[]
  genre: string
  sub_genre: string
  mood: string[]
  theme: string
  bpm_range: [number, number]
  key: string
  structure: string[]
  target_duration_sec: [number, number]
  target_loudness_lufs: number
  target_peak_dbtp: number
  language: string
  audience: string
  scenario: string
}

export interface LyricsSection {
  name: string
  lines: string[]
}

export interface Lyrics {
  title: string
  language: string
  sections: LyricsSection[]
  metrics: { rhyme_rate: number; repetition_rate: number; theme_score: number }
}

export interface QaCandidate {
  audio_path: string
  duration_sec: number
  duration_pass: boolean
  true_peak_dbtp: number
  peak_pass: boolean
  loudness_lufs: number
  loudness_pass: boolean
  clap_style_score: number
  clap_anti_score?: number
  clap_pass: boolean
  overall_pass: boolean
  loudness_fixed?: boolean
}

export interface QaReport {
  round: number
  max_rounds: number
  clap_threshold: number
  verdict: 'pass' | 'fail'
  candidates: QaCandidate[]
  failure_attribution: {
    category: string | null
    route_to: string | null
    reason: string | null
    fix_suggestion: string | null
  }
  note: string
}

export interface TrackData {
  title: string
  artist: string
  genreLabel: string
  tags: string[]
  audioSrc: string
  audioNote: string
  dataNote: string
  brief: Brief
  lyrics: Lyrics
  qa: QaReport
}

export const track: TrackData = {
  title: '午夜关东煮',
  artist: 'MusAgent',
  genreLabel: 'City Pop × 华语雨夜',
  tags: ['City Pop', '华语流行', '雨夜', '孤独', '深夜歌单'],
  audioSrc: 'audio/oden_full.m4a',
  audioNote: 'T5 整曲实测 · 184s 器乐（MusicGen-medium 8 段交叉淡化拼接，loudnorm 后 -14.5 LUFS）',
  dataNote:
    '真实数据（2026-07-22 T5 round 1）：整曲由 run_fulltrack.py 八段拼接生成，QA 闭环实测 CLAP 0.2441 未过校准线 0.29，verdict=fail 如实展示——归因回环正在进行（评测纪律：失败不删除、不隐瞒）。',
  brief: {
    brief_id: 'brief-20260721-oden',
    raw_input: '雨夜便利店里的孤独感，日系 City Pop',
    title_candidates: ['午夜关东煮', '便利店蓝调', '24:00 的霓虹'],
    genre: 'city_pop',
    sub_genre: '80s Japanese city pop / funk',
    mood: ['孤独', '怀旧', '都市'],
    theme: '雨夜便利店里一个人的孤独与城市温度',
    bpm_range: [95, 115],
    key: 'A minor',
    structure: ['intro', 'verse1', 'chorus1', 'verse2', 'chorus2', 'bridge', 'chorus3', 'outro'],
    target_duration_sec: [120, 240],
    target_loudness_lufs: -14,
    target_peak_dbtp: -1,
    language: 'zh',
    audience: '20-35 岁都市青年，深夜听歌人群',
    scenario: '深夜独处、通勤、情绪歌单',
  },
  lyrics: {
    title: '午夜关东煮',
    language: 'zh',
    sections: [
      { name: 'intro', lines: ['（雨声，便利店门铃）'] },
      {
        name: 'verse1',
        lines: ['暖黄灯牌亮到清晨', '雨点敲着玻璃的门', '饭团热气散在时分', '硬币落进寂静的深'],
      },
      {
        name: 'chorus1',
        lines: ['午夜的关东煮还滚烫', '像城市给孤独留的光', '你走之后雨没停过场', '我把晚安说给霓虹听'],
      },
      {
        name: 'verse2',
        lines: ['第三颗饭团还温', '旧座位留着雨痕', '门铃送走了人', '热饮柜暖着掌心'],
      },
      {
        name: 'chorus2',
        lines: ['午夜的关东煮还滚烫', '像城市给孤独留的光', '你走之后雨没停过场', '我把晚安说给霓虹听'],
      },
      {
        name: 'bridge',
        lines: ['玻璃上的雾气凉', '想你想到天发亮', '剩半碗热汤在旁'],
      },
      {
        name: 'chorus3',
        lines: ['午夜的关东煮还滚烫', '像城市给孤独留的光', '你走之后雨没停过场', '我把晚安说给霓虹听'],
      },
      { name: 'outro', lines: ['（雨声渐弱，门铃一声）'] },
    ],
    metrics: { rhyme_rate: 0.8696, repetition_rate: 0.0, theme_score: 4.5 },
  },
  qa: {
    round: 1,
    max_rounds: 3,
    clap_threshold: 0.29,
    verdict: 'fail',
    candidates: [
      {
        audio_path: 'outputs/brief-20260721-oden/full_track_loudfix.wav',
        duration_sec: 184.1,
        duration_pass: true,
        true_peak_dbtp: -1.5,
        peak_pass: true,
        loudness_lufs: -14.5,
        loudness_pass: true,
        clap_style_score: 0.2441,
        clap_pass: false,
        overall_pass: false,
        loudness_fixed: true,
      },
    ],
    failure_attribution: {
      category: 'prompt_weak',
      route_to: 'style-prompt',
      reason: '1 个候选 CLAP 低于阈值 0.29',
      fix_suggestion: '强化核心风格 tag（提前/重复），删除疑似干扰 tag，更新 exclude_tags',
    },
    note: 'T5 round 1 实测（2026-07-22，B 机）：八段拼接 184.1s，硬指标全过（时长 184.1s∈[120,240]、峰值 -1.5 dBTP、响度修复后 -14.5 LUFS）；CLAP 0.2441 高于基线 citypop 裸提示词均值 0.0130 与 T2 编译均值 0.1899，但未过 M3 校准线 0.2900——verdict=fail 属闭环第一轮的正常输出，round 2 将按归因强化 style_prompt。拼接断点客观检查：7 接缝能量跳变 0.7–3.8dB 均平滑，4 接缝存在候选爆音点（40.0/94.8/122.2/142.2s 待试听确认）。',
  },
}
