/** Pure helpers of the performance dashboard: wording, number formats and chart geometry. */
import { formatDuration } from '../PlatformStatus'
import type { DayRow, RunCostRow } from './perfTypes'

// ---- small samples -------------------------------------------------------

export type SampleKind = 'none' | 'tiny' | 'indicative' | 'plain'

/** Zero runs: nothing to show. Under 5: median only. 5 to 19: indicative. 20 and over: plain. */
export function sampleKind(n: number): SampleKind {
  if (n <= 0) return 'none'
  if (n < 5) return 'tiny'
  return n < 20 ? 'indicative' : 'plain'
}

export function sampleLabel(n: number): string {
  const kind = sampleKind(n)
  if (kind === 'none') return 'No runs in this period'
  return kind === 'indicative' ? `n = ${n}, indicative` : `n = ${n}`
}

/** The "n = X" of a chart frame; the empty sentence is the frame's own. */
export const nLabel = (n: number) => (n > 0 ? sampleLabel(n) : 'n = 0')

/** p90 needs at least 5 runs behind it. */
export const showP90 = (n: number) => n >= 5

// ---- numbers -------------------------------------------------------------

/** "+12% vs previous", or null where the previous figure is missing or zero. */
export function deltaText(cur: number | null | undefined, prev: number | null | undefined): string | null {
  if (cur == null || prev == null || prev === 0) return null
  const pct = Math.round(((cur - prev) / prev) * 100)
  return `${pct > 0 ? '+' : ''}${pct}% vs previous`
}

/** Dollars, never as a bare figure where it is an estimate: callers add "est.". Null reads "cost unknown". */
export function formatUsd(v: number | null | undefined): string {
  if (v == null) return 'cost unknown'
  if (v > 0 && v < 0.01) return '<$0.01'
  return `$${v.toFixed(2)}`
}

export function formatTokens(n: number | null | undefined): string {
  if (n == null) return '-'
  if (n >= 1e6) return `${(n / 1e6).toFixed(n >= 1e7 ? 0 : 1)}M`
  if (n >= 1e3) return `${(n / 1e3).toFixed(n >= 1e4 ? 0 : 1)}k`
  return String(Math.round(n))
}

export const formatInt = (n: number | null | undefined) =>
  n == null ? '-' : Math.round(n).toLocaleString('en-GB')

export function formatPct(v: number | null | undefined): string {
  return v == null ? '-' : `${Math.round(v * 1000) / 10}%`
}

export function fmtSecs(s: number | null | undefined): string {
  if (s == null) return '-'
  return s < 60 ? `${Math.round(s)} s` : formatDuration(s)
}

function two(n: number) { return String(n).padStart(2, '0') }
/** hh:mm:ss, or hh:mm without seconds, in the browser's time zone; '' for an unreadable date. */
export function clock(iso: string | Date | null | undefined, seconds = false): string {
  if (!iso) return ''
  const d = iso instanceof Date ? iso : new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return `${two(d.getHours())}:${two(d.getMinutes())}${seconds ? `:${two(d.getSeconds())}` : ''}`
}

export function dateTime(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '-'
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${clock(d)}`
}

// ---- status words --------------------------------------------------------

export type StatusWord = 'Up' | 'Slow' | 'Down' | 'Disabled' | 'Unknown'

export function statusWord(state: string | null | undefined): StatusWord {
  if (state === 'up') return 'Up'
  if (state === 'degraded') return 'Slow'
  if (state === 'down') return 'Down'
  if (state === 'disabled') return 'Disabled'
  return 'Unknown'
}

/** Same hexes as the Platform button's dots. Each also has a shape and a word. */
export const STATUS_COLOUR: Record<StatusWord, string> = {
  Up: '#4caf50', Slow: '#f0ad4e', Down: '#d9534f', Disabled: '#9aa0a6', Unknown: '#9aa0a6',
}

// ---- chart geometry ------------------------------------------------------

/** The smallest of 1, 2, 5 times a power of ten that is at least v; 1 for nothing to show. */
export function niceMax(v: number): number {
  if (!(v > 0)) return 1
  const p = Math.pow(10, Math.floor(Math.log10(v)))
  for (const m of [1, 2, 5, 10]) if (m * p >= v) return m * p
  return 10 * p
}

/** Stack segments from the baseline up: each gets a y (top edge) and a height, in a plot of `height` for `max`. */
export function stackGeometry(values: number[], max: number, height: number): { y: number; h: number }[] {
  let used = 0
  return values.map((v) => {
    const h = max > 0 ? (Math.max(0, v) / max) * height : 0
    used += h
    return { y: height - used, h }
  })
}

/** A deterministic wobble in [0, 1) so the dots of a strip do not sit on one line. */
export const jitter = (i: number) => ((i * 37) % 11) / 11

/** Ranked costs: the top `keep` runs by estimated dollars, everything else folded into "Other". */
export interface CostBar { label: string; usd: number | null; run?: RunCostRow }
export function rankCosts(runs: RunCostRow[], keep = 10): CostBar[] {
  const priced = runs.filter((r) => r.est_usd != null).sort((a, b) => (b.est_usd as number) - (a.est_usd as number))
  const rows: CostBar[] = priced.slice(0, keep).map((r) => ({ label: runLabel(r), usd: r.est_usd, run: r }))
  const rest = [...priced.slice(keep), ...runs.filter((r) => r.est_usd == null)]
  if (rest.length) {
    const sum = rest.reduce((t, r) => t + (r.est_usd ?? 0), 0)
    rows.push({ label: `Other (${rest.length} runs)`, usd: rest.some((r) => r.est_usd != null) ? sum : null })
  }
  return rows
}

export const runLabel = (r: RunCostRow) => r.label || r.kind || r.run_id

/** Consecutive days from the first to the last, so a day with no runs is an empty column. Gaps wider than 120 days are left as they are. */
export function fillDays(rows: DayRow[]): (DayRow | { day: string; empty: true })[] {
  if (rows.length === 0) return []
  const byDay = new Map(rows.map((r) => [r.day, r]))
  const days = [...byDay.keys()].sort()
  const start = Date.parse(`${days[0]}T00:00:00Z`)
  const end = Date.parse(`${days[days.length - 1]}T00:00:00Z`)
  const span = Math.round((end - start) / 86400000) + 1
  if (!(span > 0) || span > 120) return days.map((d) => byDay.get(d) as DayRow)
  const out: (DayRow | { day: string; empty: true })[] = []
  for (let i = 0; i < span; i++) {
    const d = new Date(start + i * 86400000).toISOString().slice(0, 10)
    out.push(byDay.get(d) ?? { day: d, empty: true })
  }
  return out
}

/** The p-th percentile (0 to 1) by linear interpolation; null for an empty list. */
export function percentile(values: number[], p: number): number | null {
  if (!values.length) return null
  const s = [...values].sort((a, b) => a - b)
  const x = (s.length - 1) * p
  const lo = Math.floor(x)
  return s[lo] + (s[Math.min(lo + 1, s.length - 1)] - s[lo]) * (x - lo)
}
