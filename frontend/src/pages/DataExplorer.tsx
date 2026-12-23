import { ChevronLeft, ChevronRight, FileText, Search, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import ClauseLink from '../components/ClauseLink'
import { Card, Empty, ErrorState, JsonBlock, Loading, PageHeader, Tabs } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/authContext'
import { inr, title } from '../lib/format'
import { useApi } from '../lib/hooks'
import type { Dict, Page } from '../lib/types'

type Tab = 'claims' | 'policies' | 'customers' | 'wordings'
const FLAGS = ['lapsed_policy', 'outside_policy_period', 'initial_waiting_period', 'waiting_period_not_served', 'ped_waiting_not_served', 'missing_discharge_summary', 'missing_documents', 'bill_mismatch', 'duplicate_claim', 'changed_wording', 'room_rent_exceeded', 'late_submission']
const CLAIM_STATUS = ['submitted', 'documents_pending', 'under_review', 'closed_by_adjuster']
const LIMIT = 20

function PdfViewer({ id, onClose }: { id: string; onClose: () => void }) {
  const [url, setUrl] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    let u: string | null = null
    api.blob(`/api/documents/${id}/file`).then((b) => { u = URL.createObjectURL(b); setUrl(u) }).catch((e: Error) => setErr(e.message))
    return () => { if (u) URL.revokeObjectURL(u) }
  }, [id])
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-slate-950/60 backdrop-blur-sm" onClick={onClose} />
      <div className="card relative flex h-[88vh] w-full max-w-4xl flex-col overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5"><span className="font-mono text-sm">{id}.pdf · SYNTHETIC</span><button onClick={onClose} aria-label="Close"><X className="size-4" /></button></div>
        {err && <div className="p-4"><ErrorState message={err} /></div>}
        {!url && !err && <Loading label="Loading PDF" />}
        {url && <object data={url} type="application/pdf" className="flex-1" aria-label="PDF document"><div className="p-4 text-sm">Your browser cannot show PDFs inline. <a className="text-brand-600 underline" href={url} download={`${id}.pdf`}>Download</a></div></object>}
      </div>
    </div>
  )
}

function Drawer({ path, onClose }: { path: string; onClose: () => void }) {
  const { data, error, loading } = useApi<Dict>(path)
  const [pdf, setPdf] = useState<string | null>(null)
  return (
    <div className="fixed inset-0 z-40" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-slate-950/40" onClick={onClose} />
      <aside className="absolute inset-y-0 right-0 flex w-full max-w-xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3"><span className="text-sm font-semibold">Record</span><button onClick={onClose} aria-label="Close"><X className="size-4" /></button></div>
        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {loading && <Loading />}
          {error && <ErrorState message={error} />}
          {data && (
            <>
              {Array.isArray(data.documents) && (
                <div>
                  <div className="label mb-2">Documents</div>
                  {(data.documents as Dict[]).length === 0 ? <div className="text-xs text-slate-500">No PDFs generated for this claim.</div> : (
                    <div className="grid gap-2 sm:grid-cols-2">
                      {(data.documents as Dict[]).map((d) => (
                        <button key={d.document_id} onClick={() => setPdf(d.document_id)} className="flex items-center gap-2 rounded-xl p-2.5 text-left ring-1 ring-slate-200 hover:bg-slate-50" data-testid="doc-open">
                          <FileText className="size-4 text-brand-600" />
                          <span className="flex-1 text-xs"><span className="block font-medium">{title(d.doc_type)}</span><span className="font-mono text-slate-500">{d.document_id}</span></span>
                          {d.noisy_scan && <span className="chip bg-slate-50 text-slate-500 ring-slate-200">scan</span>}
                          {d.hidden_instruction && <span className="chip bg-rose-50 text-rose-700 ring-rose-200">injected</span>}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
              {Array.isArray(data.clauses) && (
                <div className="space-y-2">
                  <div className="label">Clauses ({(data.clauses as Dict[]).length})</div>
                  {(data.clauses as Dict[]).map((c) => <div key={c.clause_id} className="rounded-xl p-3 ring-1 ring-slate-200"><div className="flex items-center gap-2"><ClauseLink id={c.clause_id} /><span className="text-sm font-medium">{c.title}</span></div><p className="mt-1 text-xs text-slate-600">{c.text}</p></div>)}
                </div>
              )}
              <div><div className="label mb-2">All fields (masked)</div><JsonBlock value={{ ...data, clauses: data.clauses ? `${(data.clauses as Dict[]).length} clauses` : undefined }} maxH="max-h-[50vh]" /></div>
            </>
          )}
        </div>
      </aside>
      {pdf && <PdfViewer id={pdf} onClose={() => setPdf(null)} />}
    </div>
  )
}

function Th({ children, right }: { children: React.ReactNode; right?: boolean }) { return <th className={`px-4 py-2.5 text-xs font-medium text-slate-500 ${right ? 'text-right' : 'text-left'}`}>{children}</th> }

export default function DataExplorer() {
  const { me } = useAuth()
  const [tab, setTab] = useState<Tab>('claims')
  const [q, setQ] = useState('')
  const [dq, setDq] = useState('')
  const [status, setStatus] = useState('')
  const [flag, setFlag] = useState('')
  const [offset, setOffset] = useState(0)
  const [open, setOpen] = useState<string | null>(null)
  useEffect(() => { const t = setTimeout(() => { setDq(q); setOffset(0) }, 250); return () => clearTimeout(t) }, [q])
  const changeTab = (t: Tab) => { setTab(t); setOffset(0); setQ(''); setDq(''); setStatus(''); setFlag('') }
  const params = new URLSearchParams({ q: dq, offset: String(offset), limit: String(LIMIT) })
  if (tab === 'claims') { if (status) params.set('status', status); if (flag) params.set('flag', flag) }
  const path = tab === 'wordings' ? '/api/products' : `/api/${tab}?${params}`
  const list = useApi<Page<Dict> | Dict[]>(path)
  const page = !Array.isArray(list.data) ? list.data : null
  const products = Array.isArray(list.data) ? list.data : null

  return (
    <div>
      <PageHeader title="Data explorer" subtitle="Synthetic customers, policies, claims, documents and dated policy wordings. Identifiers are masked; access is checked on the server for every record." />
      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-4">
          <Tabs value={tab} onChange={changeTab} items={[{ id: 'claims', label: 'Claims' }, { id: 'policies', label: 'Policies' }, { id: 'customers', label: 'Customers' }, { id: 'wordings', label: 'Wordings' }]} />
          {tab !== 'wordings' && <div className="relative min-w-48 flex-1"><Search className="absolute top-2.5 left-3 size-4 text-slate-400" /><input className="input pl-9" placeholder={`Search ${tab}…`} value={q} onChange={(e) => setQ(e.target.value)} maxLength={60} data-testid="search" /></div>}
          {tab === 'claims' && (
            <>
              <select className="input w-auto" value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0) }}><option value="">any status</option>{CLAIM_STATUS.map((s) => <option key={s} value={s}>{title(s)}</option>)}</select>
              {me?.role !== 'claimant' && <select className="input w-auto" value={flag} onChange={(e) => { setFlag(e.target.value); setOffset(0) }}><option value="">any flag</option>{FLAGS.map((s) => <option key={s} value={s}>{title(s)}</option>)}</select>}
            </>
          )}
        </div>
        {list.loading && <Loading />}
        {list.error && <div className="p-4"><ErrorState message={list.error} onRetry={list.reload} /></div>}
        {page && page.items.length === 0 && <Empty title="No records match" />}
        {page && page.items.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm whitespace-nowrap" data-testid="data-table">
              <thead className="bg-slate-50/60">
                {tab === 'claims' && <tr><Th>Claim</Th><Th>Customer</Th><Th>Diagnosis</Th><Th>Date of loss</Th><Th>Product</Th><Th right>Bill</Th><Th>Status</Th><Th>Flags</Th></tr>}
                {tab === 'policies' && <tr><Th>Policy</Th><Th>Number</Th><Th>Product</Th><Th>Period</Th><Th right>Sum insured</Th><Th>Status</Th></tr>}
                {tab === 'customers' && <tr><Th>Customer</Th><Th>Name</Th><Th>City</Th><Th>Aadhaar</Th><Th>PAN</Th><Th right>Members</Th></tr>}
              </thead>
              <tbody>
                {page.items.map((r) => {
                  const id = r.claim_id ?? r.policy_id ?? r.customer_id
                  return (
                    <tr key={id} className="cursor-pointer border-t border-slate-100 hover:bg-brand-50/40" onClick={() => setOpen(`/api/${tab}/${id}`)}>
                      {tab === 'claims' && <>
                        <td className="px-4 py-2.5 font-mono text-xs">{r.claim_id}</td><td className="px-4 font-mono text-xs">{r.customer_id}</td><td className="max-w-64 truncate px-4">{r.diagnosis}</td>
                        <td className="px-4 text-xs">{r.date_of_loss}</td><td className="px-4 text-xs">{r.product_code}</td><td className="px-4 text-right font-mono text-xs">{inr(r.bill_total)}</td>
                        <td className="px-4"><span className="chip bg-slate-50 text-slate-600 ring-slate-200">{title(r.status)}</span></td>
                        <td className="px-4"><div className="flex gap-1">{(r.flags as string[]).slice(0, 2).map((f) => <span key={f} className="chip bg-amber-50 text-amber-800 ring-amber-200">{title(f)}</span>)}{(r.flags as string[]).length > 2 && <span className="text-[11px] text-slate-400">+{(r.flags as string[]).length - 2}</span>}</div></td>
                      </>}
                      {tab === 'policies' && <>
                        <td className="px-4 py-2.5 font-mono text-xs">{r.policy_id}</td><td className="px-4 font-mono text-xs">{r.policy_no_masked}</td><td className="px-4">{r.product_name}</td>
                        <td className="px-4 text-xs">{r.start_date} → {r.end_date}</td><td className="px-4 text-right font-mono text-xs">{inr(r.sum_insured)}</td>
                        <td className="px-4"><span className={`chip ${r.status === 'active' ? 'bg-emerald-50 text-emerald-700 ring-emerald-200' : 'bg-slate-50 text-slate-600 ring-slate-200'}`}>{r.status}</span></td>
                      </>}
                      {tab === 'customers' && <>
                        <td className="px-4 py-2.5 font-mono text-xs">{r.customer_id}</td><td className="px-4">{r.name}</td><td className="px-4 text-xs">{r.city}, {r.state}</td>
                        <td className="px-4 font-mono text-xs">{r.aadhaar_masked}</td><td className="px-4 font-mono text-xs">{r.pan_masked}</td><td className="px-4 text-right">{(r.members as Dict[]).length}</td>
                      </>}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
        {page && page.total > LIMIT && (
          <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
            <span>{offset + 1}-{Math.min(offset + LIMIT, page.total)} of {page.total}</span>
            <div className="flex gap-2">
              <button className="btn-ghost" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - LIMIT))}><ChevronLeft className="size-4" /></button>
              <button className="btn-ghost" disabled={offset + LIMIT >= page.total} onClick={() => setOffset(offset + LIMIT)}><ChevronRight className="size-4" /></button>
            </div>
          </div>
        )}
        {products && (
          <div className="grid gap-4 p-5 md:grid-cols-3">
            {products.map((p) => (
              <div key={p.product_code} className="rounded-2xl p-4 ring-1 ring-slate-200">
                <div className="flex items-center justify-between"><h3 className="font-semibold">{p.name}</h3><span className="chip bg-slate-50 font-mono text-slate-600 ring-slate-200">{p.product_code}</span></div>
                <div className="text-xs text-slate-500">{p.kind}</div>
                <ol className="relative mt-4 space-y-3 border-l-2 border-slate-200 pl-4">
                  {(p.versions as Dict[]).map((v) => (
                    <li key={v.version}>
                      <span className="absolute -left-[7px] mt-1.5 size-3 rounded-full bg-brand-500 ring-2 ring-white" />
                      <button className="text-left" onClick={() => setOpen(`/api/products/${p.product_code}/versions/${v.version}`)}>
                        <div className="text-sm font-medium text-brand-700 hover:underline">{p.product_code}-{v.version}</div>
                        <div className="text-xs text-slate-500">{v.effective_from} → {v.effective_to === '9999-12-31' ? 'open' : v.effective_to} · {v.clauses} clauses</div>
                      </button>
                    </li>
                  ))}
                </ol>
              </div>
            ))}
            <p className="text-xs text-slate-500 md:col-span-3">Retrieval picks the version in force on the date of loss: effective_from ≤ date of loss &lt; effective_to.</p>
          </div>
        )}
      </Card>
      {open && <Drawer path={open} onClose={() => setOpen(null)} />}
    </div>
  )
}
