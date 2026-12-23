import { AlertTriangle, CheckCircle2, CircleDashed, Inbox, Loader2, OctagonX, ShieldAlert, XCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Mode, RunStatus, StageStatus } from '../lib/types'

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`card ${className}`}>{children}</div>
}

export function CardHeader({ title, subtitle, right, icon }: { title: string; subtitle?: string; right?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
      <div className="flex items-start gap-3">
        {icon && <div className="mt-0.5 text-brand-600">{icon}</div>}
        <div>
          <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
          {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
        </div>
      </div>
      {right}
    </div>
  )
}

export function Stat({ label, value, hint, icon, tone = 'slate' }: { label: string; value: ReactNode; hint?: string; icon?: ReactNode; tone?: 'slate' | 'brand' | 'emerald' | 'amber' | 'rose' }) {
  const tones = {
    slate: 'from-slate-50 text-slate-600', brand: 'from-brand-50 text-brand-600', emerald: 'from-emerald-50 text-emerald-600',
    amber: 'from-amber-50 text-amber-600', rose: 'from-rose-50 text-rose-600',
  }
  return (
    <Card className="relative overflow-hidden p-4">
      <div className={`pointer-events-none absolute inset-0 bg-gradient-to-br ${tones[tone]} to-transparent opacity-60`} />
      <div className="relative flex items-start justify-between">
        <div>
          <div className="label">{label}</div>
          <div className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-900">{value}</div>
          {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
        </div>
        {icon && <div className={tones[tone].split(' ')[1]}>{icon}</div>}
      </div>
    </Card>
  )
}

export function ModeBadge({ mode, size = 'sm' }: { mode: Mode | 'MOCK_BACKEND' | 'AWS'; size?: 'sm' | 'lg' }) {
  const label = mode === 'MOCK_BACKEND' ? 'MOCK' : mode === 'AWS' ? 'AWS' : mode
  const cls =
    label === 'MOCK' ? 'bg-amber-50 text-amber-800 ring-amber-300 mock-stripes'
      : label === 'DRY_RUN' ? 'bg-sky-50 text-sky-800 ring-sky-300'
        : 'bg-emerald-50 text-emerald-800 ring-emerald-300'
  const title = label === 'MOCK' ? 'Fake model on this laptop. Not a real result.' : label === 'DRY_RUN' ? 'Stopped before the LLM.' : 'Real Bedrock call.'
  return (
    <span title={title} data-testid="mode-badge" className={`chip ${cls} ${size === 'lg' ? 'px-3 py-1 text-sm' : ''} font-semibold tracking-wide`}>
      {label}
    </span>
  )
}

export function MockRibbon() {
  return (
    <div role="note" className="mock-stripes flex items-center gap-2 rounded-xl bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900 ring-1 ring-amber-300">
      <AlertTriangle className="size-4 shrink-0" />
      MOCK OUTPUT - produced by a fake model on this laptop. Not a real result.
    </div>
  )
}

const STAGE_TONE: Record<StageStatus | 'idle' | 'active', string> = {
  ok: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  warn: 'bg-amber-50 text-amber-800 ring-amber-200',
  blocked: 'bg-rose-50 text-rose-700 ring-rose-200',
  failed: 'bg-rose-50 text-rose-700 ring-rose-200',
  skipped: 'bg-slate-50 text-slate-500 ring-slate-200',
  idle: 'bg-slate-50 text-slate-400 ring-slate-200',
  active: 'bg-brand-50 text-brand-700 ring-brand-200',
}

export function StageStatusChip({ status }: { status: StageStatus | 'idle' | 'active' }) {
  const Icon = { ok: CheckCircle2, warn: AlertTriangle, blocked: ShieldAlert, failed: XCircle, skipped: CircleDashed, idle: CircleDashed, active: Loader2 }[status]
  return (
    <span className={`chip ${STAGE_TONE[status]}`}>
      <Icon className={`size-3.5 ${status === 'active' ? 'animate-spin' : ''}`} />
      {status}
    </span>
  )
}

export function RunStatusChip({ status }: { status: RunStatus }) {
  const map: Record<RunStatus, string> = {
    queued: 'bg-slate-50 text-slate-600 ring-slate-200', running: 'bg-brand-50 text-brand-700 ring-brand-200',
    completed: 'bg-emerald-50 text-emerald-700 ring-emerald-200', blocked: 'bg-rose-50 text-rose-700 ring-rose-200',
    failed: 'bg-rose-50 text-rose-700 ring-rose-200', needs_human: 'bg-violet-50 text-violet-700 ring-violet-200',
  }
  return <span data-testid="run-status" className={`chip ${map[status]}`}>{status.replace('_', ' ')}</span>
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500" role="status">
      <Loader2 className="size-4 animate-spin" /> {label}…
    </div>
  )
}

export function Empty({ title, hint, icon }: { title: string; hint?: string; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-12 text-center">
      <div className="rounded-2xl bg-slate-100 p-3 text-slate-400">{icon ?? <Inbox className="size-6" />}</div>
      <div className="text-sm font-medium text-slate-700">{title}</div>
      {hint && <div className="max-w-sm text-xs text-slate-500">{hint}</div>}
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-start gap-3 rounded-xl bg-rose-50 p-4 text-sm text-rose-800 ring-1 ring-rose-200" role="alert">
      <OctagonX className="mt-0.5 size-4 shrink-0" />
      <div className="flex-1">
        <div className="font-medium">Something went wrong</div>
        <div className="text-rose-700">{message}</div>
      </div>
      {onRetry && <button className="btn-ghost" onClick={onRetry}>Retry</button>}
    </div>
  )
}

/** Shows text exactly as text. Never interpreted as HTML. */
export function CodeBlock({ text, maxH = 'max-h-80' }: { text: string | null | undefined; maxH?: string }) {
  if (!text) return <div className="text-xs italic text-slate-400">empty</div>
  return (
    <pre className={`${maxH} overflow-auto rounded-xl bg-slate-950 p-3 font-mono text-[11.5px] leading-relaxed whitespace-pre-wrap break-words text-slate-100`}>
      {text}
    </pre>
  )
}

export function JsonBlock({ value, maxH }: { value: unknown; maxH?: string }) {
  return <CodeBlock text={JSON.stringify(value, null, 2)} maxH={maxH} />
}

export function Tabs<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: { id: T; label: string; icon?: ReactNode }[] }) {
  return (
    <div className="inline-flex rounded-xl bg-slate-100 p-1" role="tablist">
      {items.map((it) => (
        <button key={it.id} role="tab" aria-selected={value === it.id} onClick={() => onChange(it.id)}
          className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${value === it.id ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-800'}`}>
          {it.icon}{it.label}
        </button>
      ))}
    </div>
  )
}

export function Meter({ value, max, tone = 'brand' }: { value: number; max: number; tone?: 'brand' | 'emerald' | 'amber' | 'rose' }) {
  const p = max > 0 ? Math.min(100, (value / max) * 100) : 0
  const bar = { brand: 'bg-brand-500', emerald: 'bg-emerald-500', amber: 'bg-amber-500', rose: 'bg-rose-500' }[tone]
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
      <div className={`h-full rounded-full ${bar} transition-all`} style={{ width: `${p}%` }} />
    </div>
  )
}

export function PageHeader({ title, subtitle, right }: { title: string; subtitle?: string; right?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-sm text-slate-500">{subtitle}</p>}
      </div>
      {right}
    </div>
  )
}
