import { CheckCircle2, FlaskConical, Loader2, Play, PlayCircle, XCircle } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { Card, ErrorState, Loading, PageHeader } from '../components/ui'
import { api } from '../lib/api'
import { isTerminal } from '../lib/format'
import { useApi } from '../lib/hooks'
import type { Run, Scenario } from '../lib/types'

interface Outcome { runId: string; run?: Run; error?: string }

export default function TestLab() {
  const { data, error, loading } = useApi<Scenario[]>('/api/scenarios')
  const [out, setOut] = useState<Record<string, Outcome>>({})
  const timers = useRef<ReturnType<typeof setTimeout>[]>([])
  useEffect(() => () => timers.current.forEach(clearTimeout), [])

  const poll = useCallback((sid: string, runId: string) => {
    const tick = async () => {
      try {
        const run = await api.get<Run>(`/api/runs/${runId}`)
        setOut((o) => ({ ...o, [sid]: { runId, run } }))
        if (!isTerminal(run.status) || run.scenario?.checks === null) timers.current.push(setTimeout(() => void tick(), 500))
      } catch (e) { setOut((o) => ({ ...o, [sid]: { runId, error: (e as Error).message } })) }
    }
    void tick()
  }, [])

  const runOne = useCallback(async (sid: string) => {
    setOut((o) => ({ ...o, [sid]: { runId: '' } }))
    try {
      const r = await api.post<{ run_id: string }>(`/api/scenarios/${sid}/run`)
      poll(sid, r.run_id)
    } catch (e) { setOut((o) => ({ ...o, [sid]: { runId: '', error: (e as Error).message } })) }
  }, [poll])

  const runAll = async () => { for (const s of data ?? []) if (s.available) { await runOne(s.id); await new Promise((r) => setTimeout(r, 150)) } }

  const results = Object.values(out).filter((o) => o.run?.scenario?.passed !== null && o.run?.scenario?.passed !== undefined)
  const passed = results.filter((o) => o.run?.scenario?.passed).length

  return (
    <div>
      <PageHeader title="Test lab" subtitle="One-click scenarios. Each runs the real pipeline and checks expected against actual. Nothing here is hard-coded to pass."
        right={<div className="flex items-center gap-3">
          {results.length > 0 && <span className="text-sm text-slate-600" data-testid="testlab-summary"><b className="text-emerald-600">{passed}</b> / {results.length} passed</span>}
          <button className="btn-primary" onClick={() => void runAll()} disabled={!data}><PlayCircle className="size-4" />Run all</button>
        </div>} />
      {loading && <Loading />}
      {error && <ErrorState message={error} />}
      <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
        {data?.map((s) => {
          const o = out[s.id]
          const sc = o?.run?.scenario
          const pending = o && !o.error && (sc?.passed === null || sc?.passed === undefined)
          const ring = sc?.passed === true ? 'ring-emerald-300' : sc?.passed === false ? 'ring-rose-300' : ''
          return (
            <Card key={s.id} className={`flex flex-col p-5 ${ring}`}>
              <div className="flex items-start justify-between gap-3" data-testid={`scenario-${s.id}`}>
                <div className="flex items-start gap-3">
                  <div className="grid size-9 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-600"><FlaskConical className="size-4" /></div>
                  <div><h3 className="text-sm font-semibold">{s.title}</h3><p className="mt-0.5 text-xs text-slate-500">{s.description}</p></div>
                </div>
                {sc?.passed === true && <CheckCircle2 className="size-6 shrink-0 text-emerald-500" data-testid="pass" />}
                {sc?.passed === false && <XCircle className="size-6 shrink-0 text-rose-500" data-testid="fail" />}
                {pending && <Loader2 className="size-5 shrink-0 animate-spin text-brand-500" />}
              </div>
              <div className="mt-3 flex-1">
                {sc?.checks ? (
                  <ul className="space-y-1">
                    {sc.checks.map((c) => (
                      <li key={c.check} className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-2 py-1 text-xs">
                        <span className="text-slate-600">{c.check}</span>
                        <span className={`font-mono ${c.pass ? 'text-emerald-600' : 'text-rose-600'}`} title={`expected ${JSON.stringify(c.expected)}`}>{JSON.stringify(c.actual)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <ul className="space-y-1">{s.expectations.map((e) => <li key={e} className="flex items-center gap-2 text-xs text-slate-500"><span className="size-1.5 rounded-full bg-slate-300" />{e}</li>)}</ul>
                )}
                {o?.error && <div className="mt-2 text-xs text-rose-600">{o.error}</div>}
              </div>
              <div className="mt-4 flex items-center justify-between">
                {s.available ? <button className="btn-ghost" onClick={() => void runOne(s.id)} disabled={Boolean(pending)} data-testid={`run-${s.id}`}><Play className="size-3.5" />Run</button>
                  : <span className="text-xs text-slate-400">Needs test switches (off in this environment)</span>}
                {o?.runId && <Link to={`/trace/${o.runId}`} className="text-xs font-medium text-brand-600 hover:underline">View trace →</Link>}
              </div>
            </Card>
          )
        })}
      </div>
    </div>
  )
}
