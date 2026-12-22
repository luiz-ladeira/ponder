/**
 * Platform health, the administrator's console page: an inner tablist over five
 * sections, each loading its own part of GET /api/admin/performance only while it
 * is the open one.
 *
 *   Status       is the platform working now: `part=status`, polled every 15 s while visible.
 *   Indicators   what is stored: `part=indicators`, on open and on Refresh.
 *   Usage        who uses it: `part=usage`, on open and on Refresh.
 *   Maintenance  backups, database size, reference data: `part=maintenance`.
 *   Performance  period aggregates: `part=period&range=`, on open, range change and Refresh.
 *
 * The section is `#/console/performance/<id>`. A figure that is missing reads "unknown"
 * or "too few", never 0. Dollars are estimates from a price table; billing is not available.
 */
import axios from 'axios'
import { useCallback, useEffect, useRef, useState } from 'react'
import { apiError } from '../session'
import { hashFor, useHashRoute } from '../useHashRoute'
import { useNarrow } from './DatabasePanel'
import DataTable from './dash/DataTable'
import { DailyBars, LatencyLines } from './dash/charts'
import IndicatorsPanel from './dash/IndicatorsPanel'
import MaintenancePanel from './dash/MaintenancePanel'
import {
  ago, clock, dateTime, deltaText, fmtSecs, formatInt, formatPct, formatTokens, formatUsd,
  LEVEL_COLOUR, sampleKind, showP90, sourceLevel, successLevel, type Level,
} from './dash/perfHelpers'
import {
  normalisePeriod, normaliseStatus, type Attention, type PerfRange, type PeriodPayload, type SourcesStatus,
  type StatusPayload,
} from './dash/perfTypes'
import TabList, { PANEL_ID, tabId } from './dash/TabList'
import { FS } from './dash/typeScale'
import UsagePanel from './dash/UsagePanel'
import { usePolling } from './dash/usePolling'
import { Alert, BANNER, column, grid, INK, Loading, Marked, note, Section, Tile, Toolbar } from './dash/ui'
import PageHeading from './PageHeading'

const POLL_MS = 15000
const STALE_SOURCES_S = 300
const RANGES: { value: PerfRange; label: string }[] = [
  { value: '24h', label: 'Last 24 hours' }, { value: '7d', label: 'Last 7 days' },
  { value: '30d', label: 'Last 30 days' }, { value: 'all', label: 'All time' },
]
const rangeLabel = (r: PerfRange | null) => RANGES.find((x) => x.value === r)?.label ?? 'this period'
const usd = (v: number | null) => (v == null ? 'cost unknown' : `${formatUsd(v)} est.`)
const mins = (s: number | null) => (s == null ? '-' : fmtSecs(s))

// ---- status banner -------------------------------------------------------

function StatusBanner({ status, failed }: { status: StatusPayload | null; failed: boolean }) {
  let level: Level
  let word: string
  if (!status) {
    level = 'unknown'
    word = failed ? 'Unknown: status not loaded' : 'Loading the status.'
  } else {
    const crit = status.attention.filter((a) => a.severity === 'critical').length
    const warn = status.attention.length - crit
    const plural = (n: number, w: string) => `${n} ${w}${n === 1 ? '' : 's'}`
    level = crit ? 'bad' : warn ? 'warn' : 'ok'
    word = crit ? `${plural(crit, 'problem')}${warn ? `, ${plural(warn, 'warning')}` : ''}`
      : warn ? plural(warn, 'warning') : 'All clear'
  }
  const t = BANNER[level]
  return (
    <div aria-live="polite" style={{ background: t.bg, border: `1px solid ${t.border}`, borderRadius: 8, padding: '8px 12px' }}>
      <div style={{ fontSize: FS.heading, fontWeight: 600, color: INK }}><Marked level={level} word={word} /></div>
      {status && status.attention.length > 0 && (
        <ul style={{ listStyle: 'none', padding: 0, margin: '6px 0 0', display: 'grid', gap: 4 }}>
          {status.attention.map((a: Attention) => (
            <li key={a.code} style={{ fontSize: FS.body, color: INK }}>
              <Marked level={a.severity === 'critical' ? 'bad' : 'warn'} word={a.severity === 'critical' ? 'Critical' : 'Warning'} />
              {': '}{a.label}
              {a.link && <> <a href={a.link} style={{ color: 'inherit' }}>Open</a></>}
            </li>
          ))}
        </ul>
      )}
      {status && status.not_evaluated.length > 0 && (
        <p style={{ ...note, marginTop: 6 }}>Not judged: {status.not_evaluated.join('; ')}.</p>
      )}
    </div>
  )
}

// ---- can work start ------------------------------------------------------

function SourceTile({ name, state, detail, seconds, sources, nowMs }: {
  name: string; state: string | null; detail: string; seconds: number | null
  sources: SourcesStatus | null; nowMs: number
}) {
  if (!sources) {
    return <Tile label={name} mark={sourceLevel(null)} value="Not checked yet" />
  }
  const checked = sources.checked_at ? Date.parse(sources.checked_at) : NaN
  const age = Number.isNaN(checked) ? null : Math.max(0, (nowMs - checked) / 1000)
  const old = state !== 'disabled' && (age == null || age > STALE_SOURCES_S)
  const mark = old ? sourceLevel(null) : sourceLevel(state)
  return (
    <Tile label={name} mark={mark}
          value={old ? (age == null ? 'Not checked yet' : `Last checked ${Math.floor(age / 60)} min ago`) : detail}
          lines={[!old && seconds != null ? `probe took ${seconds} s` : null,
                  !old && sources.checked_at ? `checked ${ago(sources.checked_at, nowMs)}` : null]} />
  )
}

function CapacityTile({ limiter }: { limiter: StatusPayload['limiter'] }) {
  if (!limiter) return <Tile label="Model capacity" mark={sourceLevel(null)} value="Capacity not reported" />
  const use = limiter.budget_use
  const throttled = limiter.blocked > 0 || (use != null && use >= 0.8)
  const pct = use == null ? null : Math.round(use * 100)
  return (
    <Tile label="Model capacity" mark={throttled ? { level: 'warn', word: 'Throttled' } : { level: 'ok', word: 'Free' }}
          value={`${limiter.inflight} / ${limiter.max_concurrent} in flight`}
          lines={[`${limiter.blocked} waiting for rate budget`,
                  pct == null ? 'rate budget unused' : `budget ${pct}%`]}>
      {pct != null && (
        <div aria-hidden style={{ height: 5, background: '#eceee9', borderRadius: 3, marginTop: 4 }}>
          <div style={{ height: 5, width: `${Math.min(100, pct)}%`, background: throttled ? LEVEL_COLOUR.warn : LEVEL_COLOUR.ok, borderRadius: 3 }} />
        </div>
      )}
    </Tile>
  )
}

// ---- is work getting done ------------------------------------------------

function WorkTiles({ s }: { s: StatusPayload }) {
  const f = s.last_24h
  const judged = f.done + f.failed + f.interrupted
  const lat = s.latency
  return (
    <ul aria-label="Is work getting done" style={grid()}>
      <Tile label="Assessments" value={`${s.running.running} running, ${s.running.queued} queued`}
            lines={[s.running.oldest_queued_s != null ? `oldest wait ${fmtSecs(s.running.oldest_queued_s)}` : null,
                    s.running.since ? `counted since restart ${clock(s.running.since)}` : null]} />
      <Tile label="Failure rate, last 24 h"
            value={f.failure_rate == null ? `Too few runs to judge (${judged})` : formatPct(f.failure_rate)}
            lines={[f.failure_rate == null ? null : `${f.failed + f.interrupted} failed of ${judged}, last 24 h`,
                    `done ${f.done} · failed ${f.failed} · interrupted ${f.interrupted} · cancelled ${f.cancelled}`]} />
      <Tile label="KER assessment time"
            value={lat.p50_s == null || lat.n < 5 ? `Too few runs (n = ${lat.n})`
              : `p50 ${fmtSecs(lat.p50_s)} · p90 ${fmtSecs(lat.p90_s)}`}
            lines={[lat.ratio == null || lat.n < 5 ? null : `${Math.round(lat.ratio * 10) / 10}x usual (30-day)`,
                    lat.n >= 5 ? `n = ${lat.n}, last 7 days` : null]} />
      <Tile label="Last successful run"
            value={s.last_success ? ago(s.last_success.ended_at, Date.parse(s.generated_at ?? '') || Date.now()) : 'No completed run on record'}
            lines={[s.last_success?.label ?? null]} />
    </ul>
  )
}

function RunningTable({ rows }: { rows: StatusPayload['running']['rows'] }) {
  if (rows.length === 0) return <p style={{ ...note, fontSize: FS.body }}>No assessments are running.</p>
  return (
    <DataTable caption="Running and queued assessments"
               head={['Project', 'Run by', 'Kind', 'Status', 'Stage', 'Running for', 'Queue wait', 'Tokens', 'Est. USD']}
               right={[5, 6, 7, 8]}
               rows={rows.map((r) => [
                 r.project_name ?? '-', r.run_by ?? '-', r.label || r.kind,
                 r.status === 'running' ? 'Running' : 'Queued', r.stage ?? '-',
                 fmtSecs(r.running_for_s), fmtSecs(r.queue_wait_s), formatTokens(r.tokens_total), usd(r.est_usd),
               ])} />
  )
}

// ---- what is it costing --------------------------------------------------

function SpendBlock({ s }: { s: StatusPayload }) {
  const sp = s.spend
  const m = s.metering
  const lost = [
    m.runs_not_recorded > 0 && `${m.runs_not_recorded} runs not recorded`,
    m.calls_not_counted > 0 && `${m.calls_not_counted} calls not counted`,
    m.calls_unattributed > 0 && `${m.calls_unattributed} calls unattributed`,
    m.lost_runs > 0 && `${m.lost_runs} lost runs`,
  ].filter(Boolean)
  const value = sp.today_usd != null
    ? `${sp.today_unpriced_tokens > 0 ? 'at least ' : ''}${formatUsd(sp.today_usd)} est.`
    : sp.today_unpriced_tokens > 0 ? 'cost unknown' : 'Nothing metered today'
  return (
    <>
      <ul aria-label="Spend" style={grid()}>
        <Tile label="Spend today (UTC)" value={value}
              lines={[sp.today_usd != null ? 'including running assessments' : null,
                      sp.today_unpriced_tokens > 0 ? `${formatInt(sp.today_unpriced_tokens)} tokens on unpriced models` : null,
                      sp.usual_day_usd != null ? `usual day ${formatUsd(sp.usual_day_usd)}` : null]} />
      </ul>
      {lost.length > 0 && (
        <p style={{ ...note, fontSize: FS.body, color: INK }}>
          <Marked level="warn" word={`Metering lost data since restart ${clock(m.since)}: ${lost.join(', ')}.`} />
        </p>
      )}
      <p style={note}>
        Dollar figures are estimates from the price table{s.price_table.as_of ? ` of ${s.price_table.as_of}` : ''}. Billing not available.
        {s.price_table.stale && <> <Marked level="warn" word="The price table is old; estimates may be off." /></>}
      </p>
    </>
  )
}

// ---- this period ---------------------------------------------------------

function PeriodBody({ p }: { p: PeriodPayload }) {
  const label = rangeLabel(p.range)
  const ft = p.fulltext
  const ftTotal = ft.europepmc + ft.pmc + ft.other + ft.failed
  const cost = p.costliest
  const shown = cost.rows.reduce((t, r) => t + (r.est_usd ?? 0), 0)
  const delta = deltaText(p.spend.est_usd, p.spend.previous_est_usd)
  return (
    <>
      <DataTable caption="Outcomes per kind"
                 head={['Kind', 'Done', 'Failed', 'Interrupted', 'Cancelled', 'Success', 'Median time']} right={[1, 2, 3, 4, 5, 6]}
                 empty="No runs in this period."
                 rows={p.outcomes.map((o) => [
                   o.label || o.kind, formatInt(o.done), formatInt(o.failed), formatInt(o.interrupted), formatInt(o.cancelled),
                   o.success_rate == null ? 'n < 5'
                     : <Marked level={successLevel(o.success_rate)} word={formatPct(o.success_rate)} />,
                   mins(o.p50_s),
                 ])} />
      <DailyBars days={p.daily} mode="outcomes" />
      <LatencyLines days={p.daily} />
      <p style={{ ...note, fontSize: FS.body, color: '#3f464c' }}>
        {p.spend.est_usd == null
          ? `${label}: nothing priced.`
          : `${label}: ${p.spend.unpriced_tokens > 0 ? 'at least ' : ''}${formatUsd(p.spend.est_usd)} est.`}
        {delta ? ` ${delta}.` : ''}
        {p.spend.unpriced_tokens > 0 ? ` ${formatInt(p.spend.unpriced_tokens)} tokens on unpriced models.` : ''}
      </p>
      <DailyBars days={p.daily} mode="usd" />
      <p style={{ ...note, fontSize: FS.body, color: '#3f464c' }}>
        {ftTotal === 0 ? 'No full texts were requested by KER assessments in this period.'
          : `Europe PMC ${ft.europepmc}, NCBI PMC ${ft.pmc}, other ${ft.other}, failed ${ft.failed} `
            + (ft.success_rate == null ? '(too few to judge, under 10 papers)'
              : `(${formatPct(ft.success_rate)} retrieved, KER assessments in this period)`)}
      </p>

      <DataTable caption="Time by stage" head={['Stage', 'Runs', 'p50', 'p90', 'Max']} right={[1, 2, 3, 4]}
                 empty="No finished runs in this period."
                 rows={p.by_stage.map((r) => [
                   r.stage,
                   sampleKind(r.runs) === 'indicative' ? `${r.runs}, indicative` : r.runs,
                   r.runs >= 5 ? mins(r.p50_s) : '-', showP90(r.runs) ? mins(r.p90_s) : '-', r.runs >= 5 ? mins(r.max_s) : '-',
                 ])} />
      <p style={note}>
        Done runs only. Stages run in parallel, so they can add up to more than the run time.
        {p.stage_rows_skipped > 0 && ` ${p.stage_rows_skipped} runs had no stage timing.`}
      </p>
      <DataTable caption="Calls, tokens and cost by model"
                 head={['Model', 'Calls', 'Retried %', 'Errors', 'Input', 'Output', 'Total tokens', 'Est. USD']} right={[1, 2, 3, 4, 5, 6, 7]}
                 empty="No model calls in this period."
                 rows={p.by_model.map((r) => [
                   r.model, formatInt(r.calls), r.calls > 0 ? formatPct(r.retries / r.calls) : '-', formatInt(r.errors),
                   formatInt(r.input_tokens), formatInt(r.output_tokens), formatInt(r.total_tokens), usd(r.est_usd),
                 ])} />
      <p style={note}>{p.price_table.note || 'Dollar figures are estimates from the price table.'}</p>
      <DataTable caption="Costliest runs"
                 head={['Run', 'Kind', 'Status', 'Model', 'Started', 'Tokens', 'Est. USD']} right={[5, 6]}
                 empty="No finished runs in this period."
                 rows={cost.rows.map((r) => [
                   r.label || r.run_id, r.kind, r.status, r.model ? r.model.replace(/^claude-/, '') : '-',
                   dateTime(r.started_at), formatTokens(r.total_tokens), usd(r.est_usd),
                 ])} />
      {cost.rows.length > 0 && (
        <p style={note}>
          Top {cost.rows.length} of {cost.total_runs} runs{cost.total_usd != null ? `: ${formatUsd(shown)} of ${formatUsd(cost.total_usd)}` : ''}.
        </p>
      )}
    </>
  )
}

// ---- the page ------------------------------------------------------------

const httpStatus = (e: unknown) => (e as { response?: { status?: number } })?.response?.status

/** Status: live, polled every 15 s while this panel is mounted and the page is visible. */
function StatusPanel() {
  const narrow = useNarrow()
  const [status, setStatus] = useState<StatusPayload | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const ctl = useRef<AbortController | null>(null)
  const forbidden = useRef(false)

  /** A tick skips while a request is in flight. A manual load aborts the one in flight and starts over. */
  const load = useCallback(async (manual: boolean) => {
    if (!manual && (ctl.current || forbidden.current)) return
    ctl.current?.abort()
    const mine = new AbortController()
    ctl.current = mine
    if (manual) setBusy(true)
    try {
      const r = await axios.get('/api/admin/performance', { params: { part: 'status' }, timeout: 10000, signal: mine.signal })
      if (mine.signal.aborted) return
      const next = normaliseStatus(r.data)
      if (!next) throw new Error('The answer could not be read.')
      forbidden.current = false
      setStatus(next)
      setError('')
    } catch (e) {
      if (mine.signal.aborted) return
      const code = httpStatus(e)
      if (code === 403) forbidden.current = true
      const retrying = !forbidden.current && (code == null || code >= 500)
      setError(`${apiError(e, 'Could not load the status.')}${retrying ? ' Retrying.' : ''}`)
    } finally {
      if (ctl.current === mine) { ctl.current = null; setBusy(false) }
    }
  }, [])

  useEffect(() => {
    void load(true)
    return () => { ctl.current?.abort(); ctl.current = null }
  }, [load])
  usePolling(() => void load(false), POLL_MS)

  const nowMs = Date.parse(status?.generated_at ?? '') || Date.now()

  return (
    <>
      <Toolbar busy={busy} asOf={status?.generated_at} onRefresh={() => void load(true)} />
      <div style={{ display: 'grid', gap: 8, marginTop: 8 }}>
        {error && <Alert>{error}</Alert>}
        <StatusBanner status={status} failed={!!error} />
      </div>

      {status && (
        <>
          <Section title="Can work start?">
            <ul aria-label="Paper sources" style={grid(narrow ? 150 : 170)}>
              <SourceTile name="Europe PMC search" state={status.sources?.europe_pmc.search ?? null}
                          detail={status.sources?.europe_pmc.search_detail ?? ''}
                          seconds={status.sources?.probe_seconds.search ?? null} sources={status.sources} nowMs={nowMs} />
              <SourceTile name="Europe PMC full text" state={status.sources?.europe_pmc.fulltext ?? null}
                          detail={status.sources?.europe_pmc.fulltext_detail ?? ''}
                          seconds={status.sources?.probe_seconds.fulltext ?? null} sources={status.sources} nowMs={nowMs} />
              <SourceTile name="NCBI PMC fallback" state={status.sources?.ncbi_pmc.fulltext ?? null}
                          detail={status.sources?.ncbi_pmc.detail ?? ''}
                          seconds={status.sources?.probe_seconds.ncbi ?? null} sources={status.sources} nowMs={nowMs} />
              <CapacityTile limiter={status.limiter} />
            </ul>
            {status.sources?.message && <p style={{ ...note, color: '#4b5157' }}>{status.sources.message}</p>}
            <p style={note}>Throttling explains slow runs; it is not a fault.</p>
          </Section>

          <Section title="Is work getting done?">
            <WorkTiles s={status} />
            <RunningTable rows={status.running.rows} />
          </Section>

          <Section title="What is it costing?">
            <SpendBlock s={status} />
          </Section>
        </>
      )}
    </>
  )
}

/** Performance: the period aggregates. Loads on open, on a Period change and on Refresh. */
function PerformancePanel() {
  const [range, setRange] = useState<PerfRange>('7d')
  const [period, setPeriod] = useState<PeriodPayload | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const ctl = useRef<AbortController | null>(null)

  const load = useCallback(async () => {
    ctl.current?.abort()
    const mine = new AbortController()
    ctl.current = mine
    setBusy(true)
    try {
      const r = await axios.get('/api/admin/performance', { params: { part: 'period', range }, timeout: 20000, signal: mine.signal })
      if (mine.signal.aborted) return
      const next = normalisePeriod(r.data)
      if (!next) throw new Error('The answer could not be read.')
      setPeriod(next)
      setError('')
    } catch (e) {
      if (mine.signal.aborted) return
      setError(apiError(e, 'Could not load this period.'))
    } finally {
      if (ctl.current === mine) { ctl.current = null; setBusy(false) }
    }
  }, [range])

  useEffect(() => {
    void load()
    return () => { ctl.current?.abort(); ctl.current = null }
  }, [load])

  const current = period && period.range === range

  return (
    <>
      <Toolbar busy={busy} asOf={period?.generated_at} onRefresh={() => void load()}>
        <label style={{ fontSize: FS.body, color: '#3f464c', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          Period
          <select value={range} onChange={(e) => setRange(e.target.value as PerfRange)}
                  style={{ fontSize: FS.body, padding: '4px 8px', borderRadius: 8, border: '1px solid #c9ccc6', background: 'white' }}>
            {RANGES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
          </select>
        </label>
      </Toolbar>
      <div style={{ ...column, marginTop: 8 }}>
        <p style={note}>Days are UTC.</p>
        {error && <Alert>{error}</Alert>}
        {!current && !error && <Loading what={rangeLabel(range)} />}
        {period && (
          <div aria-busy={!current} style={{ ...column, opacity: current ? 1 : 0.5 }}>
            <PeriodBody p={period} />
          </div>
        )}
      </div>
    </>
  )
}

const TABS = [
  { id: 'status', label: 'Status' }, { id: 'indicators', label: 'Indicators' }, { id: 'usage', label: 'Usage' },
  { id: 'maintenance', label: 'Maintenance' }, { id: 'performance', label: 'Performance' },
]

export default function PerformanceTab() {
  const [, , params] = useHashRoute()
  const wanted = params[0] === 'performance' ? params[1] : undefined
  const active = TABS.find((t) => t.id === wanted)?.id ?? 'status'
  // replace, not push: moving between sections never adds a history entry.
  const select = (id: string) => window.location.replace(hashFor('console', ['performance', id]))
  return (
    <div style={{ maxWidth: 1100, fontSize: FS.body }}>
      <PageHeading title="Platform health" />
      <TabList tabs={TABS} active={active} onSelect={select} />
      <div role="tabpanel" id={PANEL_ID} aria-labelledby={tabId(active)} tabIndex={0}>
        {active === 'status' && <StatusPanel />}
        {active === 'indicators' && <IndicatorsPanel />}
        {active === 'usage' && <UsagePanel />}
        {active === 'maintenance' && <MaintenancePanel />}
        {active === 'performance' && <PerformancePanel />}
      </div>
    </div>
  )
}
