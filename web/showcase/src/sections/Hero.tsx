import { useEffect, useRef, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import type { TrackData } from '@/data/track'

function fmt(sec: number) {
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

export default function Hero({ data }: { data: TrackData }) {
  const audioRef = useRef<HTMLAudioElement>(null)
  const [playing, setPlaying] = useState(false)
  const [cur, setCur] = useState(0)
  const [dur, setDur] = useState(0)

  useEffect(() => {
    const el = audioRef.current
    if (!el) return
    const onTime = () => setCur(el.currentTime)
    const onMeta = () => setDur(el.duration || 0)
    const onEnd = () => setPlaying(false)
    el.addEventListener('timeupdate', onTime)
    el.addEventListener('loadedmetadata', onMeta)
    el.addEventListener('ended', onEnd)
    return () => {
      el.removeEventListener('timeupdate', onTime)
      el.removeEventListener('loadedmetadata', onMeta)
      el.removeEventListener('ended', onEnd)
    }
  }, [])

  const toggle = () => {
    const el = audioRef.current
    if (!el) return
    if (playing) {
      el.pause()
      setPlaying(false)
    } else {
      void el.play()
      setPlaying(true)
    }
  }

  const seek = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = audioRef.current
    if (!el || !dur) return
    const rect = e.currentTarget.getBoundingClientRect()
    el.currentTime = ((e.clientX - rect.left) / rect.width) * dur
  }

  return (
    <header className="border-b border-border">
      <div className="mx-auto max-w-6xl px-6 pb-10 pt-14">
        <p className="mb-3 font-mono text-xs uppercase tracking-[0.3em] text-primary">
          MusAgent · 音乐工坊 — 创作过程全透明
        </p>
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div>
            <h1 className="text-5xl font-bold leading-tight tracking-tight">
              《{data.title}》
            </h1>
            <p className="mt-3 text-lg text-muted-foreground">
              {data.artist} · {data.genreLabel}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {data.tags.map((t) => (
                <Badge key={t} variant="secondary" className="font-normal">
                  {t}
                </Badge>
              ))}
            </div>
          </div>

          {/* 播放器 */}
          <div className="w-full max-w-md rounded-lg border border-border bg-card p-5">
            <div className="flex items-center gap-4">
              <Button
                onClick={toggle}
                size="lg"
                className="h-14 w-14 shrink-0 rounded-full p-0 text-xl"
                aria-label={playing ? '暂停' : '播放'}
              >
                {playing ? '❚❚' : '▶'}
              </Button>
              <div className="min-w-0 flex-1">
                <div
                  className="group h-2 w-full cursor-pointer rounded-full bg-muted"
                  onClick={seek}
                >
                  <div
                    className="h-full rounded-full bg-primary transition-[width]"
                    style={{ width: dur ? `${(cur / dur) * 100}%` : '0%' }}
                  />
                </div>
                <div className="mt-2 flex justify-between font-mono text-xs text-muted-foreground">
                  <span>{fmt(cur)}</span>
                  <span>{dur ? fmt(dur) : '--:--'}</span>
                </div>
              </div>
            </div>
            <Separator className="my-3" />
            <p className="text-xs text-muted-foreground">{data.audioNote}</p>
            <audio ref={audioRef} src={data.audioSrc} preload="metadata" />
          </div>
        </div>
      </div>
    </header>
  )
}
