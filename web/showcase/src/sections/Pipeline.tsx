import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const STEPS = [
  { name: 'music-brief', label: '创作企划', desc: '一句话 → brief.json', status: 'done' },
  { name: 'lyric-craft', label: '歌词工坊', desc: '结构化歌词 + 三项自检', status: 'done' },
  { name: 'style-prompt', label: '提示词工程', desc: '五风格包编译英文 prompt', status: 'done' },
  { name: 'track-qa', label: '质检回环', desc: '硬指标 + CLAP + 归因（≤3 轮）', status: 'done' },
  { name: 'release-pack', label: '发布打包', desc: '封面 + 元数据 + 三平台文案', status: 'done' },
] as const

export default function Pipeline() {
  return (
    <section className="mx-auto max-w-6xl px-6 py-12">
      <h2 className="mb-2 text-2xl font-semibold">五技能管线</h2>
      <p className="mb-6 text-sm text-muted-foreground">
        评测先行：M2 硬指标 / M3 CLAP / M4 歌词 / M6 效率全部由脚本自动测量；track-qa 归因失败时回环到对应技能，最多 3 轮。
      </p>
      <div className="grid gap-3 md:grid-cols-5">
        {STEPS.map((s, i) => (
          <div key={s.name} className="relative">
            <Card className="h-full">
              <CardContent className="p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-mono text-xs text-muted-foreground">S{i + 1}</span>
                  <Badge variant="secondary" className="text-xs">
                    已冒烟
                  </Badge>
                </div>
                <p className="font-medium">{s.label}</p>
                <p className="mt-0.5 font-mono text-xs text-primary">{s.name}</p>
                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{s.desc}</p>
              </CardContent>
            </Card>
            {i < STEPS.length - 1 && (
              <span className="absolute -right-3 top-1/2 hidden -translate-y-1/2 text-muted-foreground md:block">
                →
              </span>
            )}
          </div>
        ))}
      </div>
      <p className="mt-4 font-mono text-xs text-muted-foreground">
        ↩ 回环：track-qa.failure_attribution.route_to ∈ lyric-craft / style-prompt / music-brief
      </p>
    </section>
  )
}
