/** Pure helpers of the platform health page: wording, number formats, levels and chart geometry. */
import { formatDuration } from '../PlatformStatus'
import type { DailyRow } from './perfTypes'

// ---- small samples -------------------------------------------------------

export type SampleKind = 'none' | 'tiny' | 'indicative' | 'plain'

/** Zero runs: nothing to show. Under 5: the count alone. 5 to 19: indicative. 20 and over: plain. */
export function sampleKind(n: number): SampleKind {
  if (n <= 0) return 'none'
  if (n < 5) return 'tiny'
  return n < 20 ? 'indicative' : 'plain'
}

/** p90 needs at least 5 runs behind it. */
export const showP90 = (n: number) => n >= 5

// ---- numbers -------------------------------------------------------------

/** "+12% vs previous", or null where the previous figure is missing or zero. */
export function deltaText(cur: number | null | undefined, prev: number | null | undefined): string | null {
  if (cur == null || prev == null || prev === 0) return null
  const pct = Math.round(((cur - prev) / prev) * 100)
  return `${pct > 0 ? '+' : ''}${pct}% vs previous`
}

/** Dollars. Callers add "est.". Null reads "cost unknown". */
export function formatUsd(v: number | null | undefined): string {
  if (v == null) return 'cost unknown'
  if (v > 0 && v < 0.01) return '<$0.01'
  return `$${v.toFixed(2)}`
}

/** A y-axis tick in dollars: enough decimals that small maxima do not repeat ("$0.005", not "<$0.01" twice). */
export function formatUsdTick(v: number, max: number): string {
  const decimals = max >= 0.1 ? 2 : Math.ceil(-Math.log10(max)) + 1
  return `$${v.toFixed(decimals)}`
}

/** "1.2 MB"; null reads "unknown". */
export function formatBytes(n: number | null | undefined): string {
  if (n == null) return 'unknown'
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)} GB`
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)} MB`
  if (n >= 1e3) return `${Math.round(n / 1e3)} kB`
  return `${Math.round(n)} B`
}

/** "2026-12-18" and "2026-12-18 10:00 UTC" for an ISO instant; '' when unreadable. */
export const utcDate = (iso: string | null | undefined) => {
  const t = iso ? Date.parse(iso) : NaN
  return Number.isNaN(t) ? '' : new Date(t).toISOString().slice(0, 10)
}
export const utcDateTime = (iso: string | null | undefined) => {
  const t = iso ? Date.parse(iso) : NaN
  return Number.isNaN(t) ? '' : `${new Date(t).toISOString().slice(0, 16).replace('T', ' ')} UTC`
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

/** "42 s ago", "5 min ago", "3 h ago", "2 d ago"; '' for an unreadable date. */
export function ago(iso: string | null | undefined, now: number | Date = Date.now()): string {
  if (!iso) return ''
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return ''
  const s = Math.max(0, Math.round(((now instanceof Date ? now.getTime() : now) - t) / 1000))
  if (s < 60) return `${s} s ago`
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return `${Math.floor(s / 86400)} d ago`
}

/** "5 min ago", "3 h ago", "2 d ago" for an age in seconds. */
export function agoSecs(s: number): string {
  if (s < 60) return `${Math.round(s)} s ago`
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return `${Math.floor(s / 86400)} d ago`
}

// ---- levels --------------------------------------------------------------

export type Level = 'ok' | 'warn' | 'bad' | 'unknown' | 'off'

/** A source state as a level and its word. A missing state is "Unknown", never "Up". */
export function sourceLevel(state: string | null | undefined): { level: Level; word: string } {
  if (state === 'up') return { level: 'ok', word: 'Up' }
  if (state === 'degraded') return { level: 'warn', word: 'Slow' }
  if (state === 'down') return { level: 'bad', word: 'Down' }
  if (state === 'disabled') return { level: 'off', word: 'Disabled' }
  return { level: 'unknown', word: 'Unknown' }
}

/** Success under 90% warns, under 75% is bad. */
export const successLevel = (rate: number): Level => (rate < 0.75 ? 'bad' : rate < 0.9 ? 'warn' : 'ok')

/** Each level also has a shape and a word beside it. */
export const LEVEL_COLOUR: Record<Level, string> = {
  ok: '#2e7d32', warn: '#b26a00', bad: '#c62828', unknown: '#6b7178', off: '#6b7178',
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

export type DayCol = DailyRow | { day: string; empty: true }

/** Consecutive days from the first to the last; a day with no row is a gap, not a zero. Spans over 120 days are left as they are. */
export function fillDays(rows: DailyRow[]): DayCol[] {
  if (rows.length === 0) return []
  const byDay = new Map(rows.map((r) => [r.day, r]))
  const days = [...byDay.keys()].sort()
  const start = Date.parse(`${days[0]}T00:00:00Z`)
  const end = Date.parse(`${days[days.length - 1]}T00:00:00Z`)
  const span = Math.round((end - start) / 86400000) + 1
  if (!(span > 0) || span > 120) return days.map((d) => byDay.get(d) as DailyRow)
  const out: DayCol[] = []
  for (let i = 0; i < span; i++) {
    const d = new Date(start + i * 86400000).toISOString().slice(0, 10)
    out.push(byDay.get(d) ?? { day: d, empty: true })
  }
  return out
}
