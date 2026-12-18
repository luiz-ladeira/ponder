/** The payload of GET /api/admin/performance. Every list may be empty and every number may be null. */
import type { SourceStatus } from '../../sources'

export type PerfRange = '24h' | '7d' | '30d' | 'all'

export interface TokenRow {
  input_tokens: number
  output_tokens: number
  cache_read_tokens: number
  cache_write_tokens: number
  total_tokens: number
  est_usd: number | null
}
export interface ModelRow extends TokenRow { model: string }
export interface DayRow extends TokenRow {
  day: string
  model_breakdown: { model: string; input_tokens: number; output_tokens: number; est_usd: number | null }[]
}
export interface RunCostRow extends TokenRow {
  run_id: string; kind: string; label: string; model: string | null; started_at: string
  duration_s: number | null; status: string; papers_read: number | null
  calls: number; retries: number; errors: number
}
export interface RunningRow {
  job_id: string; kind: string; label: string; project_name: string | null; run_by: string | null
  status: 'queued' | 'running'; stage: string | null
  progress_done: number | null; progress_total: number | null
  running_for_s: number | null; queue_wait_s: number | null
  tokens_input: number; tokens_output: number; est_usd: number | null; model: string | null
}
export interface TimeRow { runs: number; mean_s: number | null; p50_s: number | null; p90_s: number | null; max_s: number | null }
export interface Previous {
  runs: number | null; tokens_total: number | null; est_usd: number | null
  median_duration_s: number | null; error_rate: number | null
}
export interface Attention { severity: 'warning' | 'critical'; code: string; label: string; link: string | null }

export interface PerfPayload {
  generated_at: string | null
  range: PerfRange
  sources: SourceStatus | null
  users: { signed_in_now: number; rows: { display_name: string; role: string; signed_in_since: string | null; last_active: string | null }[] }
  running: { running: number; queued: number; rows: RunningRow[] }
  kpis: {
    runs: number; failed: number; error_rate: number | null; tokens_total: number
    est_usd: number | null; median_duration_s: number | null; median_papers_per_ker: number | null
    previous: Previous
  }
  time: {
    by_stage: (TimeRow & { stage: string })[]
    by_ker: (TimeRow & { ker_id: string })[]
    run_durations_s: number[]
  }
  cost: { by_model: ModelRow[]; by_day: DayRow[]; by_run: RunCostRow[] }
  sources_usage: { rows: { source: 'europepmc' | 'pmc'; fulltexts: number; share: number | null; failures: number }[] }
  attention: Attention[]
  price_table: { as_of: string | null; models: Record<string, Record<string, number>>; note: string }
  unattributed: { calls: number }
}

/** A payload with every part present, so the view never tests for a missing branch. */
export function normalise(raw: unknown, range: PerfRange): PerfPayload {
  const r = (raw && typeof raw === 'object' ? raw : {}) as Partial<PerfPayload>
  const k = r.kpis
  return {
    generated_at: r.generated_at ?? null,
    range: r.range ?? range,
    sources: r.sources && r.sources.europe_pmc && r.sources.ncbi_pmc ? r.sources : null,
    users: { signed_in_now: r.users?.signed_in_now ?? 0, rows: r.users?.rows ?? [] },
    running: { running: r.running?.running ?? 0, queued: r.running?.queued ?? 0, rows: r.running?.rows ?? [] },
    kpis: {
      runs: k?.runs ?? 0, failed: k?.failed ?? 0, error_rate: k?.error_rate ?? null,
      tokens_total: k?.tokens_total ?? 0, est_usd: k?.est_usd ?? null,
      median_duration_s: k?.median_duration_s ?? null,
      median_papers_per_ker: k?.median_papers_per_ker ?? null,
      previous: {
        runs: k?.previous?.runs ?? null, tokens_total: k?.previous?.tokens_total ?? null,
        est_usd: k?.previous?.est_usd ?? null,
        median_duration_s: k?.previous?.median_duration_s ?? null,
        error_rate: k?.previous?.error_rate ?? null,
      },
    },
    time: {
      by_stage: r.time?.by_stage ?? [], by_ker: r.time?.by_ker ?? [],
      run_durations_s: r.time?.run_durations_s ?? [],
    },
    cost: {
      by_model: r.cost?.by_model ?? [], by_day: r.cost?.by_day ?? [], by_run: r.cost?.by_run ?? [],
    },
    sources_usage: { rows: r.sources_usage?.rows ?? [] },
    attention: r.attention ?? [],
    price_table: {
      as_of: r.price_table?.as_of ?? null, models: r.price_table?.models ?? {},
      note: r.price_table?.note ?? '',
    },
    unattributed: { calls: r.unattributed?.calls ?? 0 },
  }
}
