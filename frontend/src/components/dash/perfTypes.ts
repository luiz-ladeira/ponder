/**
 * The two answers of GET /api/admin/performance. `?part=status` is the live
 * part (polled); `?part=period&range=` is the part a Period change scopes.
 * A missing number stays null: it is never turned into 0, because 0 would read
 * as a measurement.
 */

export type PerfRange = '24h' | '7d' | '30d' | 'all'

export interface Attention { severity: 'warning' | 'critical'; code: string; label: string; link: string | null }

export interface SourcesStatus {
  checked_at: string | null
  europe_pmc: { search: string | null; fulltext: string | null; detail: string; search_detail: string; fulltext_detail: string }
  ncbi_pmc: { fulltext: string | null; detail: string }
  message: string
  probe_seconds: { search: number | null; fulltext: number | null; ncbi: number | null }
}

export interface LiveRow {
  job_id: string; kind: string; label: string; project_name: string | null; run_by: string | null
  status: 'queued' | 'running'; stage: string | null
  running_for_s: number | null; queue_wait_s: number | null
  tokens_total: number; est_usd: number | null; model: string | null
}

export interface StatusPayload {
  generated_at: string | null
  sources: SourcesStatus | null
  limiter: { max_concurrent: number; inflight: number; blocked: number; budget_use: number | null } | null
  running: { running: number; queued: number; oldest_queued_s: number | null; since: string | null; rows: LiveRow[] }
  last_24h: { done: number; failed: number; interrupted: number; cancelled: number; failure_rate: number | null }
  latency: {
    kind: string; n: number; p50_s: number | null; p90_s: number | null
    baseline_p50_s: number | null; baseline_n: number; ratio: number | null
  }
  last_success: { ended_at: string; label: string } | null
  spend: { today_usd: number | null; today_unpriced_tokens: number; usual_day_usd: number | null }
  metering: {
    since: string | null; calls_unattributed: number; runs_not_recorded: number
    calls_not_counted: number; lost_runs: number
  }
  price_table: { as_of: string | null; stale: boolean }
  attention: Attention[]
  not_evaluated: string[]
}

export interface OutcomeRow {
  kind: string; label: string; done: number; failed: number; interrupted: number; cancelled: number
  success_rate: number | null; p50_s: number | null
}
export interface DailyRow {
  day: string; done: number; failed: number; cancelled: number
  est_usd: number | null; unpriced_tokens: number
  p50_s: number | null; p90_s: number | null; n_timed: number
}
export interface StageRow { stage: string; runs: number; p50_s: number | null; p90_s: number | null; max_s: number | null }
export interface ModelRow {
  model: string; calls: number; retries: number; errors: number
  input_tokens: number; output_tokens: number; total_tokens: number; est_usd: number | null
}
export interface CostRow {
  run_id: string; label: string; kind: string; status: string; model: string | null
  started_at: string | null; duration_s: number | null; total_tokens: number; est_usd: number | null
}

export interface PeriodPayload {
  generated_at: string | null
  range: PerfRange | null
  outcomes: OutcomeRow[]
  daily: DailyRow[]
  spend: { est_usd: number | null; unpriced_tokens: number; previous_est_usd: number | null }
  by_stage: StageRow[]
  stage_rows_skipped: number
  by_model: ModelRow[]
  costliest: { rows: CostRow[]; total_runs: number; total_usd: number | null }
  fulltext: { europepmc: number; pmc: number; other: number; failed: number; success_rate: number | null }
  price_table: { as_of: string | null; note: string }
}

type Obj = Record<string, unknown>
const obj = (v: unknown): Obj | null => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Obj) : null)
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const count = (v: unknown): number => num(v) ?? 0
const str = (v: unknown): string | null => (typeof v === 'string' ? v : null)
const list = <T,>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : [])

/** The status, or null when the answer is not an object at all. Absent branches stay null. */
export function normaliseStatus(raw: unknown): StatusPayload | null {
  const r = obj(raw)
  if (!r) return null
  const src = obj(r.sources)
  const epmc = obj(src?.europe_pmc)
  const ncbi = obj(src?.ncbi_pmc)
  const probe = obj(src?.probe_seconds)
  const lim = obj(r.limiter)
  const run = obj(r.running)
  const l24 = obj(r.last_24h)
  const lat = obj(r.latency)
  const ls = obj(r.last_success)
  const sp = obj(r.spend)
  const met = obj(r.metering)
  const pt = obj(r.price_table)
  return {
    generated_at: str(r.generated_at),
    sources: src && epmc && ncbi ? {
      checked_at: str(src.checked_at),
      europe_pmc: {
        search: str(epmc.search), fulltext: str(epmc.fulltext), detail: str(epmc.detail) ?? '',
        search_detail: str(epmc.search_detail) ?? str(epmc.detail) ?? '',
        fulltext_detail: str(epmc.fulltext_detail) ?? str(epmc.detail) ?? '',
      },
      ncbi_pmc: { fulltext: str(ncbi.fulltext), detail: str(ncbi.detail) ?? '' },
      message: str(src.message) ?? '',
      probe_seconds: { search: num(probe?.search), fulltext: num(probe?.fulltext), ncbi: num(probe?.ncbi) },
    } : null,
    limiter: lim ? {
      max_concurrent: count(lim.max_concurrent), inflight: count(lim.inflight),
      blocked: count(lim.blocked), budget_use: num(lim.budget_use),
    } : null,
    running: {
      running: count(run?.running), queued: count(run?.queued), oldest_queued_s: num(run?.oldest_queued_s),
      since: str(run?.since), rows: list<LiveRow>(run?.rows),
    },
    last_24h: {
      done: count(l24?.done), failed: count(l24?.failed), interrupted: count(l24?.interrupted),
      cancelled: count(l24?.cancelled), failure_rate: num(l24?.failure_rate),
    },
    latency: {
      kind: str(lat?.kind) ?? 'ker_evaluation', n: count(lat?.n), p50_s: num(lat?.p50_s), p90_s: num(lat?.p90_s),
      baseline_p50_s: num(lat?.baseline_p50_s), baseline_n: count(lat?.baseline_n), ratio: num(lat?.ratio),
    },
    last_success: ls && str(ls.ended_at) ? { ended_at: str(ls.ended_at) as string, label: str(ls.label) ?? '' } : null,
    spend: {
      today_usd: num(sp?.today_usd), today_unpriced_tokens: count(sp?.today_unpriced_tokens),
      usual_day_usd: num(sp?.usual_day_usd),
    },
    metering: {
      since: str(met?.since), calls_unattributed: count(met?.calls_unattributed),
      runs_not_recorded: count(met?.runs_not_recorded), calls_not_counted: count(met?.calls_not_counted),
      lost_runs: count(met?.lost_runs),
    },
    price_table: { as_of: str(pt?.as_of), stale: pt?.stale === true },
    attention: list<Attention>(r.attention),
    not_evaluated: list<string>(r.not_evaluated),
  }
}

/** The period part. `range` is what the server says it answered, never the one asked for. */
export function normalisePeriod(raw: unknown): PeriodPayload | null {
  const r = obj(raw)
  if (!r) return null
  const sp = obj(r.spend)
  const cost = obj(r.costliest)
  const ft = obj(r.fulltext)
  const pt = obj(r.price_table)
  return {
    generated_at: str(r.generated_at),
    range: (str(r.range) as PerfRange | null) ?? null,
    outcomes: list<OutcomeRow>(r.outcomes),
    daily: list<DailyRow>(r.daily),
    spend: { est_usd: num(sp?.est_usd), unpriced_tokens: count(sp?.unpriced_tokens), previous_est_usd: num(sp?.previous_est_usd) },
    by_stage: list<StageRow>(r.by_stage),
    stage_rows_skipped: count(r.stage_rows_skipped),
    by_model: list<ModelRow>(r.by_model),
    costliest: { rows: list<CostRow>(cost?.rows), total_runs: count(cost?.total_runs), total_usd: num(cost?.total_usd) },
    fulltext: {
      europepmc: count(ft?.europepmc), pmc: count(ft?.pmc), other: count(ft?.other),
      failed: count(ft?.failed), success_rate: num(ft?.success_rate),
    },
    price_table: { as_of: str(pt?.as_of), note: str(pt?.note) ?? '' },
  }
}

// ---- the three tab parts: indicators, usage, maintenance ---------------------

export interface AssessCounts { entities: number | null; versions: number | null; added_30d: number | null; reference: number | null }
export interface IndicatorsPayload {
  generated_at: string | null
  assessments: {
    ker: AssessCounts
    ke: AssessCounts & { incomplete: number | null }
    aop: AssessCounts
    authored: { ke: number | null; ker: number | null } | null
    reference_release: { release_date: string | null; retrieved_at: string | null } | null
  }
  evidence: {
    banked: number | null; validated: number | null; unvalidated: number | null; unresolved: number | null
    rejected: number | null; decided: number | null; rejection_pct: number | null
    merge_queue: number | null; merge_oldest_at: string | null
  }
  methods: { total: number | null; approved: number | null; draft: number | null
             rejected: number | null; added_30d: number | null } | null
  exports: { counting_since: string | null; total: number | null; last_30d: number | null
             by_format: { format: string; downloads: number }[] } | null
}

export interface UsagePayload {
  generated_at: string | null
  accounts: { approved: number | null; admins: number | null; pending: number | null
              oldest_pending_at: string | null; signups_30d: number | null }
  signed_in: { users: number | null; session_days: number | null }
  ran: { d7: number | null; d30: number | null }
  voters_30d: number | null
  votes_30d: { cast: number | null; accepted: number | null; rejected: number | null }
  projects: { total: number | null; new_30d: number | null; join_requests_pending: number | null; oldest_request_at: string | null }
  metered_since: string | null
  weekly_users: { week: string; users: number }[]
}

export interface Actor { id: string; name: string | null }
export type BackupEvent = 'backup' | 'backup_failed' | 'prune' | 'download' | 'kek_download' | 'reauth_failed'
export interface BackupItem {
  name: string; created_at: string | null; label: string | null; size_bytes: number | null; files: number | null
  kek_id: string | null; download_count: number; last_downloaded_at: string | null; last_downloaded_by: Actor | null
}
export interface BackupHistoryRow {
  at: string | null; event: BackupEvent | string; actor: Actor | null; backup: string | null; detail: string | null
}
export interface MaintenancePayload {
  generated_at: string | null
  backup: {
    last: { at: string | null; age_s: number | null; label: string | null; size_bytes: number | null; files: number | null } | null
    count: number | null; level: 'ok' | 'warn' | 'bad'; warn_days: number | null; bad_days: number | null
    retention_days: number | null
    last_attempt: { at: string | null; ok: boolean; error: string | null; trigger: string | null; actor: Actor | null } | null
    items: BackupItem[]
    history: BackupHistoryRow[]
  }
  database: { files: { role: string; size_bytes: number | null }[]; total_bytes: number | null } | null
  snapshot: { release_date: string | null; retrieved_at: string | null } | null
  price_table: { as_of: string | null; stale: boolean }
}

/** True when every key is present, even as null: an absent key is a malformed answer, not an unknown. */
const has = (o: Obj, ...keys: string[]) => keys.every((k) => k in o)
const level = (v: unknown): 'ok' | 'warn' | 'bad' => (v === 'ok' || v === 'warn' ? v : 'bad')

function assess(v: unknown): AssessCounts | null {
  const o = obj(v)
  return o ? { entities: num(o.entities), versions: num(o.versions), added_30d: num(o.added_30d), reference: num(o.reference) } : null
}

export function normaliseIndicators(raw: unknown): IndicatorsPayload | null {
  const r = obj(raw)
  const a = obj(r?.assessments)
  const ev = obj(r?.evidence)
  if (!r || !a || !ev || !has(r, 'methods', 'exports') || !has(a, 'authored', 'reference_release')) return null
  const ker = assess(a.ker), ke = assess(a.ke), aop = assess(a.aop)
  if (!ker || !ke || !aop) return null
  const au = obj(a.authored)
  const rel = obj(a.reference_release)
  const ex = obj(r.exports)
  const me = obj(r.methods)
  return {
    generated_at: str(r.generated_at),
    assessments: {
      ker, ke: { ...ke, incomplete: num(obj(a.ke)?.incomplete) }, aop,
      authored: au ? { ke: num(au.ke), ker: num(au.ker) } : null,
      reference_release: rel ? { release_date: str(rel.release_date), retrieved_at: str(rel.retrieved_at) } : null,
    },
    evidence: {
      banked: num(ev.banked), validated: num(ev.validated), unvalidated: num(ev.unvalidated),
      unresolved: num(ev.unresolved), rejected: num(ev.rejected), decided: num(ev.decided),
      rejection_pct: num(ev.rejection_pct), merge_queue: num(ev.merge_queue), merge_oldest_at: str(ev.merge_oldest_at),
    },
    methods: me ? {
      total: num(me.total), approved: num(me.approved), draft: num(me.draft),
      rejected: num(me.rejected), added_30d: num(me.added_30d),
    } : null,
    exports: ex ? {
      counting_since: str(ex.counting_since), total: num(ex.total), last_30d: num(ex.last_30d),
      by_format: list<{ format?: unknown; downloads?: unknown }>(ex.by_format)
        .map((f) => ({ format: str(f?.format) ?? 'other', downloads: count(f?.downloads) })),
    } : null,
  }
}

export function normaliseUsage(raw: unknown): UsagePayload | null {
  const r = obj(raw)
  const acc = obj(r?.accounts), si = obj(r?.signed_in), ran = obj(r?.ran), votes = obj(r?.votes_30d), pr = obj(r?.projects)
  if (!r || !acc || !si || !ran || !votes || !pr || !has(r, 'metered_since', 'voters_30d') || !Array.isArray(r.weekly_users)) return null
  return {
    generated_at: str(r.generated_at),
    accounts: { approved: num(acc.approved), admins: num(acc.admins), pending: num(acc.pending),
                oldest_pending_at: str(acc.oldest_pending_at), signups_30d: num(acc.signups_30d) },
    signed_in: { users: num(si.users), session_days: num(si.session_days) },
    ran: { d7: num(ran.d7), d30: num(ran.d30) },
    voters_30d: num(r.voters_30d),
    votes_30d: { cast: num(votes.cast), accepted: num(votes.accepted), rejected: num(votes.rejected) },
    projects: { total: num(pr.total), new_30d: num(pr.new_30d), join_requests_pending: num(pr.join_requests_pending),
                oldest_request_at: str(pr.oldest_request_at) },
    metered_since: str(r.metered_since),
    weekly_users: list<{ week?: unknown; users?: unknown }>(r.weekly_users)
      .filter((w) => str(w?.week) && num(w?.users) != null)
      .map((w) => ({ week: w.week as string, users: w.users as number })),
  }
}

const actor = (v: unknown): Actor | null => {
  const o = obj(v)
  return o && str(o.id) ? { id: o.id as string, name: str(o.name) } : null
}

export function normaliseMaintenance(raw: unknown): MaintenancePayload | null {
  const r = obj(raw)
  const b = obj(r?.backup)
  const pt = obj(r?.price_table)
  if (!r || !b || !pt || !has(r, 'database', 'snapshot') || !has(b, 'last')) return null
  const last = obj(b.last)
  const attempt = obj(b.last_attempt)
  const db = obj(r.database)
  const snap = obj(r.snapshot)
  return {
    generated_at: str(r.generated_at),
    backup: {
      last: last ? { at: str(last.at), age_s: num(last.age_s), label: str(last.label), size_bytes: num(last.size_bytes), files: num(last.files) } : null,
      count: num(b.count), level: level(b.level), warn_days: num(b.warn_days), bad_days: num(b.bad_days),
      retention_days: num(b.retention_days),
      last_attempt: attempt ? { at: str(attempt.at), ok: attempt.ok !== false, error: str(attempt.error),
                                trigger: str(attempt.trigger), actor: actor(attempt.actor) } : null,
      items: list<Obj>(b.items).filter((i) => str(i?.name)).map((i) => ({
        name: i.name as string, created_at: str(i.created_at), label: str(i.label), size_bytes: num(i.size_bytes),
        files: num(i.files), kek_id: str(i.kek_id), download_count: count(i.download_count),
        last_downloaded_at: str(i.last_downloaded_at), last_downloaded_by: actor(i.last_downloaded_by),
      })),
      history: list<Obj>(b.history).filter((h) => obj(h)).map((h) => ({
        at: str(h.at), event: str(h.event) ?? 'unknown', actor: actor(h.actor), backup: str(h.backup), detail: str(h.detail),
      })),
    },
    database: db ? {
      files: list<{ role?: unknown; size_bytes?: unknown }>(db.files).map((f) => ({ role: str(f?.role) ?? '', size_bytes: num(f?.size_bytes) })),
      total_bytes: num(db.total_bytes),
    } : null,
    snapshot: snap ? { release_date: str(snap.release_date), retrieved_at: str(snap.retrieved_at) } : null,
    price_table: { as_of: str(pt.as_of), stale: pt.stale === true },
  }
}
