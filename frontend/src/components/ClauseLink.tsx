import { BookOpen, X } from 'lucide-react'
import { useState } from 'react'
import { useApi } from '../lib/hooks'
import type { Dict } from '../lib/types'
import { ErrorState, Loading } from './ui'

function ClauseModal({ id, onClose }: { id: string; onClose: () => void }) {
  const { data, error, loading } = useApi<Dict>(`/api/clauses/${encodeURIComponent(id)}`)
  return (
    <div className="fixed inset-0 z-50 grid place-items-center p-4" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-slate-950/50 backdrop-blur-sm" onClick={onClose} />
      <div className="card relative w-full max-w-xl p-5">
        <button className="absolute top-3 right-3 rounded-lg p-1 text-slate-400 hover:bg-slate-100" onClick={onClose} aria-label="Close"><X className="size-4" /></button>
        {loading && <Loading />}
        {error && <ErrorState message={error} />}
        {data && (
          <div data-testid="clause-modal">
            <div className="font-mono text-xs font-semibold text-brand-700">{data.clause_id}</div>
            <h3 className="mt-1 text-lg font-semibold">{data.title}</h3>
            <div className="mt-1 flex flex-wrap gap-1.5 text-[11px]">
              <span className="chip bg-slate-50 text-slate-600 ring-slate-200">{data.category}</span>
              <span className="chip bg-slate-50 text-slate-600 ring-slate-200">in force {data.effective_from} → {data.effective_to === '9999-12-31' ? 'open' : data.effective_to}</span>
            </div>
            <p className="mt-3 text-sm leading-relaxed whitespace-pre-wrap text-slate-700">{data.text}</p>
            <p className="mt-4 text-[11px] text-slate-400">SYNTHETIC - NOT A REAL POLICY. Fictional insurer wording.</p>
          </div>
        )}
      </div>
    </div>
  )
}

export default function ClauseLink({ id }: { id: string }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="inline-flex items-center gap-1 rounded-md bg-brand-50 px-1.5 py-0.5 font-mono text-xs font-semibold text-brand-700 ring-1 ring-brand-200 hover:bg-brand-100">
        <BookOpen className="size-3" />{id}
      </button>
      {open && <ClauseModal id={id} onClose={() => setOpen(false)} />}
    </>
  )
}
