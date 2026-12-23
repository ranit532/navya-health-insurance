import { FileUp, HelpCircle, Loader2, Paperclip, Send, Stethoscope, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import PipelineDiagram from '../components/PipelineDiagram'
import RunResult from '../components/RunResult'
import { Card, CardHeader, ErrorState, ModeBadge, PageHeader, RunStatusChip, Tabs } from '../components/ui'
import { api } from '../lib/api'
import { isTerminal, usd } from '../lib/format'
import { useApi, useReplay, useRun } from '../lib/hooks'
import type { Dict, Page } from '../lib/types'

type Kind = 'question' | 'claim_intake'
type ReqMode = 'DRY_RUN' | 'LIVE'

const SAMPLE_QUESTIONS = [
  'What is the room rent limit?',
  'How long is the waiting period for cataract surgery?',
  'Is there a co-payment for insured persons above 60?',
  'Are pre-existing diseases covered, and after how long?',
]

interface Upload { upload_id: string; status: string; pages: number; doc_type: string; name: string }

function LiveRun({ runId }: { runId: string }) {
  const { run, error } = useRun(runId)
  const events = run?.events ?? []
  const { shown, done } = useReplay(events.length, 140)
  if (error) return <ErrorState message={error} />
  if (!run) return <div className="flex items-center gap-2 p-5 text-sm text-slate-500"><Loader2 className="size-4 animate-spin" />Starting run…</div>
  return (
    <div className="space-y-4" data-testid="copilot-run">
      <div className="flex flex-wrap items-center gap-2">
        <ModeBadge mode={run.mode} /><RunStatusChip status={run.status} />
        <span className="font-mono text-xs text-slate-500">{run.run_id}</span>
        <span className="text-xs text-slate-500">· {usd(run.totals.cost_usd)} est.</span>
        <Link to={`/trace/${run.run_id}`} className="ml-auto text-xs font-medium text-brand-600 hover:underline" data-testid="open-trace">Open full trace →</Link>
      </div>
      <PipelineDiagram events={events} shown={shown} running={!isTerminal(run.status)} selected={null} onSelect={() => undefined} backend={run.backend} />
      {isTerminal(run.status) && done && <RunResult run={run} />}
    </div>
  )
}

export default function Copilot() {
  const [kind, setKind] = useState<Kind>('question')
  const [mode, setMode] = useState<ReqMode>('DRY_RUN')
  const [message, setMessage] = useState(SAMPLE_QUESTIONS[0])
  const [product, setProduct] = useState<'ARO' | 'FAM' | 'SEN'>('ARO')
  const [dateOfLoss, setDateOfLoss] = useState('')
  const [claimId, setClaimId] = useState('')
  const [policyId, setPolicyId] = useState('')
  const [uploads, setUploads] = useState<Upload[]>([])
  const [docType, setDocType] = useState('discharge_summary')
  const [runId, setRunId] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const claims = useApi<Page<Dict>>(kind === 'claim_intake' ? '/api/claims?limit=50' : null, [kind])
  const policies = useApi<Page<Dict>>(kind === 'claim_intake' ? '/api/policies?limit=50' : null, [kind])
  const claim = useApi<Dict>(claimId ? `/api/claims/${claimId}` : null, [claimId])

  const changeKind = (k: Kind) => {
    setKind(k); setRunId(null)
    if (k === 'claim_intake' && SAMPLE_QUESTIONS.includes(message)) setMessage('Please help me file my hospitalisation claim. Documents attached.')
    if (k === 'question' && message.startsWith('Please help me file')) setMessage(SAMPLE_QUESTIONS[0])
  }

  const docs = useMemo(() => ((claim.data?.documents ?? []) as Dict[]), [claim.data])

  const onUpload = async (f: File | undefined) => {
    if (!f) return
    setErr(null)
    const form = new FormData()
    form.append('doc_type', docType); form.append('file', f)
    try {
      const u = await api.upload<Omit<Upload, 'name'>>('/api/uploads', form)
      setUploads((x) => [...x, { ...u, name: f.name }])
    } catch (e) { setErr(`Upload rejected: ${(e as Error).message}`) }
  }

  const submit = async () => {
    setBusy(true); setErr(null); setRunId(null)
    const body: Dict = { kind, message, mode }
    if (kind === 'question') {
      body.product_code = product
      if (dateOfLoss) body.date_of_loss = dateOfLoss
    } else {
      if (claimId) { body.claim_id = claimId; body.document_ids = docs.map((d) => d.document_id) }
      else if (policyId) { body.policy_id = policyId; if (dateOfLoss) body.date_of_loss = dateOfLoss }
      body.upload_ids = uploads.map((u) => u.upload_id)
    }
    try {
      const r = await api.post<{ run_id: string }>('/api/runs', body)
      setRunId(r.run_id)
    } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }

  const canSubmit = message.trim().length > 0 && (kind === 'question' || claimId !== '' || policyId !== '')

  return (
    <div>
      <PageHeader title="Copilot" subtitle="Ask about the policy wording in force on a date, or submit a claim for a draft triage note. Answers cite the clause." />
      <div className="grid gap-5 xl:grid-cols-[440px_1fr]">
        <Card className="h-fit min-w-0">
          <div className="space-y-4 p-5">
            <Tabs value={kind} onChange={changeKind} items={[{ id: 'question', label: 'Ask a question', icon: <HelpCircle className="size-4" /> }, { id: 'claim_intake', label: 'Submit a claim', icon: <Stethoscope className="size-4" /> }]} />

            {kind === 'question' ? (
              <div className="grid grid-cols-2 gap-3">
                <label className="space-y-1"><span className="label">Product</span>
                  <select className="input" value={product} onChange={(e) => setProduct(e.target.value as 'ARO')}>
                    <option value="ARO">Arogya Shield</option><option value="FAM">Parivar Floater Plus</option><option value="SEN">Vriddhi Senior Care</option>
                  </select></label>
                <label className="space-y-1"><span className="label">Date of loss (optional)</span><input type="date" className="input" value={dateOfLoss} onChange={(e) => setDateOfLoss(e.target.value)} /></label>
              </div>
            ) : (
              <div className="space-y-3">
                <label className="block space-y-1"><span className="label">Existing claim</span>
                  <select className="input" data-testid="claim-select" value={claimId} onChange={(e) => { setClaimId(e.target.value); if (e.target.value) setPolicyId('') }}>
                    <option value="">- new claim -</option>
                    {claims.data?.items.map((c) => <option key={c.claim_id} value={c.claim_id}>{c.claim_id} · {c.diagnosis} · {c.date_of_loss}</option>)}
                  </select></label>
                {!claimId && (
                  <div className="grid grid-cols-2 gap-3">
                    <label className="space-y-1"><span className="label">Policy</span>
                      <select className="input" value={policyId} onChange={(e) => setPolicyId(e.target.value)}>
                        <option value="">choose…</option>
                        {policies.data?.items.map((p) => <option key={p.policy_id} value={p.policy_id}>{p.policy_id} · {p.product_code} · {p.status}</option>)}
                      </select></label>
                    <label className="space-y-1"><span className="label">Date of loss</span><input type="date" className="input" value={dateOfLoss} onChange={(e) => setDateOfLoss(e.target.value)} /></label>
                  </div>
                )}
                {claimId && (
                  <div className="rounded-xl bg-slate-50 p-3 text-xs ring-1 ring-slate-200">
                    <div className="mb-1 font-medium text-slate-700">{docs.length} document(s) on file will be checked by the guardrail</div>
                    <div className="flex flex-wrap gap-1">{docs.map((d) => <span key={d.document_id} className="chip bg-white text-slate-600 ring-slate-200"><Paperclip className="size-3" />{d.doc_type}</span>)}</div>
                    {docs.length === 0 && <span className="text-slate-500">No PDFs on file for this claim (only some synthetic claims have documents).</span>}
                  </div>
                )}
                <div className="rounded-xl border border-dashed border-slate-300 p-3">
                  <div className="flex items-center gap-2">
                    <select className="input w-auto" value={docType} onChange={(e) => setDocType(e.target.value)}>
                      {['discharge_summary', 'final_bill', 'payment_receipt', 'investigation_report', 'prescription', 'id_proof', 'claim_form'].map((t) => <option key={t}>{t}</option>)}
                    </select>
                    <label className="btn-ghost cursor-pointer"><FileUp className="size-4" />Upload PDF<input type="file" accept="application/pdf" className="hidden" onChange={(e) => { void onUpload(e.target.files?.[0]); e.target.value = '' }} /></label>
                  </div>
                  <p className="mt-2 text-[11px] text-slate-500">PDF only, size-limited. The server checks the real file type and holds it in quarantine until scanned.</p>
                  {uploads.map((u) => (
                    <div key={u.upload_id} className="mt-2 flex items-center justify-between rounded-lg bg-slate-50 px-2 py-1 text-xs">
                      <span className="truncate">{u.name} · {u.doc_type} · {u.pages}p · <b>{u.status}</b></span>
                      <button onClick={() => setUploads((x) => x.filter((y) => y.upload_id !== u.upload_id))} aria-label="Remove"><Trash2 className="size-3.5 text-slate-400" /></button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <label className="block space-y-1"><span className="label">Message</span>
              <textarea data-testid="message" className="input min-h-28 resize-y" maxLength={4000} value={message} onChange={(e) => setMessage(e.target.value)} />
            </label>
            {kind === 'question' && (
              <div className="flex flex-wrap gap-1.5">{SAMPLE_QUESTIONS.map((q) => <button key={q} onClick={() => setMessage(q)} className="chip bg-slate-50 text-slate-600 ring-slate-200 hover:bg-slate-100">{q}</button>)}</div>
            )}
            <div className="flex items-center justify-between gap-3 rounded-xl bg-slate-50 p-2 ring-1 ring-slate-200">
              <div className="inline-flex rounded-lg bg-white p-0.5 ring-1 ring-slate-200" role="radiogroup" aria-label="Run mode">
                {(['DRY_RUN', 'LIVE'] as const).map((m) => (
                  <button key={m} role="radio" aria-checked={mode === m} data-testid={`mode-${m}`} onClick={() => setMode(m)}
                    className={`rounded-md px-3 py-1 text-xs font-semibold ${mode === m ? (m === 'LIVE' ? 'bg-emerald-600 text-white' : 'bg-sky-600 text-white') : 'text-slate-500'}`}>{m}</button>
                ))}
              </div>
              <button className="btn-primary" data-testid="submit" disabled={!canSubmit || busy} onClick={() => void submit()}>
                {busy ? <Loader2 className="size-4 animate-spin" /> : <Send className="size-4" />}Run
              </button>
            </div>
            <p className="text-[11px] text-slate-500">DRY_RUN runs guardrails, cache and retrieval, then shows the exact prompt and cost without calling the model. On this laptop, LIVE uses the fake model and is labelled MOCK.</p>
            {err && <ErrorState message={err} />}
          </div>
        </Card>
        <Card className="min-h-[300px] min-w-0">
          <CardHeader title="Run" subtitle="The pipeline lights up as each stage finishes" />
          <div className="p-5">
            {runId ? <LiveRun runId={runId} /> : <div className="grid h-60 place-items-center text-center text-sm text-slate-400">Results appear here, with every stage of the pipeline.</div>}
          </div>
        </Card>
      </div>
    </div>
  )
}
