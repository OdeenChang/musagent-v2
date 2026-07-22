import Hero from '@/sections/Hero'
import BriefPanel from '@/sections/BriefPanel'
import LyricsPanel from '@/sections/LyricsPanel'
import QaPanel from '@/sections/QaPanel'
import Pipeline from '@/sections/Pipeline'
import { Separator } from '@/components/ui/separator'
import { track } from '@/data/track'

export default function Home() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <Hero data={track} />

      <main className="mx-auto max-w-6xl px-6 py-12">
        <div className="mb-8 flex items-baseline justify-between">
          <h2 className="text-2xl font-semibold">创作过程</h2>
          <p className="font-mono text-xs text-muted-foreground">brief → lyrics → style → qa</p>
        </div>
        <div className="grid gap-6 lg:grid-cols-2">
          <BriefPanel brief={track.brief} />
          <LyricsPanel lyrics={track.lyrics} />
          <div className="lg:col-span-2">
            <QaPanel qa={track.qa} />
          </div>
        </div>

        <Separator className="my-6" />
        <p className="text-xs leading-relaxed text-muted-foreground">{track.dataNote}</p>
      </main>

      <Pipeline />

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-6 text-xs text-muted-foreground">
          <span>MusAgent · 音乐工坊 — AIGC 音乐大模型子赛道 · 方向一（AI 智能体工具）</span>
          <span className="font-mono">spec v1.0 · Wave 3 展示页（骨架）</span>
        </div>
      </footer>
    </div>
  )
}
