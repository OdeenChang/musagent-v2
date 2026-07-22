import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import type { Lyrics } from '@/data/track'

function pct(x: number) {
  return `${(x * 100).toFixed(0)}%`
}

export default function LyricsPanel({ lyrics }: { lyrics: Lyrics }) {
  const checks = [
    { label: '押韵率', value: pct(lyrics.metrics.rhyme_rate), pass: lyrics.metrics.rhyme_rate >= 0.6, rule: '≥60%' },
    { label: '重复度', value: pct(lyrics.metrics.repetition_rate), pass: lyrics.metrics.repetition_rate <= 0.15, rule: '≤15%' },
    { label: '主题评审', value: `${lyrics.metrics.theme_score}/5`, pass: lyrics.metrics.theme_score >= 4, rule: '≥4' },
  ]
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="text-base">歌词 lyrics.json</CardTitle>
          <div className="flex gap-2">
            {checks.map((c) => (
              <Badge
                key={c.label}
                variant={c.pass ? 'default' : 'destructive'}
                className="font-mono text-xs"
                title={`阈值 ${c.rule}`}
              >
                {c.label} {c.value}
              </Badge>
            ))}
          </div>
        </div>
        <p className="text-xs text-muted-foreground">技能 2 · lyric-craft 产出 — 结构对齐 brief.structure</p>
      </CardHeader>
      <CardContent className="space-y-5">
        {lyrics.sections.map((sec) => (
          <div key={sec.name}>
            <p className="mb-2 font-mono text-xs uppercase tracking-widest text-primary">
              [{sec.name}]
            </p>
            <div className="space-y-1.5 border-l-2 border-border pl-4">
              {sec.lines.map((ln, i) => (
                <p key={i} className="text-sm leading-relaxed">
                  {ln}
                </p>
              ))}
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
