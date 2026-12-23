import { createContext, useContext } from 'react'
import type { Me } from './types'

export interface AuthState {
  me: Me | null
  loginDemo: (userId: string) => Promise<void>
  logout: () => void
}

export const AuthCtx = createContext<AuthState | null>(null)

export function useAuth(): AuthState {
  const v = useContext(AuthCtx)
  if (!v) throw new Error('useAuth outside AuthProvider')
  return v
}
