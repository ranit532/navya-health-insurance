// API types. Model output is untrusted: it is rendered as text only, never as HTML.
export type Mode = 'MOCK' | 'DRY_RUN' | 'LIVE'
export type StageStatus = 'ok' | 'skipped' | 'blocked' | 'failed' | 'warn'
export type RunStatus = 'queued' | 'running' | 'completed' | 'blocked' | 'failed' | 'needs_human'
export type Role = 'claimant' | 'adjuster' | 'admin'
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Dict = Record<string, any>

export interface StageEvent {
  stage: string
  name: string
  status: StageStatus
  started_at: number
  duration_ms: number
  tokens_in: number
  tokens_out: number
  cost_usd: number
  input_masked: string | null
  output_masked: string | null
  details: Dict
}

export interface Totals { tokens_in: number; tokens_out: number; cost_usd: number; duration_ms: number }

export interface ScenarioCheck { check: string; expected: unknown; actual: unknown; pass: boolean }

export interface Run {
  run_id: string
  kind: 'claim_intake' | 'question'
  requested_mode: 'DRY_RUN' | 'LIVE'
  mode: Mode
  backend: 'local' | 'aws'
  status: RunStatus
  created_at: number
  events: StageEvent[]
  result: Dict | null
  trace_id: string | null
  scenario: { id: string; title: string; expectations: string[]; checks: ScenarioCheck[] | null; passed: boolean | null } | null
  totals: Totals
  input_preview: string
}

export interface RunSummary {
  run_id: string; kind: string; mode: Mode; status: RunStatus; created_at: number
  input_preview: string; totals: Totals; scenario: string | null
}

export interface Me { sub: string; role: Role; tenant_id: string; customer_id: string | null; mfa: boolean; name: string; expires_at: number }

export interface SystemStatus {
  running: boolean; backend: 'MOCK' | 'AWS'; env: string; region: string
  auto_stop_at: string | null; time_left_s: number | null; kill_switch: boolean; uptime_s: number
  today: { runs: number; tokens: number; cost_usd: number }
  tenant_tokens_used_today: number; tenant_daily_budget: number
  cache: { partitions: number; entries: number; hits: number }
  models: { primary: string; challenger: string; cheap: string }
  test_switches_allowed: boolean; aws_cost: string
}

export interface Page<T> { total: number; offset: number; limit: number; items: T[] }

export interface Scenario { id: string; title: string; description: string; expectations: string[]; needs_switches: boolean; available: boolean }

export interface ReviewItem {
  item_id: string; run_id: string; tenant_id: string; claim_id: string | null; customer_ref: string
  created: number; draft: Dict; mode: string; status: 'pending' | 'accepted' | 'corrected' | 'returned'
  reason: string; final_note: string | null; decided_by: string | null; history: Dict[]; audit?: Dict[]
}

export interface DemoUser { user_id: string; role: Role; label: string }
