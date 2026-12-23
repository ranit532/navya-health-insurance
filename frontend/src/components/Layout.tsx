import {
  Activity, BarChart3, Boxes, ClipboardCheck, FlaskConical, LayoutDashboard, LogOut, Menu, MessageSquareText, Network, ShieldCheck, Table2, X,
} from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { NavLink, Outlet } from 'react-router'
import { useAuth } from '../lib/authContext'
import type { Role } from '../lib/types'

interface NavItem { to: string; label: string; icon: ReactNode; roles?: Role[] }
const NAV: NavItem[] = [
  { to: '/', label: 'Overview', icon: <LayoutDashboard className="size-4" /> },
  { to: '/copilot', label: 'Copilot', icon: <MessageSquareText className="size-4" /> },
  { to: '/trace', label: 'Pipeline trace', icon: <Activity className="size-4" /> },
  { to: '/data', label: 'Data explorer', icon: <Table2 className="size-4" /> },
  { to: '/test-lab', label: 'Test lab', icon: <FlaskConical className="size-4" />, roles: ['adjuster', 'admin'] },
  { to: '/review', label: 'Adjuster queue', icon: <ClipboardCheck className="size-4" />, roles: ['adjuster', 'admin'] },
  { to: '/evals', label: 'Evaluations', icon: <BarChart3 className="size-4" /> },
  { to: '/architecture', label: 'Architecture', icon: <Network className="size-4" /> },
]

function Brand() {
  return (
    <div className="flex items-center gap-2.5 px-2">
      <div className="grid size-9 place-items-center rounded-xl bg-gradient-to-br from-brand-500 to-violet-500 text-white shadow-lg shadow-brand-500/30">
        <ShieldCheck className="size-5" />
      </div>
      <div className="leading-tight">
        <div className="text-sm font-semibold text-white">Claim Copilot</div>
        <div className="text-[11px] text-slate-400">Navya Health · synthetic</div>
      </div>
    </div>
  )
}

export default function Layout({ banner }: { banner?: ReactNode }) {
  const { me, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const items = NAV.filter((n) => !n.roles || (me && n.roles.includes(me.role)))
  const nav = (
    <nav className="mt-6 flex flex-col gap-0.5">
      {items.map((n) => (
        <NavLink key={n.to} to={n.to} end={n.to === '/'} onClick={() => setOpen(false)}
          className={({ isActive }) => `flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition ${isActive ? 'bg-white/10 text-white shadow-inner' : 'text-slate-400 hover:bg-white/5 hover:text-slate-100'}`}>
          {n.icon}{n.label}
        </NavLink>
      ))}
    </nav>
  )
  const user = me && (
    <div className="rounded-xl bg-white/5 p-3 ring-1 ring-white/10">
      <div className="truncate text-sm font-medium text-white" data-testid="whoami">{me.name}</div>
      <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-slate-400">
        <span className="rounded bg-brand-500/20 px-1.5 py-0.5 font-semibold text-brand-100 uppercase">{me.role}</span>
        <span className="truncate">{me.tenant_id}</span>
        {me.mfa && <span className="text-emerald-400">MFA</span>}
      </div>
      <button onClick={logout} className="mt-2.5 flex w-full items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs text-slate-300 ring-1 ring-white/10 hover:bg-white/10">
        <LogOut className="size-3.5" /> Sign out
      </button>
    </div>
  )
  return (
    <div className="min-h-screen bg-slate-50">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col justify-between bg-slate-950 p-4 lg:flex">
        <div><Brand />{nav}</div>
        <div className="space-y-3">
          {user}
          <div className="flex items-center gap-1.5 px-1 text-[10px] text-slate-500"><Boxes className="size-3" /> Synthetic data. A human adjuster decides every claim.</div>
        </div>
      </aside>
      <header className="sticky top-0 z-20 flex items-center justify-between bg-slate-950 px-4 py-3 lg:hidden">
        <Brand />
        <button className="text-slate-200" onClick={() => setOpen(true)} aria-label="Open menu"><Menu className="size-6" /></button>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-950/60 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 flex w-72 flex-col justify-between bg-slate-950 p-4">
            <div>
              <div className="flex items-center justify-between"><Brand /><button className="text-slate-300" onClick={() => setOpen(false)} aria-label="Close menu"><X className="size-5" /></button></div>
              {nav}
            </div>
            {user}
          </div>
        </div>
      )}
      <main className="lg:pl-64">
        {banner}
        <div className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8"><Outlet /></div>
      </main>
    </div>
  )
}
