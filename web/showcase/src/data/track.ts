// MusAgent 展示页数据契约（与 skills/*/输出 JSON 对齐）
// 当前为演示数据：音频是 L1 冒烟真实产物；简报/歌词为管线实测样例；
// QA 数值来自 2026-07-21 冒烟实测（10s 样段，非 120-240s 成品，时长项预期不合格）。
// Wave 3 接入：用 outputs/<brief_id>/ 下的真实 JSON 替换本文件即可。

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
  audioSrc: 'audio/l1_demo.wav',
  audioNote: 'L1 冒烟样段 · 10s 器乐（MusicGen-small，非成品）',
  dataNote:
    '演示数据：音频与 QA 数值来自 2026-07-21 管线冒烟实测（10s 样段，时长项预期不合格）；成品将替换为 120-240s 整曲与全过质检报告。',
  brief: {
    brief_id: 'brief-20260721-demo',
    raw_input: '雨夜便利店里的孤独感，日系 City Pop',
    title_candidates: ['午夜关东煮', '便利店蓝调', '24:00 的霓虹'],
    genre: 'city_pop',
    sub_genre: '80s Japanese city pop / funk',
    mood: ['孤独', '都市', '怀旧'],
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
        name: 'chorus2',
        lines: ['午夜的关东煮还滚烫', '像城市给孤独留的光', '你走之后雨没停过场', '我把晚安说给霓虹听'],
      },
    ],
    metrics: { rhyme_rate: 0.8333, repetition_rate: 0.0, theme_score: 4.5 },
  },
  qa: {
    round: 1,
    max_rounds: 3,
    clap_threshold: 0.6,
    verdict: 'fail',
    candidates: [
      {
        audio_path: 'assets/v3-check/l1_musicgen_test.wav',
        duration_sec: 10.2,
        duration_pass: false,
        true_peak_dbtp: -3.1,
        peak_pass: true,
        loudness_lufs: -19.2,
        loudness_pass: false,
        clap_style_score: 0.5532,
        clap_anti_score: 0.0042,
        clap_pass: false,
        overall_pass: false,
      },
    ],
    failure_attribution: {
      category: 'duration',
      route_to: 'style-prompt',
      reason: '10.2s 样段低于 120s 下限（冒烟样段，预期内）',
      fix_suggestion: 'Wave 2 拼接管线 run_fulltrack.py 产出 180s 整曲后复检',
    },
    note: '本报告为 10s 冒烟样段的实测数据：时长与响度按阈值判不合格属预期（成品 120-240s 由拼接管线产出，响度由 loudness_fix 归一化至 -14 LUFS）。CLAP 0.5532 vs 反例 0.0042，风格判别链已验证。',
  },
}
