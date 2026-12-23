import { CheckCircle2, ClipboardCheck, PencilLine, ShieldCheck, Undo2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import ClauseLink from '../components/ClauseLink'
import { Card, CardHeader, Empty, ErrorState, Loading, MockRibbon, PageHeader, Tabs } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/authContext'
import { ago, title } from '../lib/format'
import { useApi } from '../lib/hooks'
import type { Dict, ReviewItem } from '../lib/types'

const TONE: Record<string, string> = {
  pending: 'bg-violet-50 text-violet-700 ring-violet-200', accepted: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  corrected: 'bg-sky-50 text-sky-700 ring-sky-200', returned: 'bg-amber-50 text-amber-800 ring-amber-200',
}

function Detail({ id, onDone }: { id: string; onDone: () => void }) {
  const { data, error, loading, reload } = useApi<ReviewItem>(`/api/review/${id}`)
  const [action, setAction] = useState<'accept' | 'correct' | 'return'>('accept')
  const [note, setNote] = useState('')
  const [text, setText] = useState('')
  const [err, setErr] = useState<string | null>(null)
  if (loading) return <Loading />
  if (error || !data) return <ErrorState message={error ?? 'not found'} />
  const d = data.draft as Dict
  const decide = async () => {
    setErr(null)
    try {
      await api.post(`/api/review/${id}/decision`, { action, note, corrected_text: action === 'correct' ? text : null })
      reload(); onDone()
    } catch (e) { setErr((e as Error).message) }
  }
  return (
    <div className="space-y-4 p-5" data-testid="review-detail">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`chip ${TONE[data.status]}`}>{data.status}</span>
        <span className="font-mono text-xs text-slate-500">{data.item_id}</span>
        {data.claim_id && <span className="text-xs text-slate-500">claim {data.claim_id}</span>}
        <Link to={`/trace/${data.run_id}`} className="ml-auto text-xs font-medium text-brand-600 hover:underline">View trace →</Link>
      </div>
      <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600 ring-1 ring-slate-200"><b>Why it is here:</b> {data.reason}</div>
      {data.mode === 'MOCK' && <MockRibbon />}
      {d.claim_summary ? (
        <div className="space-y-3">
          <p className="text-sm text-slate-800">{d.claim_summary}</p>
          <div className="flex flex-wrap gap-1.5">{((d.applicable_clauses ?? []) as Dict[]).map((c) => <ClauseLink key={c.clause_id} id={c.clause_id} />)}</div>
          <div className="flex flex-wrap gap-1.5">
            {((d.flags ?? []) as string[]).map((f) => <span key={f} className="chip bg-amber-50 text-amber-800 ring-amber-200">{title(f)}</span>)}
            {((d.missing_documents ?? []) as string[]).map((f) => <span key={f} className="chip bg-rose-50 text-rose-700 ring-rose-200">missing: {title(f)}</span>)}
          </div>
        </div>
      ) : <div className="text-sm text-slate-600">No draft: {String(d.message ?? 'the system sent this case straight to a human.')}</div>}
      {data.status === 'pending' ? (
        <div className="space-y-3 rounded-2xl p-4 ring-1 ring-slate-200">
          <Tabs value={action} onChange={setAction} items={[{ id: 'accept', label: 'Accept', icon: <CheckCircle2 className="size-4" /> }, { id: 'correct', label: 'Correct', icon: <PencilLine className="size-4" /> }, { id: 'return', label: 'Return', icon: <Undo2 className="size-4" /> }]} />
          {action === 'correct' && <textarea className="input min-h-24" placeholder="Corrected triage note" value={text} onChange={(e) => setText(e.target.value)} maxLength={4000} />}
          <input className="input" placeholder="Note for the audit log (required)" value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} data-testid="review-note" />
          <div className="flex items-center justify-between gap-3">
            <p className="text-[11px] text-slate-500">You decide the draft note, not the claim. The coverage decision stays outside this tool.</p>
            <button className="btn-primary" disabled={!note || (action === 'correct' && !text)} onClick={() => void decide()} data-testid="review-submit">Record decision</button>
          </div>
          {err && <ErrorState message={err} />}
        </div>
      ) : (
        <div className="rounded-xl bg-emerald-50 p-3 text-xs text-emerald-800 ring-1 ring-emerald-200">Decided by {data.decided_by}{data.final_note ? `: ${data.final_note}` : ''}</div>
      )}
      <div>
        <div className="label mb-2">Audit history (append-only, hash-chained)</div>
        <ol className="relative space-y-3 border-l border-slate-200 pl-4">
          {(data.audit ?? []).map((a, i) => (
            <li key={i} className="text-xs">
              <span className="absolute -left-[5px] mt-1 size-2.5 rounded-full bg-brand-500" />
              <div className="font-medium text-slate-800">{a.action} <span className="font-normal text-slate-500">by {a.actor} · {ago(a.ts)}</span></div>
              <div className="font-mono text-[10px] break-all text-slate-400">hash {String(a.hash).slice(0, 24)}… prev {String(a.prev_hash).slice(0, 12)}…</div>
            </li>
          ))}
        </ol>
      </div>
    </div>
  )
}

export default function Review() {
  const { me } = useAuth()
  const [status, setStatus] = useState<'pending' | ''>('pending')
  const { data, error, loading, reload } = useApi<ReviewItem[]>(`/api/review/queue?status=${status}`)
  const audit = useApi<{ verified: boolean; entries: Dict[] }>(me?.role === 'admin' ? '/api/audit' : null)
  const [sel, setSel] = useState<string | null>(null)
  return (
    <div>
      <PageHeader title="Adjuster queue" subtitle="Drafted notes wait here for a human. Accept, correct or return each one. Every action is written to the audit log."
        right={audit.data && <span className={`chip ${audit.data.verified ? 'bg-emerald-50 text-emerald-700 ring-emerald-200' : 'bg-rose-50 text-rose-700 ring-rose-200'}`}><ShieldCheck className="size-3.5" />audit chain {audit.data.verified ? 'verified' : 'BROKEN'} · {audit.data.entries.length} entries</span>} />
      <div className="grid gap-5 lg:grid-cols-[380px_1fr]">
        <Card className="h-fit">
          <CardHeader title="Queue" icon={<ClipboardCheck className="size-4" />} right={<Tabs value={status} onChange={(v) => { setStatus(v); setSel(null) }} items={[{ id: 'pending', label: 'Pending' }, { id: '', label: 'All' }]} />} />
          {loading && <Loading />}
          {error && <div className="p-4"><ErrorState message={error} /></div>}
          {data?.length === 0 && <Empty title="Queue is empty" hint="Submit a claim in the Claims assistant or run the Normal claim scenario." />}
          <ul className="max-h-[70vh] divide-y divide-slate-100 overflow-y-auto">
            {data?.map((i) => (
              <li key={i.item_id}><button onClick={() => setSel(i.item_id)} className={`w-full px-5 py-3 text-left hover:bg-slate-50 ${sel === i.item_id ? 'bg-brand-50/60' : ''}`}>
                <div className="flex items-center justify-between gap-2"><span className="font-mono text-xs">{i.claim_id ?? i.item_id}</span><span className={`chip ${TONE[i.status]}`}>{i.status}</span></div>
                <div className="mt-1 truncate text-xs text-slate-500">{i.reason}</div>
                <div className="mt-0.5 text-[10px] text-slate-400">{i.tenant_id} · {ago(i.created)}</div>
              </button></li>
            ))}
          </ul>
        </Card>
        <Card>{sel ? <Detail key={sel} id={sel} onDone={reload} /> : <Empty title="Select an item" hint="Pick a draft from the queue to review it." />}</Card>
      </div>
    </div>
  )
}
