import { KeyRound, ShieldCheck, UserRound, Users } from 'lucide-react'
import { useState } from 'react'
import { ErrorState, Loading } from '../components/ui'
import { useAuth } from '../lib/authContext'
import { useApi } from '../lib/hooks'
import type { DemoUser } from '../lib/types'

const ICON = { claimant: <UserRound className="size-4" />, adjuster: <Users className="size-4" />, admin: <KeyRound className="size-4" /> }

export default function Login() {
  const { loginDemo } = useAuth()
  const { data, error, loading } = useApi<DemoUser[]>('/api/auth/dev-users')
  const [busy, setBusy] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const go = async (id: string) => {
    setBusy(id); setErr(null)
    try { await loginDemo(id) } catch (e) { setErr((e as Error).message) } finally { setBusy(null) }
  }
  return (
    <div className="relative grid min-h-screen place-items-center overflow-hidden bg-slate-950 p-4">
      <div className="pointer-events-none absolute -top-40 left-1/2 size-[700px] -translate-x-1/2 rounded-full bg-brand-600/30 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-40 -left-20 size-[500px] rounded-full bg-violet-600/20 blur-3xl" />
      <div className="relative w-full max-w-lg">
        <div className="mb-6 text-center">
          <div className="mx-auto grid size-12 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-violet-500 text-white shadow-xl shadow-brand-600/40"><ShieldCheck className="size-6" /></div>
          <h1 className="mt-4 text-2xl font-semibold text-white">Health Claim Copilot</h1>
          <p className="mt-1 text-sm text-slate-400">Navya Health Insurance (fictional). Synthetic data only.</p>
        </div>
        <div className="rounded-3xl bg-white/[0.04] p-5 ring-1 ring-white/10 backdrop-blur">
          <div className="mb-3 flex items-center justify-between">
            <div className="text-sm font-medium text-slate-200">Sign in as a demo user</div>
            <span className="chip mock-stripes bg-amber-500/10 text-amber-300 ring-amber-500/40">MOCK login</span>
          </div>
          {loading && <Loading />}
          {error && <ErrorState message="Dev login is only available in MOCK mode. In AWS the app uses Cognito (authorization code + PKCE)." />}
          {err && <div className="mb-3"><ErrorState message={err} /></div>}
          <div className="grid gap-2">
            {data?.map((u) => (
              <button key={u.user_id} data-testid={`login-${u.user_id}`} disabled={busy !== null} onClick={() => void go(u.user_id)}
                className="group flex items-center gap-3 rounded-2xl bg-white/[0.03] p-3 text-left ring-1 ring-white/10 transition hover:bg-white/[0.08] hover:ring-brand-400/50 disabled:opacity-60">
                <span className={`grid size-9 place-items-center rounded-xl ${u.role === 'admin' ? 'bg-rose-500/15 text-rose-300' : u.role === 'adjuster' ? 'bg-sky-500/15 text-sky-300' : 'bg-emerald-500/15 text-emerald-300'}`}>{ICON[u.role]}</span>
                <span className="flex-1"><span className="block text-sm font-medium text-slate-100">{u.label}</span><span className="block text-[11px] text-slate-400 uppercase">{u.role}{u.role !== 'claimant' ? ' · MFA' : ''}</span></span>
                {busy === u.user_id && <span className="text-xs text-slate-400">signing in…</span>}
              </button>
            ))}
          </div>
          <p className="mt-4 text-[11px] leading-relaxed text-slate-500">The token is kept in memory only, so reloading the page signs you out. Tenant, role and customer come from the token and never from a request body.</p>
        </div>
      </div>
    </div>
  )
}
