import { Activity, Clock3, Coins, Hash, ListTree, RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import PipelineDiagram from '../components/PipelineDiagram'
import RunResult from '../components/RunResult'
import StageDetail from '../components/StageDetail'
import { Card, CardHeader, Empty, ErrorState, Loading, ModeBadge, PageHeader, RunStatusChip } from '../components/ui'
import { ago, isTerminal, ms, num, usd } from '../lib/format'
import { useApi, useReplay, useRun } from '../lib/hooks'
import type { Run, RunSummary } from '../lib/types'

export function ScenarioChecks({ run }: { run: Run }) {
  const s = run.scenario
  if (!s) return null
  return (
    <Card>
      <CardHeader title={`Test lab: ${s.title}`} subtitle="Expected against actual"
        right={s.passed === null ? <span className="chip bg-slate-50 text-slate-500 ring-slate-200">checking…</span>
          : <span data-testid="scenario-verdict" className={`chip ${s.passed ? 'bg-emerald-50 text-emerald-700 ring-emerald-200' : 'bg-rose-50 text-rose-700 ring-rose-200'}`}>{s.passed ? 'PASS' : 'FAIL'}</span>} />
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-slate-500"><tr><th className="px-5 py-2">Check</th><th className="px-3">Expected</th><th className="px-3">Actual</th><th className="px-5 text-right">Result</th></tr></thead>
          <tbody>
            {(s.checks ?? []).map((c) => (
              <tr key={c.check} className="border-t border-slate-100">
                <td className="px-5 py-2 text-slate-700">{c.check}</td>
                <td className="px-3 font-mono text-xs">{JSON.stringify(c.expected)}</td>
                <td className="px-3 font-mono text-xs">{JSON.stringify(c.actual)}</td>
                <td className={`px-5 text-right text-xs font-semibold ${c.pass ? 'text-emerald-600' : 'text-rose-600'}`}>{c.pass ? 'pass' : 'fail'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

function RunView({ runId }: { runId: string }) {
  const { run, error } = useRun(runId)
  const events = run?.events ?? []
  const { shown, restart, done } = useReplay(events.length)
  const [selected, setSelected] = useState<string | null>(null)
  if (error) return <ErrorState message={error} />
  if (!run) return <Loading label="Loading run" />
  const running = !isTerminal(run.status)
  const ev = selected ? run.events.find((e) => e.stage === selected) : undefined
  return (
    <div className="space-y-5" data-testid="trace-view">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="flex items-center justify-between p-4"><div><div className="label">Run</div><div className="font-mono text-sm">{run.run_id}</div></div><div className="flex flex-col items-end gap-1"><ModeBadge mode={run.mode} /><RunStatusChip status={run.status} /></div></Card>
        <Card className="flex items-center gap-3 p-4"><Clock3 className="size-5 text-brand-500" /><div><div className="label">Duration</div><div className="text-lg font-semibold">{ms(run.totals.duration_ms)}</div></div></Card>
        <Card className="flex items-center gap-3 p-4"><Hash className="size-5 text-brand-500" /><div><div className="label">Tokens</div><div className="text-lg font-semibold">{num(run.totals.tokens_in)} <span className="text-xs font-normal text-slate-500">in</span> / {num(run.totals.tokens_out)} <span className="text-xs font-normal text-slate-500">out</span></div></div></Card>
        <Card className="flex items-center gap-3 p-4"><Coins className="size-5 text-brand-500" /><div><div className="label">Cost {run.mode === 'MOCK' ? '(est., not billed)' : '(est.)'}</div><div className="text-lg font-semibold">{usd(run.totals.cost_usd)}</div></div></Card>
      </div>
      <div className="grid gap-5 xl:grid-cols-[1fr_400px]">
        <Card className="min-w-0 p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-sm font-semibold">Request flow</div>
              <div className="text-xs text-slate-500">{run.kind === 'question' ? 'Coverage question' : 'Claim intake'} · {run.input_preview}</div>
            </div>
            <button className="btn-ghost" onClick={restart} disabled={!done}><RotateCcw className="size-3.5" />Replay</button>
          </div>
          <PipelineDiagram events={events} shown={shown} running={running} selected={selected} onSelect={setSelected} backend={run.backend} />
          <p className="mt-3 text-xs text-slate-500">Click a stage to see its masked input and output, duration, tokens, cost, retrieved chunks, cache score, guardrail result, retries and validation.</p>
        </Card>
        <Card className="min-h-[420px] overflow-hidden xl:sticky xl:top-6 xl:max-h-[calc(100vh-3rem)]">
          {selected ? <StageDetail stageId={selected} ev={ev} onClose={() => setSelected(null)} /> : (
            <div className="flex h-full flex-col">
              <CardHeader title="Stage timeline" subtitle="Each stage writes one event" icon={<ListTree className="size-4" />} />
              <ol className="flex-1 divide-y divide-slate-100 overflow-y-auto">
                {run.events.slice(0, shown).map((e) => (
                  <li key={e.stage}>
                    <button className="flex w-full items-center gap-3 px-5 py-2.5 text-left hover:bg-slate-50" onClick={() => setSelected(e.stage)}>
                      <span className="w-7 font-mono text-xs font-semibold text-slate-500">{e.stage}</span>
                      <span className="flex-1 truncate text-sm">{e.name}</span>
                      <span className={`size-2 rounded-full ${e.status === 'ok' ? 'bg-emerald-500' : e.status === 'warn' ? 'bg-amber-500' : e.status === 'skipped' ? 'bg-slate-300' : 'bg-rose-500'}`} />
                      <span className="w-16 text-right font-mono text-[11px] text-slate-500">{ms(e.duration_ms)}</span>
                    </button>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </Card>
      </div>
      <ScenarioChecks run={run} />
      <Card>
        <CardHeader title="Result" subtitle={run.trace_id ? `trace ${run.trace_id}` : undefined} />
        <div className="p-5">{running ? <Loading label="Pipeline running" /> : <RunResult run={run} />}</div>
      </Card>
    </div>
  )
}

export default function Trace() {
  const { runId } = useParams()
  const nav = useNavigate()
  const { data: runs, error, loading } = useApi<RunSummary[]>('/api/runs?limit=30', [runId])
  return (
    <div>
      <PageHeader title="Pipeline trace" subtitle="The architecture as a live diagram. Each stage lights up as it runs." />
      <div className="grid gap-5 2xl:grid-cols-[260px_1fr]">
        <Card className="h-fit min-w-0 2xl:sticky 2xl:top-6">
          <CardHeader title="Recent runs" icon={<Activity className="size-4" />} />
          {loading && <Loading />}
          {error && <div className="p-4"><ErrorState message={error} /></div>}
          {runs && runs.length === 0 && <Empty title="No runs yet" hint="Ask a question in the Claims assistant or run a Test lab scenario." />}
          <ul className="flex gap-2 overflow-x-auto p-2 2xl:max-h-[70vh] 2xl:flex-col 2xl:overflow-y-auto">
            {runs?.map((r) => (
              <li key={r.run_id} className="min-w-56 2xl:min-w-0">
                <button onClick={() => nav(`/trace/${r.run_id}`)} className={`w-full rounded-xl p-2.5 text-left transition ${r.run_id === runId ? 'bg-brand-50 ring-1 ring-brand-200' : 'hover:bg-slate-50'}`}>
                  <div className="flex items-center justify-between gap-2"><span className="truncate text-xs font-medium">{r.scenario ?? (r.kind === 'question' ? 'Question' : 'Claim')}</span><RunStatusChip status={r.status} /></div>
                  <div className="mt-1 truncate text-[11px] text-slate-500">{r.input_preview}</div>
                  <div className="mt-1 flex justify-between text-[10px] text-slate-400"><span>{r.mode}</span><span>{ago(r.created_at)}</span></div>
                </button>
              </li>
            ))}
          </ul>
        </Card>
        <div className="min-w-0">
          {runId ? <RunView key={runId} runId={runId} /> : (
            <Card><Empty icon={<Activity className="size-6" />} title="Pick a run" hint="Choose a recent run, or start one from the Claims assistant or the Test lab." />
              <div className="flex justify-center gap-2 pb-8"><Link className="btn-primary" to="/copilot">Open Claims assistant</Link><Link className="btn-ghost" to="/test-lab">Test lab</Link></div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
