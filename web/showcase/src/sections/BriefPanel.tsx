import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import type { Brief } from '@/data/track'

const GENRE_LABEL: Record<string, string> = {
  pop: '华语流行',
  guofeng: '国风',
  electronic: '电子',
  hiphop: '嘻哈',
  city_pop: 'City Pop',
}

export default function BriefPanel({ brief }: { brief: Brief }) {
  const rows: Array<[string, React.ReactNode]> = [
    ['原始输入', <span key="raw" className="text-foreground">“{brief.raw_input}”</span>],
    ['风格', `${GENRE_LABEL[brief.genre] ?? brief.genre} · ${brief.sub_genre}`],
    ['情绪', brief.mood.join(' / ')],
    ['主题', brief.theme],
    ['BPM', `${brief.bpm_range[0]}–${brief.bpm_range[1]}`],
    ['调式', brief.key],
    ['目标时长', `${brief.target_duration_sec[0]}–${brief.target_duration_sec[1]} 秒`],
    ['响度目标', `${brief.target_loudness_lufs} LUFS / ${brief.target_peak_dbtp} dBTP`],
    ['语言', brief.language === 'zh' ? '中文' : brief.language],
    ['目标听众', brief.audience],
    ['场景', brief.scenario],
  ]
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="text-base">创作简报 brief.json</CardTitle>
          <Badge variant="outline" className="font-mono text-xs">
            {brief.brief_id}
          </Badge>
        </div>
        <p className="text-xs text-muted-foreground">技能 1 · music-brief 产出 — 全管线唯一事实源</p>
      </CardHeader>
      <CardContent>
        <dl className="space-y-2.5">
          {rows.map(([k, v]) => (
            <div key={k} className="grid grid-cols-[5.5rem_1fr] gap-3 text-sm">
              <dt className="text-muted-foreground">{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
        <div className="mt-4 border-t border-border pt-3">
          <p className="mb-2 text-xs text-muted-foreground">歌名候选</p>
          <div className="flex flex-wrap gap-2">
            {brief.title_candidates.map((t, i) => (
              <Badge key={t} variant={i === 0 ? 'default' : 'secondary'}>
                {t}
              </Badge>
            ))}
          </div>
        </div>
        <div className="mt-4">
          <p className="mb-2 text-xs text-muted-foreground">曲式结构</p>
          <div className="flex flex-wrap items-center gap-1 font-mono text-xs">
            {brief.structure.map((s, i) => (
              <span key={i} className="flex items-center gap-1">
                <span className="rounded border border-border bg-muted px-1.5 py-0.5">{s}</span>
                {i < brief.structure.length - 1 && <span className="text-muted-foreground">→</span>}
              </span>
            ))}
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
