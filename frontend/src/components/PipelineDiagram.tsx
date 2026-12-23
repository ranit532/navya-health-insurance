import {
  Activity, ArrowDown, Brain, Database, DoorOpen, Gauge, ListChecks, Search, ShieldCheck, Sparkles, UserCheck, UserRoundCog,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { ms, usd } from '../lib/format'
import { STAGE_BY_ID } from '../lib/stages'
import type { StageEvent, StageStatus } from '../lib/types'

const ICONS: Record<string, ReactNode> = {
  '0a': <DoorOpen className="size-4" />, '0b': <UserRoundCog className="size-4" />, '1': <ShieldCheck className="size-4" />,
  '2': <Database className="size-4" />, '3': <Search className="size-4" />, '4': <Gauge className="size-4" />,
  '5': <Brain className="size-4" />, '8': <ListChecks className="size-4" />, '7': <Sparkles className="size-4" />,
  '8b': <UserCheck className="size-4" />, '6': <Activity className="size-4" />,
}

type NodeState = StageStatus | 'idle' | 'active'

const NODE_STYLE: Record<NodeState, string> = {
  idle: 'bg-white ring-slate-200 text-slate-400',
  active: 'bg-brand-50 ring-brand-400 text-brand-700 animate-pulse-ring',
  ok: 'bg-emerald-50/70 ring-emerald-300 text-emerald-800',
  warn: 'bg-amber-50 ring-amber-300 text-amber-900',
  blocked: 'bg-rose-50 ring-rose-300 text-rose-800',
  failed: 'bg-rose-50 ring-rose-300 text-rose-800',
  skipped: 'bg-slate-50 ring-slate-200 text-slate-400 ring-dashed',
}
const DOT: Record<NodeState, string> = {
  idle: 'bg-slate-300', active: 'bg-brand-500', ok: 'bg-emerald-500', warn: 'bg-amber-500',
  blocked: 'bg-rose-500', failed: 'bg-rose-500', skipped: 'bg-slate-300',
}

interface Props {
  events: StageEvent[]
  shown: number // how many events are revealed (replay)
  running: boolean
  selected: string | null
  onSelect: (id: string) => void
  backend: 'local' | 'aws'
}

function Node({ id, state, ev, selected, onSelect, backend }: { id: string; state: NodeState; ev?: StageEvent; selected: boolean; onSelect: (id: string) => void; backend: 'local' | 'aws' }) {
  const m = STAGE_BY_ID[id]
  return (
    <button
      type="button"
      data-testid={`stage-${id}`}
      data-state={state}
      onClick={() => onSelect(id)}
      className={`group relative w-full min-w-0 rounded-2xl p-3 text-left ring-1 transition hover:-translate-y-0.5 hover:shadow-md ${NODE_STYLE[state]} ${selected ? 'outline-2 outline-offset-2 outline-brand-500' : ''}`}
      aria-label={`Stage ${id} ${m.name}: ${state}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 rounded-lg bg-white/80 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-slate-700 ring-1 ring-slate-200">
          {ICONS[id]} {id}
        </span>
        <span className={`size-2.5 rounded-full ${DOT[state]} ${state === 'active' ? 'animate-ping' : ''}`} />
      </div>
      <div className="mt-2 truncate text-sm font-semibold text-slate-900">{m.short}</div>
      <div className="truncate text-[11px] text-slate-500" title={backend === 'aws' ? m.aws : m.local}>
        {backend === 'aws' ? m.aws : m.local}
      </div>
      <div className="mt-2 text-[11px] text-slate-500">
        <div>{ev ? (ev.status === 'skipped' ? 'skipped' : ms(ev.duration_ms)) : state === 'active' ? 'running…' : '—'}</div>
        {ev && ev.tokens_in + ev.tokens_out > 0 && <div className="truncate font-mono">{ev.tokens_in + ev.tokens_out} tok · {usd(ev.cost_usd)}</div>}
      </div>
    </button>
  )
}

function Connector({ on, vertical = false }: { on: boolean; vertical?: boolean }) {
  if (vertical) {
    return (
      <div className="flex justify-end pr-[9%]" aria-hidden>
        <div className={`flex h-7 w-0.5 items-end justify-center ${on ? 'bg-brand-400' : 'bg-slate-200'}`}>
          <ArrowDown className={`-mb-2 size-3.5 ${on ? 'text-brand-500' : 'text-slate-300'}`} />
        </div>
      </div>
    )
  }
  return (
    <div className="hidden w-6 shrink-0 items-center md:flex" aria-hidden>
      <div className={`h-0.5 w-full rounded ${on ? 'flow-line animate-flow' : 'bg-slate-200'}`} />
    </div>
  )
}

export default function PipelineDiagram({ events, shown, running, selected, onSelect, backend }: Props) {
  const visible = events.slice(0, shown)
  const byStage: Record<string, StageEvent> = Object.fromEntries(visible.map((e) => [e.stage, e]))
  const allDone = shown >= events.length && !running
  const nextStage = events[shown]?.stage
  const state = (id: string): NodeState => {
    if (byStage[id]) return byStage[id].status
    if (nextStage === id || (running && shown >= events.length && id === firstMissing(byStage))) return 'active'
    return 'idle'
  }
  const row1 = ['0a', '0b', '1', '2', '3']
  const row2 = ['4', '5', '8', '7', '8b']
  const lit = (a: string, b: string) => Boolean(byStage[a] && byStage[b])
  return (
    <div className="space-y-2" data-testid="pipeline-diagram">
      <div className="flex flex-col gap-2 md:flex-row md:items-stretch">
        {row1.map((id, i) => (
          <div key={id} className="contents">
            <Node id={id} state={state(id)} ev={byStage[id]} selected={selected === id} onSelect={onSelect} backend={backend} />
            {i < row1.length - 1 && <Connector on={lit(id, row1[i + 1])} />}
          </div>
        ))}
      </div>
      <Connector vertical on={lit('3', '4') || Boolean(byStage['4'])} />
      <div className="flex flex-col gap-2 md:flex-row-reverse md:items-stretch">
        {row2.map((id, i) => (
          <div key={id} className="contents">
            <Node id={id} state={state(id)} ev={byStage[id]} selected={selected === id} onSelect={onSelect} backend={backend} />
            {i < row2.length - 1 && <Connector on={lit(id, row2[i + 1])} />}
          </div>
        ))}
      </div>
      <button type="button" data-testid="stage-6" onClick={() => onSelect('6')}
        className={`mt-1 flex w-full items-center justify-between gap-3 rounded-2xl px-4 py-2.5 text-left ring-1 transition ${NODE_STYLE[state('6')]} ${selected === '6' ? 'outline-2 outline-offset-2 outline-brand-500' : ''}`}>
        <span className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          {ICONS['6']} <span className="font-mono text-xs">6</span> Observability
          <span className="hidden text-xs font-normal text-slate-500 sm:inline">· {backend === 'aws' ? STAGE_BY_ID['6'].aws : STAGE_BY_ID['6'].local} · spans for every stage</span>
        </span>
        <span className="text-xs text-slate-500">{byStage['6'] ? `${byStage['6'].details.spans ?? 0} spans` : allDone ? '' : 'collecting…'}</span>
      </button>
    </div>
  )
}

function firstMissing(byStage: Record<string, StageEvent>): string | undefined {
  return ['0a', '0b', '1', '2', '3', '4', '5', '8', '7', '8b', '6'].find((s) => !byStage[s])
}
