import { PowerOff, RefreshCw, ShieldCheck, Terminal } from 'lucide-react'
import { useEffect, useState } from 'react'
import PipelineDiagram from '../components/PipelineDiagram'
import StageDetail from '../components/StageDetail'
import { Card, CardHeader, CodeBlock, ErrorState, Loading, MockRibbon, Tabs } from '../components/ui'
import { inr, title } from '../lib/format'
import { useReplay } from '../lib/hooks'
import type { Dict, Run } from '../lib/types'
import Architecture from './Architecture'


function useSample() {
  const [data, setData] = useState<Dict | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    fetch('/sample/sample.json').then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.statusText)))).then(setData).catch((e: Error) => setError(e.message))
  }, [])
  return { data, error }
}

function SampleTrace({ run }: { run: Run }) {
  const { shown } = useReplay(run.events.length)
  const [sel, setSel] = useState<string | null>(null)
  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_380px]">
      <Card className="p-5">
        <div className="mb-3 text-sm font-semibold">Example trace (recorded, MOCK)</div>
        <PipelineDiagram events={run.events} shown={shown} running={false} selected={sel} onSelect={setSel} backend="local" />
        <div className="mt-4"><MockRibbon /></div>
        <div className="mt-3 text-sm text-slate-700">{String((run.result?.answer as Dict | undefined)?.answer ?? '')}</div>
      </Card>
      <Card className="overflow-hidden">{sel ? <StageDetail stageId={sel} ev={run.events.find((e) => e.stage === sel)} onClose={() => setSel(null)} /> : <div className="p-5 text-sm text-slate-500">Click a stage to inspect the recorded event.</div>}</Card>
    </div>
  )
}

export default function Stopped({ onRetry }: { onRetry: () => void }) {
  const [tab, setTab] = useState<'sample' | 'trace' | 'arch'>('trace')
  const { data, error } = useSample()
  return (
    <div className="min-h-screen bg-slate-50">
      <div className="bg-slate-950 text-white">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-4 px-4 py-5 sm:px-8">
          <div className="flex items-center gap-3">
            <div className="grid size-10 place-items-center rounded-xl bg-gradient-to-br from-brand-500 to-violet-500"><ShieldCheck className="size-5" /></div>
            <div><div className="font-semibold">Health Claim Copilot</div><div className="text-xs text-slate-400">Navya Health (fictional) · synthetic data</div></div>
          </div>
          <button className="btn bg-white/10 text-white ring-1 ring-white/20 hover:bg-white/20" onClick={onRetry}><RefreshCw className="size-4" />Check again</button>
        </div>
      </div>
      <div className="mx-auto max-w-[1400px] space-y-6 px-4 py-6 sm:px-8">
        <div className="flex flex-wrap items-start gap-4 rounded-2xl bg-white p-5 ring-1 ring-slate-200" data-testid="stopped-banner" role="status">
          <div className="grid size-11 place-items-center rounded-xl bg-rose-50 text-rose-600"><PowerOff className="size-5" /></div>
          <div className="flex-1">
            <h1 className="text-lg font-semibold">System is stopped, run scripts/start.sh</h1>
            <p className="mt-1 text-sm text-slate-600">The API is not reachable, so nothing is billing by the hour. You can still browse the architecture, a recorded trace and a bundled masked data sample.</p>
            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-950 px-2.5 py-1.5 font-mono text-slate-100"><Terminal className="size-3.5" />scripts/start.sh --hours 2</span>
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1.5 font-mono text-slate-700">make mock  # laptop, $0</span>
            </div>
          </div>
        </div>
        <Tabs value={tab} onChange={setTab} items={[{ id: 'trace', label: 'Example trace' }, { id: 'sample', label: 'Data sample' }, { id: 'arch', label: 'Architecture' }]} />
        {error && <ErrorState message={`Sample not bundled: ${error}`} />}
        {!data && !error && tab !== 'arch' && <Loading />}
        {data && tab === 'trace' && <SampleTrace run={data.example_run as Run} />}
        {data && tab === 'sample' && (
          <div className="grid gap-5 lg:grid-cols-2">
            <Card className="lg:col-span-2">
              <CardHeader title="Claims (sample)" subtitle={String(data.note)} />
              <div className="overflow-x-auto"><table className="w-full text-sm"><tbody>
                {(data.claims as Dict[]).map((c) => <tr key={c.claim_id} className="border-t border-slate-100"><td className="px-5 py-2 font-mono text-xs">{c.claim_id}</td><td className="px-3">{c.diagnosis}</td><td className="px-3 text-xs">{c.date_of_loss}</td><td className="px-3 text-right font-mono text-xs">{inr(c.bill_total)}</td><td className="px-5 text-xs text-slate-500">{(c.flags as string[]).map(title).join(', ')}</td></tr>)}
              </tbody></table></div>
            </Card>
            <Card><CardHeader title="Customers (masked)" /><div className="p-4"><CodeBlock text={JSON.stringify((data.customers as Dict[]).slice(0, 4), null, 1)} /></div></Card>
            <Card><CardHeader title="Policies (masked)" /><div className="p-4"><CodeBlock text={JSON.stringify((data.policies as Dict[]).slice(0, 4), null, 1)} /></div></Card>
          </div>
        )}
        {tab === 'arch' && <Architecture />}
      </div>
    </div>
  )
}
