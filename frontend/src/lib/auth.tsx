import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, onUnauthorized, setToken } from './api'
import { AuthCtx } from './authContext'
import type { Me } from './types'

// Token is kept in memory only: a page reload signs the user out, by design (no localStorage).
export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)

  const logout = useCallback(() => { setToken(null); setMe(null) }, [])

  const loginDemo = useCallback(async (userId: string) => {
    const r = await api.post<{ access_token: string }>('/api/auth/dev-login', { user_id: userId })
    setToken(r.access_token)
    setMe(await api.get<Me>('/api/me'))
  }, [])

  useEffect(() => onUnauthorized(logout), [logout])

  useEffect(() => {
    if (!me) return
    const ms = me.expires_at * 1000 - Date.now()
    const t = setTimeout(logout, Math.max(0, ms))
    return () => clearTimeout(t)
  }, [me, logout])

  const value = useMemo(() => ({ me, loginDemo, logout }), [me, loginDemo, logout])
  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>
}
