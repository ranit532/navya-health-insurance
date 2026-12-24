import { Activity, ArrowRight, Coins, Cpu, Database, Gauge, Power, Server, Timer, Zap } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { Card, CardHeader, Empty, ErrorState, Loading, Meter, ModeBadge, PageHeader, RunStatusChip, Stat } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/authContext'
import { ago, num, usd } from '../lib/format'
import { useApi } from '../lib/hooks'
import { STAGES } from '../lib/stages'
import type { RunSummary, SystemStatus } from '../lib/types'

function uptime(s: number): string {
  const h = Math.floor(s / 3600); const m = Math.floor((s % 3600) / 60)
  return h > 0 ? `${h}h ${m}m` : `${m}m`
}

export default function Overview() {
  const { me } = useAuth()
  const status = useApi<SystemStatus>('/api/system/status')
  const runs = useApi<RunSummary[]>('/api/runs?limit=8')
  const [busy, setBusy] = useState(false)
  const s = status.data
  const toggleKill = async () => {
    if (!s) return
    setBusy(true)
    try { await api.post('/api/system/kill-switch', { on: !s.kill_switch }); status.reload() } finally { setBusy(false) }
  }
  return (
    <div className="space-y-6">
      <PageHeader title={`Welcome, ${me?.name.split(' (')[0] ?? ''}`} subtitle="Claims intake and coverage. The assistant drafts and cites the policy wording. A human adjuster decides every claim."
        right={s && <div className="flex items-center gap-2"><ModeBadge mode={s.backend === 'MOCK' ? 'MOCK_BACKEND' : 'AWS'} size="lg" /><span className="chip bg-emerald-50 text-emerald-700 ring-emerald-200"><span className="size-1.5 animate-pulse rounded-full bg-emerald-500" />running</span></div>} />
      {status.loading && <Loading />}
      {status.error && <ErrorState message={status.error} onRetry={status.reload} />}
      {s && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="System" value={s.backend === 'MOCK' ? 'Local MOCK' : 'AWS'} hint={`${s.region} · up ${uptime(s.uptime_s)}`} icon={<Server className="size-5" />} tone="brand" />
            <Stat label="Time left" value={s.time_left_s === null ? 'no limit' : uptime(s.time_left_s)} hint={s.auto_stop_at ? `auto-stop at ${s.auto_stop_at}` : 'Laptop run: no hourly AWS cost'} icon={<Timer className="size-5" />} tone="amber" />
            <Stat label="Today's runs" value={num(s.today.runs)} hint={`${num(s.today.tokens)} tokens`} icon={<Activity className="size-5" />} tone="emerald" />
            <Stat label="Today's cost" value={usd(s.today.cost_usd)} hint={s.backend === 'MOCK' ? 'estimated, not billed (MOCK)' : 'estimated'} icon={<Coins className="size-5" />} tone="rose" />
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card>
              <CardHeader title="Tenant token budget" subtitle="Checked by the gateway before every LLM call" icon={<Gauge className="size-4" />} />
              <div className="space-y-3 p-5">
                <div className="flex items-end justify-between"><span className="text-2xl font-semibold">{num(s.tenant_tokens_used_today)}</span><span className="text-xs text-slate-500">of {num(s.tenant_daily_budget)} / day</span></div>
                <Meter value={s.tenant_tokens_used_today} max={s.tenant_daily_budget} tone={s.tenant_tokens_used_today / s.tenant_daily_budget > 0.8 ? 'rose' : 'brand'} />
                <div className="flex items-center justify-between rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200">
                  <div className="flex items-center gap-2 text-sm"><Power className={`size-4 ${s.kill_switch ? 'text-rose-600' : 'text-emerald-600'}`} />Kill switch <b>{s.kill_switch ? 'ON: LLM calls refused' : 'off'}</b></div>
                  {me?.role === 'admin' && <button data-testid="kill-switch" className={s.kill_switch ? 'btn-ghost' : 'btn-danger'} disabled={busy} onClick={() => void toggleKill()}>{s.kill_switch ? 'Turn off' : 'Turn on'}</button>}
                </div>
              </div>
            </Card>
            <Card>
              <CardHeader title="Models (in.* India profiles)" icon={<Cpu className="size-4" />} />
              <div className="divide-y divide-slate-100 px-5">
                {[['Primary', s.models.primary], ['Challenger / judge', s.models.challenger], ['Cheap tasks', s.models.cheap]].map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between py-3 text-sm"><span className="text-slate-500">{k}</span><span className="font-mono text-xs">{v}</span></div>
                ))}
                <div className="py-3 text-xs text-slate-500">{s.backend === 'MOCK' ? 'MOCK: a fake model answers. Every output starts with [MOCK].' : 'Bedrock Converse with structured output.'}</div>
              </div>
            </Card>
            <Card>
              <CardHeader title="Semantic cache" subtitle="General questions only, per tenant partition" icon={<Database className="size-4" />} />
              <div className="grid grid-cols-3 gap-2 p-5 text-center">
                {[['Partitions', s.cache.partitions], ['Entries', s.cache.entries], ['Hits', s.cache.hits]].map(([k, v]) => (
                  <div key={k} className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200"><div className="text-xl font-semibold">{v}</div><div className="text-[11px] text-slate-500">{k}</div></div>
                ))}
                <div className="col-span-3 mt-1 flex items-center justify-center gap-1 text-xs text-slate-500"><Zap className="size-3" />similarity threshold 0.95</div>
              </div>
            </Card>
          </div>
        </>
      )}
      <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
        <Card>
          <CardHeader title="Recent runs" right={<Link to="/trace" className="text-xs font-medium text-brand-600 hover:underline">All traces</Link>} icon={<Activity className="size-4" />} />
          {runs.loading && <Loading />}
          {runs.data?.length === 0 && <Empty title="No runs yet" hint="Try the Claims assistant or a Test lab scenario." />}
          <ul className="divide-y divide-slate-100">
            {runs.data?.map((r) => (
              <li key={r.run_id}><Link to={`/trace/${r.run_id}`} className="flex items-center gap-3 px-5 py-3 hover:bg-slate-50">
                <ModeBadge mode={r.mode} /><span className="flex-1 truncate text-sm">{r.scenario ? `Scenario: ${r.scenario}` : r.input_preview}</span>
                <RunStatusChip status={r.status} /><span className="w-16 text-right text-[11px] text-slate-400">{ago(r.created_at)}</span>
              </Link></li>
            ))}
          </ul>
        </Card>
        <Card>
          <CardHeader title="Pipeline stages" subtitle="Same numbers in code, traces, UI and diagrams" />
          <ul className="grid grid-cols-1 gap-1 p-3 sm:grid-cols-2">
            {STAGES.map((st) => (
              <li key={st.id} className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm"><span className="w-7 rounded bg-slate-100 text-center font-mono text-[11px] font-semibold">{st.id}</span>{st.name}</li>
            ))}
          </ul>
          <div className="px-5 pb-5"><Link to="/copilot" className="btn-primary w-full">Start a run <ArrowRight className="size-4" /></Link></div>
        </Card>
      </div>
    </div>
  )
}
