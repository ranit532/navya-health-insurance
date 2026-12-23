// Minimal API client. The access token lives only in memory (never localStorage/sessionStorage).
export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000'

let token: string | null = null
export function setToken(t: string | null): void { token = t }
export function hasToken(): boolean { return token !== null }

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) { super(message); this.status = status }
}

type Listener = () => void
const unauthorizedListeners = new Set<Listener>()
export function onUnauthorized(fn: Listener): () => void {
  unauthorizedListeners.add(fn)
  return () => { unauthorizedListeners.delete(fn) }
}

async function request<T>(method: string, path: string, body?: unknown, raw = false): Promise<T> {
  const headers: Record<string, string> = {}
  if (token) headers.Authorization = `Bearer ${token}`
  let payload: BodyInit | undefined
  if (body instanceof FormData) payload = body
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  const res = await fetch(`${API_URL}${path}`, { method, headers, body: payload, credentials: 'omit' })
  if (res.status === 401) unauthorizedListeners.forEach((l) => l())
  if (!res.ok) {
    let msg = res.statusText
    try { const j = (await res.json()) as { error?: string; reason?: string }; msg = j.reason ?? j.error ?? msg } catch { /* keep status text */ }
    throw new ApiError(res.status, msg)
  }
  if (raw) return (await res.blob()) as T
  return (await res.json()) as T
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body ?? {}),
  upload: <T>(path: string, form: FormData) => request<T>('POST', path, form),
  blob: (path: string) => request<Blob>('GET', path, undefined, true),
}

/** True when the API answers /health. When it does not, the site shows the stopped state. */
export async function apiIsUp(timeoutMs = 2500): Promise<boolean> {
  const ctl = new AbortController()
  const t = setTimeout(() => ctl.abort(), timeoutMs)
  try {
    const r = await fetch(`${API_URL}/health`, { signal: ctl.signal, credentials: 'omit' })
    return r.ok
  } catch {
    return false
  } finally {
    clearTimeout(t)
  }
}
