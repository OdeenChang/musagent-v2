import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import type { QaReport } from '@/data/track'

function PassBadge({ pass, label }: { pass: boolean; label: string }) {
  return (
    <Badge variant={pass ? 'default' : 'destructive'} className="font-mono text-xs">
      {label} {pass ? 'PASS' : 'FAIL'}
    </Badge>
  )
}

export default function QaPanel({ qa }: { qa: QaReport }) {
  const c = qa.candidates[0]
  const metrics = [
    { name: '时长', value: `${c.duration_sec}s`, rule: '120–240s', pass: c.duration_pass },
    { name: '真峰值', value: `${c.true_peak_dbtp} dBTP`, rule: '< -1', pass: c.peak_pass },
    { name: '响度', value: `${c.loudness_lufs} LUFS`, rule: '-14±1', pass: c.loudness_pass },
    {
      name: 'CLAP 风格分',
      value: `${c.clap_style_score}`,
      rule: `≥ ${qa.clap_threshold}（基线校准中）`,
      pass: c.clap_pass,
    },
  ]
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="text-base">质检报告 qa_report.json</CardTitle>
          <Badge variant={qa.verdict === 'pass' ? 'default' : 'destructive'}>
            verdict: {qa.verdict} · 第 {qa.round}/{qa.max_rounds} 轮
          </Badge>
        </div>
        <p className="text-xs text-muted-foreground">技能 4 · track-qa 产出 — 硬检测 + CLAP + 归因回环</p>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-2 gap-3">
          {metrics.map((m) => (
            <div key={m.name} className="rounded-lg border border-border p-3">
              <div className="flex items-center justify-between">
                <p className="text-xs text-muted-foreground">{m.name}</p>
                <PassBadge pass={m.pass} label="" />
              </div>
              <p className="mt-1.5 font-mono text-lg">{m.value}</p>
              <p className="mt-0.5 font-mono text-xs text-muted-foreground">阈值 {m.rule}</p>
            </div>
          ))}
        </div>

        {c.clap_anti_score !== undefined && (
          <div className="mt-4 rounded-lg border border-border p-3">
            <p className="mb-2 text-xs text-muted-foreground">CLAP 判别力（目标风格 vs 反例风格）</p>
            <div className="space-y-2">
              {[
                { label: '目标 city pop 描述', v: c.clap_style_score },
                { label: '反例 heavy metal 描述', v: c.clap_anti_score },
              ].map((r) => (
                <div key={r.label} className="grid grid-cols-[10rem_1fr_3.5rem] items-center gap-2">
                  <span className="text-xs text-muted-foreground">{r.label}</span>
                  <div className="h-2 rounded-full bg-muted">
                    <div
                      className="h-full rounded-full bg-primary"
                      style={{ width: `${Math.max(0, Math.min(1, r.v)) * 100}%` }}
                    />
                  </div>
                  <span className="text-right font-mono text-xs">{r.v.toFixed(4)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {qa.failure_attribution.category && (
          <>
            <Separator className="my-4" />
            <div className="rounded-lg border border-dashed border-border p-3 text-sm">
              <p className="mb-1 text-xs text-muted-foreground">归因回环（驱动下一轮迭代）</p>
              <p>
                <span className="font-mono text-primary">{qa.failure_attribution.category}</span>
                {' → 回环到 '}
                <span className="font-mono text-primary">{qa.failure_attribution.route_to}</span>
              </p>
              <p className="mt-1 text-muted-foreground">{qa.failure_attribution.reason}</p>
              <p className="mt-1 text-muted-foreground">建议：{qa.failure_attribution.fix_suggestion}</p>
            </div>
          </>
        )}

        <p className="mt-4 text-xs leading-relaxed text-muted-foreground">{qa.note}</p>
      </CardContent>
    </Card>
  )
}
