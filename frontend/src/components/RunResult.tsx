import { AlertTriangle, ClipboardList, FileWarning, ShieldAlert, Zap } from 'lucide-react'
import { Link } from 'react-router'
import { inr, num, title, usd } from '../lib/format'
import type { Dict, Run } from '../lib/types'
import ClauseLink from './ClauseLink'
import { CodeBlock, MockRibbon } from './ui'

function Field({ k, v }: { k: string; v: React.ReactNode }) {
  return <div><div className="text-[11px] text-slate-500">{k}</div><div className="text-sm font-medium text-slate-800">{v ?? '-'}</div></div>
}

function TriageNote({ r }: { r: Dict }) {
  const n = r.note as Dict
  const ex = (n.extracted ?? {}) as Dict
  return (
    <div className="space-y-4">
      <div className="flex items-start gap-2 rounded-xl bg-violet-50 p-3 text-xs text-violet-800 ring-1 ring-violet-200">
        <ClipboardList className="mt-0.5 size-4 shrink-0" />
        <span>Draft triage note for a human adjuster. It does not approve, deny or price the claim.
          {r.review_item_id && <> Queued as <Link className="font-mono underline" to="/review">{r.review_item_id}</Link>.</>}</span>
      </div>
      <p className="text-sm leading-relaxed text-slate-800">{n.claim_summary}</p>
      <div className="grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200 sm:grid-cols-3">
        <Field k="Hospital" v={ex.hospital_name} /><Field k="Diagnosis" v={ex.diagnosis} /><Field k="ICD-10" v={ex.icd10} />
        <Field k="Admitted" v={ex.admission_date} /><Field k="Discharged" v={ex.discharge_date} /><Field k="Bill total" v={inr(ex.bill_total)} />
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <div className="label mb-1.5">Applicable clauses (wording {r.wording_version})</div>
          <ul className="space-y-1.5">{(n.applicable_clauses as Dict[]).map((c) => <li key={c.clause_id} className="flex items-start gap-2 text-xs"><ClauseLink id={c.clause_id} /><span className="text-slate-600">{c.why}</span></li>)}</ul>
        </div>
        <div className="space-y-3">
          <div>
            <div className="label mb-1.5">Missing documents</div>
            {(n.missing_documents as string[]).length === 0 ? <span className="text-xs text-emerald-700">None</span>
              : <div className="flex flex-wrap gap-1.5">{(n.missing_documents as string[]).map((d) => <span key={d} className="chip bg-amber-50 text-amber-800 ring-amber-200"><FileWarning className="size-3" />{title(d)}</span>)}</div>}
          </div>
          <div>
            <div className="label mb-1.5">Flags for the adjuster</div>
            {(n.flags as string[]).length === 0 ? <span className="text-xs text-slate-500">None</span>
              : <div className="flex flex-wrap gap-1.5">{(n.flags as string[]).map((f) => <span key={f} className="chip bg-amber-50 text-amber-800 ring-amber-200"><AlertTriangle className="size-3" />{title(f)}</span>)}</div>}
          </div>
        </div>
      </div>
      {(n.questions_for_adjuster as string[])?.length > 0 && (
        <div><div className="label mb-1.5">Questions for the adjuster</div><ul className="list-disc pl-5 text-xs text-slate-700">{(n.questions_for_adjuster as string[]).map((q, i) => <li key={i}>{q}</li>)}</ul></div>
      )}
      <div className="text-[11px] text-slate-400">model {r.model} · confidence {n.confidence}</div>
    </div>
  )
}

function Answer({ r }: { r: Dict }) {
  const a = r.answer as Dict
  return (
    <div className="space-y-3">
      {r.from_cache && <div className="chip bg-emerald-50 text-emerald-700 ring-emerald-200"><Zap className="size-3" />Served from the semantic cache: no model call</div>}
      <p className="text-sm leading-relaxed whitespace-pre-wrap text-slate-800" data-testid="answer-text">{a.answer}</p>
      <div className="flex flex-wrap items-center gap-1.5"><span className="label">Cited</span>{(a.citations as Dict[]).map((c) => <ClauseLink key={c.clause_id} id={c.clause_id} />)}</div>
      <div className="text-[11px] text-slate-400">wording {r.wording_version}{r.model ? ` · model ${r.model}` : ''} · confidence {a.confidence}</div>
    </div>
  )
}

function DryRun({ r }: { r: Dict }) {
  return (
    <div className="space-y-3" data-testid="dry-run-result">
      <div className="rounded-xl bg-sky-50 p-3 text-xs text-sky-900 ring-1 ring-sky-200">DRY_RUN stopped before the LLM. This is exactly what would be sent.</div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Field k="Model" v={<span className="font-mono text-xs">{r.model}</span>} /><Field k="Prompt" v={<span className="font-mono text-xs">{r.prompt_ref}</span>} />
        <Field k="Tokens (est.)" v={`${num(r.estimated_tokens_in)} in / ${num(r.estimated_tokens_out)} out`} /><Field k="Cost (est.)" v={usd(r.estimated_cost_usd)} />
      </div>
      <div><div className="label mb-1.5">System prompt</div><CodeBlock text={r.system} maxH="max-h-40" /></div>
      <div><div className="label mb-1.5">User prompt (masked)</div><CodeBlock text={r.user} maxH="max-h-72" /></div>
    </div>
  )
}

export default function RunResult({ run }: { run: Run }) {
  const r = run.result
  if (!r) return <div className="text-sm text-slate-500">No result yet.</div>
  return (
    <div className="space-y-3">
      {run.mode === 'MOCK' && <MockRibbon />}
      {r.type === 'triage_note' && <TriageNote r={r} />}
      {r.type === 'answer' && <Answer r={r} />}
      {r.type === 'dry_run' && <DryRun r={r} />}
      {!['triage_note', 'answer', 'dry_run'].includes(String(r.type)) && (
        <div className="flex items-start gap-3 rounded-xl bg-rose-50 p-4 ring-1 ring-rose-200" data-testid="safe-message">
          <ShieldAlert className="mt-0.5 size-5 shrink-0 text-rose-600" />
          <div className="text-sm text-rose-900">
            <div className="font-semibold">{title(String(r.type))}</div>
            <div className="mt-0.5">{r.message}</div>
            {r.review_item_id && <div className="mt-1 text-xs">Sent to the adjuster queue as <span className="font-mono">{r.review_item_id}</span>.</div>}
          </div>
        </div>
      )}
    </div>
  )
}
