import { Coins, Clock3, Hash, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { ms, num, pct, usd } from '../lib/format'
import { STAGE_BY_ID } from '../lib/stages'
import type { Dict, StageEvent } from '../lib/types'
import { CodeBlock, JsonBlock, StageStatusChip } from './ui'

function Section({ title, children }: { title: string; children: ReactNode }) {
  return <div className="space-y-2"><div className="label">{title}</div>{children}</div>
}

function KV({ k, v }: { k: string; v: ReactNode }) {
  return <div className="flex items-start justify-between gap-3 py-1 text-xs"><span className="text-slate-500">{k}</span><span className="text-right font-mono text-slate-800 break-all">{v}</span></div>
}

function Findings({ g }: { g: Dict | undefined }) {
  if (!g) return null
  const findings = (g.findings ?? []) as Dict[]
  return (
    <div className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200">
      <KV k="engine" v={g.engine} />
      <KV k="action" v={<span className={g.action === 'BLOCK' || g.action === 'GUARDRAIL_INTERVENED' ? 'text-rose-600' : g.action === 'FLAG' ? 'text-amber-600' : 'text-emerald-600'}>{g.action}</span>} />
      {findings.map((f, i) => <KV key={i} k={String(f.type ?? f.category ?? 'finding')} v={String(f.detail ?? f.match ?? f.name ?? JSON.stringify(f))} />)}
    </div>
  )
}

/** Stage-specific views; everything also stays visible in the raw JSON below. */
function Specific({ ev }: { ev: StageEvent }) {
  const d = ev.details
  switch (ev.stage) {
    case '1': {
      const replaced = (d.tokeniser?.replaced ?? {}) as Record<string, number>
      return (
        <>
          <Section title="Tokeniser">
            <div className="flex flex-wrap gap-1.5">
              {Object.keys(replaced).length === 0 ? <span className="text-xs text-slate-500">No identifiers found in the message.</span>
                : Object.entries(replaced).map(([k, n]) => <span key={k} className="chip bg-violet-50 text-violet-700 ring-violet-200">{k} × {n} → token</span>)}
            </div>
          </Section>
          <Section title="Input guardrail"><Findings g={d.input_guardrail} /></Section>
          {Array.isArray(d.documents) && d.documents.length > 0 && (
            <Section title="Documents (untrusted)">
              {(d.documents as Dict[]).map((doc, i) => (
                <div key={i} className="rounded-xl bg-slate-50 p-3 text-xs ring-1 ring-slate-200">
                  <KV k="document" v={doc.document} /><KV k="type" v={doc.doc_type} /><KV k="guardrail" v={doc.guardrail?.action ?? "-"} />
                </div>
              ))}
            </Section>
          )}
        </>
      )
    }
    case '2':
      return (
        <Section title="Semantic cache">
          {d.reason ? <div className="text-xs text-slate-600">{d.reason}</div> : (
            <div className="rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200">
              <div className="mb-2 flex items-center gap-3">
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200"><div className={`h-full ${d.hit ? 'bg-emerald-500' : 'bg-amber-400'}`} style={{ width: `${Math.max(2, (d.score ?? 0) * 100)}%` }} /></div>
                <span className="font-mono text-xs">{(d.score ?? 0).toFixed(3)} / {d.threshold}</span>
              </div>
              <KV k="result" v={d.hit ? 'HIT (model skipped)' : 'miss'} /><KV k="key" v={d.key} /><KV k="partition entries" v={d.partition_size} />
              {d.matched_question && <KV k="matched" v={d.matched_question} />}
            </div>
          )}
        </Section>
      )
    case '3': {
      const chunks = (d.chunks ?? []) as Dict[]
      return (
        <>
          <Section title="Metadata filter (date of loss)"><JsonBlock value={d.filter} maxH="max-h-40" /></Section>
          <Section title={`Retrieved chunks (${chunks.length})`}>
            <div className="space-y-2">
              {chunks.map((c) => (
                <div key={c.clause_id} className="rounded-xl bg-white p-3 ring-1 ring-slate-200">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-brand-700">{c.clause_id}</span>
                    {typeof c.score === 'number' && <span className="font-mono text-[11px] text-slate-500">score {c.score.toFixed(3)}</span>}
                  </div>
                  <div className="mt-0.5 text-xs font-medium text-slate-800">{c.title}</div>
                  <div className="mt-1 line-clamp-3 text-xs text-slate-600">{c.text}</div>
                </div>
              ))}
            </div>
          </Section>
        </>
      )
    }
    case '4':
    case '5': {
      const attempts = (d.attempts ?? []) as Dict[]
      const breakers = (d.breakers ?? {}) as Record<string, string>
      return (
        <>
          {d.fallback_chain && <Section title="Fallback chain"><div className="flex flex-wrap items-center gap-1.5 text-xs">{(d.fallback_chain as string[]).map((m, i) => <span key={m} className="flex items-center gap-1.5">{i > 0 && <span className="text-slate-400">→</span>}<span className="chip bg-slate-50 font-mono text-slate-700 ring-slate-200">{m}</span></span>)}</div></Section>}
          {attempts.length > 0 && (
            <Section title="Attempts and retries">
              <div className="overflow-hidden rounded-xl ring-1 ring-slate-200">
                <table className="w-full text-xs">
                  <thead className="bg-slate-50 text-slate-500"><tr><th className="px-2 py-1.5 text-left">model</th><th className="px-2 text-left">#</th><th className="px-2 text-left">outcome</th><th className="px-2 text-right">backoff</th></tr></thead>
                  <tbody>{attempts.map((a, i) => <tr key={i} className="border-t border-slate-100"><td className="px-2 py-1.5 font-mono">{String(a.model).replace('in.anthropic.', '')}</td><td className="px-2">{a.attempt}</td><td className={`px-2 ${a.outcome === 'ok' ? 'text-emerald-600' : 'text-rose-600'}`}>{a.outcome}</td><td className="px-2 text-right font-mono">{a.backoff_s}s</td></tr>)}</tbody>
                </table>
              </div>
            </Section>
          )}
          {Object.keys(breakers).length > 0 && <Section title="Circuit breakers"><div className="flex flex-wrap gap-1.5">{Object.entries(breakers).map(([m, s]) => <span key={m} className={`chip ${s === 'closed' ? 'bg-emerald-50 text-emerald-700 ring-emerald-200' : 'bg-rose-50 text-rose-700 ring-rose-200'}`}>{m.replace('in.anthropic.', '')}: {s}</span>)}</div></Section>}
        </>
      )
    }
    case '8': {
      const first = d.first_attempt as Dict | undefined
      return (
        <Section title="Validation">
          <div className="space-y-2">
            {first && <ValidationBox title="First attempt" v={first} />}
            {d.repair_attempted && d.repair && <ValidationBox title="After one repair" v={d.repair as Dict} />}
            {d.output_guardrail && <Findings g={d.output_guardrail} />}
          </div>
        </Section>
      )
    }
    case '7': {
      const s = (d.scores ?? {}) as Dict
      return (
        <Section title="Online evaluation of this answer">
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(s).map(([k, v]) => {
              const good = typeof v === 'boolean' ? v : typeof v === 'number' ? v >= 0.8 : true
              return (
                <div key={k} className={`rounded-xl p-2.5 ring-1 ${good ? 'bg-emerald-50 ring-emerald-200' : 'bg-amber-50 ring-amber-200'}`}>
                  <div className="text-[11px] text-slate-500">{k.replace(/_/g, ' ')}</div>
                  <div className="font-mono text-sm font-semibold">{typeof v === 'number' ? pct(v) : String(v)}</div>
                </div>
              )
            })}
          </div>
        </Section>
      )
    }
    default:
      return null
  }
}

function ValidationBox({ title, v }: { title: string; v: Dict }) {
  const errors = (v.errors ?? []) as string[]
  return (
    <div className={`rounded-xl p-3 ring-1 ${v.ok ? 'bg-emerald-50/60 ring-emerald-200' : 'bg-rose-50 ring-rose-200'}`}>
      <div className="flex items-center justify-between text-xs font-semibold"><span>{title}</span><span className={v.ok ? 'text-emerald-700' : 'text-rose-700'}>{v.ok ? 'valid' : 'invalid'}</span></div>
      {errors.length > 0 && <ul className="mt-1.5 list-disc pl-4 text-xs text-rose-700">{errors.map((e, i) => <li key={i}>{e}</li>)}</ul>}
      {v.checks && <div className="mt-1.5"><KV k="schema" v={String(v.checks.schema)} /><KV k="citations" v={(v.checks.citations?.cited ?? []).join(', ') || '-'} /><KV k="no decision language" v={String(v.checks.no_decision)} /></div>}
    </div>
  )
}

export default function StageDetail({ ev, stageId, onClose }: { ev?: StageEvent; stageId: string; onClose: () => void }) {
  const meta = STAGE_BY_ID[stageId]
  return (
    <div className="flex h-full flex-col" data-testid="stage-detail">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 p-4">
        <div>
          <div className="flex items-center gap-2"><span className="rounded-md bg-slate-900 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-white">{stageId}</span><h3 className="text-sm font-semibold">{meta.name}</h3></div>
          <p className="mt-1 text-xs text-slate-500">{meta.what}</p>
        </div>
        <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100" aria-label="Close"><X className="size-4" /></button>
      </div>
      {!ev ? <div className="p-4 text-sm text-slate-500">This stage has not run yet for this request.</div> : (
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          <div className="flex flex-wrap items-center gap-2">
            <StageStatusChip status={ev.status} />
            <span className="chip bg-slate-50 text-slate-600 ring-slate-200"><Clock3 className="size-3" />{ms(ev.duration_ms)}</span>
            <span className="chip bg-slate-50 text-slate-600 ring-slate-200"><Hash className="size-3" />{num(ev.tokens_in)} in / {num(ev.tokens_out)} out</span>
            <span className="chip bg-slate-50 text-slate-600 ring-slate-200"><Coins className="size-3" />{usd(ev.cost_usd)}</span>
          </div>
          <Specific ev={ev} />
          <Section title="Input (masked)"><CodeBlock text={ev.input_masked} maxH="max-h-48" /></Section>
          <Section title="Output (masked)"><CodeBlock text={ev.output_masked} maxH="max-h-48" /></Section>
          <Section title="All details"><JsonBlock value={ev.details} maxH="max-h-72" /></Section>
        </div>
      )}
    </div>
  )
}
