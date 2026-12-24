import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'
import { isTerminal } from './format'
import type { Run } from './types'

export function useApi<T>(path: string | null, deps: unknown[] = []) {
  const [tick, setTick] = useState(0)
  const key = path === null ? null : `${path}#${tick}#${JSON.stringify(deps)}`
  const [state, setState] = useState<{ key: string | null; data: T | null; error: string | null }>({ key: null, data: null, error: null })
  const reload = useCallback(() => setTick((t) => t + 1), [])
  useEffect(() => {
    if (path === null || key === null) return
    let live = true
    api.get<T>(path)
      .then((d) => { if (live) setState({ key, data: d, error: null }) })
      .catch((e: Error) => { if (live) setState((s) => ({ key, data: s.data, error: e.message })) })
    return () => { live = false }
  }, [path, key])
  const loading = key !== null && state.key !== key
  return { data: path === null ? null : state.data, error: loading ? null : state.error, loading, reload }
}

/** Polls GET /api/runs/{id} until the run reaches a terminal state (ADR-0003). */
export function useRun(runId: string | null, intervalMs = 700) {
  const [state, setState] = useState<{ id: string | null; run: Run | null; error: string | null }>({ id: null, run: null, error: null })
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  useEffect(() => {
    if (!runId) return
    let live = true
    const poll = async () => {
      try {
        const r = await api.get<Run>(`/api/runs/${runId}`)
        if (!live) return
        setState({ id: runId, run: r, error: null })
        const scenarioPending = r.scenario !== null && r.scenario.checks === null
        if (!isTerminal(r.status) || scenarioPending) timer.current = setTimeout(() => void poll(), intervalMs)
      } catch (e) {
        if (live) setState({ id: runId, run: null, error: (e as Error).message })
      }
    }
    void poll()
    return () => { live = false; if (timer.current) clearTimeout(timer.current) }
  }, [runId, intervalMs])
  const mine = state.id === runId
  return { run: mine ? state.run : null, error: mine ? state.error : null }
}

/** Replays recorded stage events one by one so the diagram lights up in order. */
export function useReplay(count: number, stepMs = 220) {
  const [shown, setShown] = useState(0)
  useEffect(() => {
    if (shown >= count) return
    const t = setTimeout(() => setShown((s) => Math.min(count, s + 1)), shown === 0 ? 80 : stepMs)
    return () => clearTimeout(t)
  }, [shown, count, stepMs])
  const restart = useCallback(() => setShown(0), [])
  return { shown, restart, done: shown >= count }
}
