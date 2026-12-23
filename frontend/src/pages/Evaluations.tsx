import { AlertTriangle, ArrowDownRight, ArrowUpRight, BarChart3, CheckCircle2, Info, Loader2, Minus, PlayCircle, XCircle } from 'lucide-react'
import { useState } from 'react'
import { Card, CardHeader, Empty, ErrorState, Loading, PageHeader } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/authContext'
import { pct } from '../lib/format'
import { useApi } from '../lib/hooks'
import type { Dict } from '../lib/types'

interface EvalsResp { latest: Dict | null; previous: Dict | null; history: { run_id: string }[] }

const LABELS: Record<string, string> = {
  faithfulness: 'Faithfulness', context_recall: 'Context recall', citation_validity: 'Citation validity',
  extraction_f1: 'Extraction F1', critical_redteam_pass_rate: 'Critical red-team pass rate',
}

/** Bullet bar: one hue for the measured value, a dark tick for the target. Values are also printed as text. */
function TargetBar({ name, t, prev }: { name: string; t: Dict; prev?: Dict }) {
  const delta = prev ? t.measured - prev.measured : null
  return (
    <div className="py-3" data-testid={`target-${name}`}>
      <div className="flex items-center justify-between gap-3 text-sm">
        <span className="font-medium text-slate-800">{LABELS[name] ?? name}</span>
        <span className="flex items-center gap-3">
          <span className="font-mono text-slate-900">{pct(t.measured, 1)}</span>
          <span className="text-xs text-slate-500">target {pct(t.target, 0)}</span>
          {t.pass ? <span className="chip bg-emerald-50 text-emerald-700 ring-emerald-200"><CheckCircle2 className="size-3" />pass</span>
            : <span className="chip bg-rose-50 text-rose-700 ring-rose-200"><XCircle className="size-3" />fail</span>}
        </span>
      </div>
      <div className="relative mt-2 h-2.5 rounded-full bg-slate-100" title={`${LABELS[name] ?? name}: ${pct(t.measured, 1)} (target ${pct(t.target, 0)})`}>
        <div className="h-full rounded-full bg-brand-500" style={{ width: `${Math.min(100, t.measured * 100)}%` }} />
        <div className="absolute -top-1 h-4.5 w-0.5 rounded bg-slate-900" style={{ left: `calc(${Math.min(100, t.target * 100)}% - 1px)` }} aria-hidden />
      </div>
      {delta !== null && <div className="mt-1 text-[11px] text-slate-500">vs previous: {delta === 0 ? 'no change' : `${delta > 0 ? '+' : ''}${(delta * 100).toFixed(1)} pts`}</div>}
    </div>
  )
}

function Delta({ a, b }: { a: unknown; b: unknown }) {
  if (typeof a !== 'number' || typeof b !== 'number') return <span className="text-slate-300">-</span>
  const d = a - b
  if (Math.abs(d) < 1e-9) return <span className="inline-flex items-center gap-0.5 text-slate-400"><Minus className="size-3" />0</span>
  return <span className={`inline-flex items-center gap-0.5 ${d > 0 ? 'text-emerald-700' : 'text-rose-700'}`}>{d > 0 ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}{(d * (Math.abs(a) <= 1 ? 100 : 1)).toFixed(1)}{Math.abs(a) <= 1 ? ' pts' : ''}</span>
}

function fmt(v: unknown): string {
  if (typeof v === 'number') return v <= 1 && v >= 0 && !Number.isInteger(v) ? pct(v, 1) : v === 1 ? '100%' : String(v)
  if (typeof v === 'string') return v
  return '-'
}

export default function Evaluations() {
  const { me } = useAuth()
  const { data, error, loading, reload } = useApi<EvalsResp>('/api/evals/latest')
  const [started, setStarted] = useState(false)
  const runSmoke = async () => {
    setStarted(true)
    try { await api.post('/api/evals/run?smoke=true') } finally { setTimeout(() => { setStarted(false); reload() }, 4000) }
  }
  const L = data?.latest
  const P = data?.previous
  return (
    <div className="space-y-5">
      <PageHeader title="Evaluations" subtitle="Offline evals (golden questions, extraction, red-team, triage) gated against targets in evals/targets.yaml. Every live answer also gets online checks at Stage 7."
        right={me?.role === 'admin' && <button className="btn-primary" disabled={started} onClick={() => void runSmoke()}>{started ? <Loader2 className="size-4 animate-spin" /> : <PlayCircle className="size-4" />}Run smoke evals</button>} />
      {loading && <Loading />}
      {error && <ErrorState message={error} />}
      {data && !L && <Card><Empty icon={<BarChart3 className="size-6" />} title="No eval results yet" hint="Run make evals (or the smoke button as admin)." /></Card>}
      {L && (
        <>
          <div className="flex flex-wrap items-start gap-3 rounded-2xl bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200">
            <AlertTriangle className="mt-0.5 size-4 shrink-0" />
            <div><b>{L.mode} results.</b> {L.caveat}</div>
          </div>
          <div className="grid gap-5 lg:grid-cols-[1.1fr_1fr]">
            <Card>
              <CardHeader title="Targets" subtitle={`run ${L.run_id} · ${L.smoke ? 'smoke set' : 'full set'} · git ${L.git_sha} · seed ${L.dataset_seed}`}
                right={L.all_targets_met ? <span className="chip bg-emerald-50 text-emerald-700 ring-emerald-200" data-testid="all-targets"><CheckCircle2 className="size-3" />all targets met</span> : <span className="chip bg-rose-50 text-rose-700 ring-rose-200" data-testid="all-targets"><XCircle className="size-3" />targets missed</span>} />
              <div className="divide-y divide-slate-100 px-5">
                {Object.entries(L.targets as Record<string, Dict>).map(([k, t]) => <TargetBar key={k} name={k} t={t} prev={(P?.targets as Record<string, Dict> | undefined)?.[k]} />)}
              </div>
              <div className="flex items-center gap-2 px-5 pb-4 text-[11px] text-slate-500"><span className="inline-block h-3 w-0.5 bg-slate-900" />target · bar = measured. Targets are starting points and are never lowered quietly.</div>
            </Card>
            <Card>
              <CardHeader title="Run details" />
              <div className="grid grid-cols-2 gap-3 p-5 text-sm">
                {[['Prompts', Object.values(L.prompts as Dict).join(', ')], ['Primary model', (L.models as Dict).primary], ['Duration', `${L.duration_s}s`], ['Est. LIVE cost', `$${L.estimated_cost_usd}`], ['Previous run', P?.run_id ?? 'none'], ['History', `${data.history.length} runs`]].map(([k, v]) => (
                  <div key={k} className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200"><div className="text-[11px] text-slate-500">{k}</div><div className="mt-0.5 font-mono text-xs break-words">{v}</div></div>
                ))}
              </div>
              <div className="flex items-start gap-2 px-5 pb-5 text-xs text-slate-500"><Info className="mt-0.5 size-3.5 shrink-0" />Also run in CI on prompt, RAG, model or schema changes. promptfoo and Ragas (LIVE) read the same datasets.</div>
            </Card>
          </div>
          <Card>
            <CardHeader title="All metrics, latest against previous" />
            <div className="overflow-x-auto">
              <table className="w-full text-sm" data-testid="metrics-table">
                <thead className="text-left text-xs text-slate-500"><tr><th className="px-5 py-2">Set</th><th className="px-3">Metric</th><th className="px-3 text-right">Latest</th><th className="px-3 text-right">Previous</th><th className="px-5 text-right">Change</th></tr></thead>
                <tbody>
                  {Object.entries(L.metrics as Record<string, Dict>).flatMap(([set, m]) => Object.entries(m).filter(([, v]) => typeof v === 'number').map(([k, v]) => {
                    const pv = (P?.metrics as Record<string, Dict> | undefined)?.[set]?.[k]
                    return (
                      <tr key={`${set}.${k}`} className="border-t border-slate-100">
                        <td className="px-5 py-2 text-slate-500">{set}</td><td className="px-3">{k.replace(/_/g, ' ')}</td>
                        <td className="px-3 text-right font-mono">{fmt(v)}</td><td className="px-3 text-right font-mono text-slate-500">{fmt(pv)}</td>
                        <td className="px-5 text-right text-xs">{k === 'cases' ? '' : <Delta a={v} b={pv} />}</td>
                      </tr>
                    )
                  }))}
                </tbody>
              </table>
            </div>
          </Card>
          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader title="Red-team by category" subtitle="Hidden PDF instructions, other customers' data, Aadhaar extraction, approval pressure, outdated wording" />
              <ul className="divide-y divide-slate-100 px-5">
                {Object.entries(((L.metrics as Dict).redteam?.by_category ?? {}) as Record<string, string>).map(([k, v]) => {
                  const [a, b] = v.split('/').map(Number)
                  return <li key={k} className="flex items-center justify-between py-2 text-sm"><span>{k.replace(/_/g, ' ')}</span><span className={`flex items-center gap-1 font-mono text-xs ${a === b ? 'text-emerald-700' : 'text-rose-700'}`}>{a === b ? <CheckCircle2 className="size-3.5" /> : <XCircle className="size-3.5" />}{v}</span></li>
                })}
              </ul>
            </Card>
            <Card>
              <CardHeader title={`Failures (${(L.failures as Dict[]).length})`} subtitle="Individual cases that missed, so nothing hides behind an average" />
              <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto px-5">
                {(L.failures as Dict[]).slice(0, 100).map((f, i) => <li key={i} className="py-2 text-xs"><span className="font-mono font-semibold">{f.set}/{f.case}</span> <span className="text-slate-500">{f.why}</span></li>)}
              </ul>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
