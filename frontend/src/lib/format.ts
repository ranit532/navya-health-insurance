export function usd(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  if (n === 0) return '$0'
  if (n < 0.01) return `$${n.toFixed(5)}`
  return `$${n.toFixed(2)}`
}

export function ms(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  if (n < 1) return `${(n * 1000).toFixed(0)} µs`
  if (n < 1000) return `${n.toFixed(1)} ms`
  return `${(n / 1000).toFixed(2)} s`
}

export function num(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  return new Intl.NumberFormat('en-IN').format(n)
}

export function inr(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  return `₹${new Intl.NumberFormat('en-IN').format(n)}`
}

export function pct(n: number | null | undefined, digits = 0): string {
  if (n === null || n === undefined) return '-'
  return `${(n * 100).toFixed(digits)}%`
}

export function ago(epochSeconds: number, now: number = Date.now() / 1000): string {
  const s = Math.max(0, Math.round(now - epochSeconds))
  if (s < 60) return `${s}s ago`
  if (s < 3600) return `${Math.floor(s / 60)}m ago`
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`
  return `${Math.floor(s / 86400)}d ago`
}

export function title(s: string): string {
  return s.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())
}

export const TERMINAL = new Set(['completed', 'blocked', 'failed', 'needs_human'])
export function isTerminal(status: string): boolean { return TERMINAL.has(status) }
