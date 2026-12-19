/**
 * The Performance tab of the administrator's console: whether the paper
 * sources answer, who is signed in, what is running, and what the runs of a
 * period took in time and tokens. One request fills it (GET
 * /api/admin/performance) and it repeats every 15 s while the tab is in view.
 * Dollars are estimates from a price table; billing is not available to it.
 */
import axios from 'axios'
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { apiError } from '../session'
import { useNarrow } from './DatabasePanel'
import DataTable from './dash/DataTable'
import { CostChart, DurationStrip, SourceSplit, TokenChart } from './dash/charts'
import {
  clock, dateTime, deltaText, fmtSecs, formatInt, formatPct, formatTokens, formatUsd,
  percentile, sampleKind, sampleLabel, showP90, statusWord, STATUS_COLOUR, type StatusWord,
} from './dash/perfHelpers'
import { normalise, type PerfPayload, type PerfRange } from './dash/perfTypes'
import { usePolling } from './dash/usePolling'

const POLL_MS = 15000
const INK = '#1f2328'
const MUTED = '#6b7178'
const RANGES: { value: PerfRange; label: string }[] = [
  { value: '24h', label: 'Last 24 hours' }, { value: '7d', label: 'Last 7 days' },
  { value: '30d', label: 'Last 30 days' }, { value: 'all', label: 'All time' },
]
const ALERT = {
  critical: { bg: '#f3d0c3', fg: '#8d3621', border: '#e8b89a' },
  warning: { bg: '#f8eabe', fg: '#2b3136', border: '#e0b73f' },
}
const srOnly: React.CSSProperties = {
  position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap',
}
const btn: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
const SHOWN_ROWS = 100

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = useId()
  return (
    <section aria-labelledby={id} style={{ marginTop: 28 }}>
      <h2 id={id} style={{ fontSize: 16, margin: '0 0 10px', color: INK }}>{title}</h2>
      {children}
    </section>
  )
}

function Segmented<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: { value: T; label: string }[]; onChange: (v: T) => void
}) {
  return (
    <div role="group" aria-label={label} style={{ display: 'inline-flex', marginBottom: 10 }}>
      {options.map((o, i) => (
        <button key={o.value} type="button" aria-pressed={value === o.value} onClick={() => onChange(o.value)}
                style={{ ...btn, borderRadius: i === 0 ? '7px 0 0 7px' : i === options.length - 1 ? '0 7px 7px 0' : 0,
                         marginLeft: i ? -1 : 0, fontWeight: value === o.value ? 700 : 400,
                         background: value === o.value ? '#3f464c' : 'white',
                         color: value === o.value ? 'white' : '#3f464c' }}>{o.label}</button>
      ))}
    </div>
  )
}

/** A status dot: a distinct shape per state, and always its word beside it. */
function StatusMark({ word }: { word: StatusWord }) {
  const c = STATUS_COLOUR[word]
  return (
    <svg width={14} height={14} viewBox="0 0 14 14" aria-hidden style={{ flexShrink: 0 }}>
      {word === 'Up' && <circle cx={7} cy={7} r={5.5} fill={c} />}
      {word === 'Slow' && <polygon points="7,1.5 13,12 1,12" fill={c} />}
      {word === 'Down' && <rect x={1.5} y={1.5} width={11} height={11} fill={c} />}
      {word === 'Disabled' && <circle cx={7} cy={7} r={4.5} fill="none" stroke={c} strokeWidth={2} />}
      {word === 'Unknown' && <path d="M2 7h10" stroke={c} strokeWidth={2.5} />}
    </svg>
  )
}

function SourceTile({ name, word, detail }: { name: string; word: StatusWord; detail: string }) {
  return (
    <li style={{ border: '1px solid #eceee9', borderRadius: 10, padding: '10px 14px', background: 'white', listStyle: 'none' }}>
      <div style={{ fontSize: 12.5, color: MUTED }}>{name}</div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontWeight: 700, fontSize: 16, color: INK }}>
        <StatusMark word={word} />{word}
      </div>
      <div style={{ fontSize: 12.5, color: '#4b5157', minHeight: 18 }}>{detail}</div>
    </li>
  )
}

function Tile({ label, value, lines = [] }: { label: string; value: string; lines?: (string | null)[] }) {
  return (
    <li style={{ border: '1px solid #eceee9', borderRadius: 10, padding: '10px 14px', background: 'white', listStyle: 'none' }}>
      <div style={{ fontSize: 12.5, color: MUTED }}>{label}</div>
      <div style={{ fontSize: 22, fontWeight: 700, color: INK, fontVariantNumeric: 'tabular-nums' }}>{value}</div>
      {lines.filter(Boolean).map((l) => <div key={l} style={{ fontSize: 12, color: MUTED }}>{l}</div>)}
    </li>
  )
}

const grid = (min: number): React.CSSProperties => ({
  display: 'grid', gridTemplateColumns: `repeat(auto-fit, minmax(${min}px, 1fr))`, gap: 12, padding: 0, margin: 0,
})

type CostView = 'model' | 'day' | 'run'
type TimeView = 'stage' | 'ker'

export default function PerformanceTab() {
  const narrow = useNarrow()
  const [range, setRange] = useState<PerfRange>('7d')
  const [data, setData] = useState<PerfPayload | null>(null)
  const [error, setError] = useState('')
  const [lastOk, setLastOk] = useState<Date | null>(null)
  const [busy, setBusy] = useState(false)
  const [costView, setCostView] = useState<CostView>('model')
  const [timeView, setTimeView] = useState<TimeView>('stage')
  const latest = useRef(0)

  const load = useCallback(async () => {
    const mine = ++latest.current
    setBusy(true)
    try {
      const r = await axios.get('/api/admin/performance', { params: { range }, timeout: 10000 })
      if (mine !== latest.current) return
      setData(normalise(r.data, range))
      setLastOk(new Date())
      setError('')
    } catch (e) {
      if (mine !== latest.current) return
      setError(apiError(e, 'Could not load. Retrying.'))
    } finally {
      if (mine === latest.current) setBusy(false)
    }
  }, [range])

  useEffect(() => { void load(); return () => { latest.current += 1 } }, [load])
  usePolling(() => void load(), POLL_MS)

  const k = data?.kpis
  const prev = k?.previous
  const unit = (data?.price_table.as_of ?? '')
  const stale = !!error && !!data

  return (
    <div style={{ maxWidth: 1100 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10, marginBottom: 12 }}>
        <h1 style={{ fontSize: 20, margin: 0, marginRight: 'auto', color: INK }}>Platform health</h1>
        <label style={{ fontSize: 13, color: '#3f464c', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          Period
          <select value={range} onChange={(e) => setRange(e.target.value as PerfRange)}
                  style={{ fontSize: 13, padding: '6px 8px', borderRadius: 8, border: '1px solid #c9ccc6', background: 'white' }}>
            {RANGES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
          </select>
        </label>
        <button type="button" style={btn} onClick={() => void load()} aria-busy={busy}>Refresh now</button>
        <span style={{ fontSize: 12.5, color: MUTED }}>
          {lastOk ? `Updated ${clock(lastOk, true)}` : busy ? 'Loading.' : ''}
          {stale && lastOk ? `, stale since ${clock(lastOk)}` : ''}
        </span>
      </div>

      {error && (
        <div role="alert" style={{ marginBottom: 12, padding: '8px 12px', background: ALERT.critical.bg,
                                   border: `1px solid ${ALERT.critical.border}`, borderRadius: 8,
                                   color: ALERT.critical.fg, fontSize: 12.5 }}>
          {stale ? 'Could not load. Retrying.' : error}
        </div>
      )}

      {!data && !error && <p role="status" style={{ color: MUTED }}>Loading the performance figures.</p>}

      {data && k && prev && (
        <>
          <div aria-live="polite" style={srOnly}>
            {data.attention.length ? `${data.attention.length} item${data.attention.length === 1 ? '' : 's'} need attention` : ''}
          </div>

          <Section title="Paper sources">
            <ul aria-label="Paper sources" style={grid(narrow ? 200 : 240)}>
              <SourceTile name="Europe PMC search" word={statusWord(data.sources?.europe_pmc.search)}
                          detail={data.sources ? data.sources.europe_pmc.detail : 'Status unavailable.'} />
              <SourceTile name="Europe PMC full text" word={statusWord(data.sources?.europe_pmc.fulltext)}
                          detail={data.sources ? data.sources.europe_pmc.detail : 'Status unavailable.'} />
              <SourceTile name="NCBI PMC fallback" word={statusWord(data.sources?.ncbi_pmc.fulltext)}
                          detail={data.sources ? data.sources.ncbi_pmc.detail : 'Status unavailable.'} />
            </ul>
            {data.sources?.message && (
              <p style={{ margin: '8px 0 0', fontSize: 12.5, color: '#4b5157' }}>{data.sources.message}</p>
            )}
          </Section>

          <Section title="At a glance">
            <ul aria-label="Key figures" style={grid(180)}>
              <Tile label="Users signed in now" value={formatInt(data.users.signed_in_now)} />
              <Tile label="Assessments running" value={formatInt(data.running.running)}
                    lines={[`${formatInt(data.running.queued)} queued`]} />
              <Tile label="Runs in range" value={formatInt(k.runs)} lines={[deltaText(k.runs, prev.runs)]} />
              <Tile label="Failed" value={formatInt(k.failed)}
                    lines={[k.error_rate == null ? null : `${formatPct(k.error_rate)} error rate`,
                            deltaText(k.error_rate, prev.error_rate)]} />
              <Tile label="Tokens" value={formatTokens(k.tokens_total)}
                    lines={[deltaText(k.tokens_total, prev.tokens_total)]} />
              <Tile label="Estimated cost" value={k.est_usd == null ? 'cost unknown' : `${formatUsd(k.est_usd)} est.`}
                    lines={[deltaText(k.est_usd, prev.est_usd)]} />
              <Tile label="Median time per run" value={k.runs === 0 ? '-' : fmtSecs(k.median_duration_s)}
                    lines={[k.runs === 0 ? 'No runs in this period' : sampleLabel(k.runs),
                            deltaText(k.median_duration_s, prev.median_duration_s)]} />
            </ul>
            <p style={{ margin: '8px 0 0', fontSize: 12, color: MUTED }}>
              Dollar figures are estimates from the price table{unit ? ` of ${unit}` : ''}. Billing not available.
            </p>
          </Section>

          {data.attention.length > 0 && (
            <Section title="Needs attention">
              <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'grid', gap: 6 }}>
                {data.attention.map((a) => {
                  const t = ALERT[a.severity] ?? ALERT.warning
                  return (
                    <li key={a.code} style={{ background: t.bg, border: `1px solid ${t.border}`, color: t.fg,
                                              borderRadius: 8, padding: '7px 12px', fontSize: 13 }}>
                      <strong>{a.severity === 'critical' ? 'Critical' : 'Warning'}</strong>
                      {': '}{a.label}
                      {a.link && <> <a href={a.link} style={{ color: 'inherit' }}>Open</a></>}
                    </li>
                  )
                })}
              </ul>
            </Section>
          )}

          <Section title="Running assessments">
            <DataTable caption="Running and queued assessments"
                       head={['Project', 'Run by', 'Kind', 'Status', 'Stage', 'Progress', 'Running for', 'Queue wait', 'Tokens', 'Est. USD']}
                       right={[5, 6, 7, 8, 9]} empty="No assessments are running."
                       rows={data.running.rows.map((r) => [
                         r.project_name ?? '-', r.run_by ?? '-', r.label || r.kind,
                         r.status === 'running' ? 'Running' : 'Queued', r.stage ?? '-',
                         r.progress_total ? `${r.progress_done ?? 0} of ${r.progress_total}` : '-',
                         fmtSecs(r.running_for_s), fmtSecs(r.queue_wait_s),
                         formatTokens(r.tokens_input + r.tokens_output),
                         r.est_usd == null ? 'cost unknown' : `${formatUsd(r.est_usd)} est.`,
                       ])} />
          </Section>

          <Section title="Charts">
            <div style={{ display: 'grid', gap: 14 }}>
              <TokenChart days={data.cost.by_day} runs={k.runs} />
              <CostChart runs={data.cost.by_run} />
              <SourceSplit rows={data.sources_usage.rows} />
            </div>
          </Section>

          <Section title="Time">
            <Segmented label="Time grouped by" value={timeView} onChange={setTimeView}
                       options={[{ value: 'stage', label: 'By stage' }, { value: 'ker', label: 'By KER' }]} />
            <DataTable caption={timeView === 'stage' ? 'Time by stage' : 'Time by KER'}
                       head={[timeView === 'stage' ? 'Stage' : 'KER', 'Runs', 'Mean', 'p50', 'p90', 'Max']}
                       right={[1, 2, 3, 4, 5]} empty="No runs in this period."
                       rows={(timeView === 'stage'
                         ? data.time.by_stage.map((r) => ({ key: r.stage, r }))
                         : data.time.by_ker.map((r) => ({ key: r.ker_id, r }))
                       ).map(({ key, r }) => [
                         key,
                         sampleKind(r.runs) === 'indicative' ? `${r.runs}, indicative` : r.runs,
                         fmtSecs(r.mean_s), fmtSecs(r.p50_s),
                         showP90(r.runs) ? fmtSecs(r.p90_s) : '-', fmtSecs(r.max_s),
                       ])} />
            <p style={{ margin: '6px 0 14px', fontSize: 12, color: MUTED }}>
              p90 needs at least 5 runs, and under 20 runs a figure is indicative.
            </p>
            <DurationStrip durations={data.time.run_durations_s}
                           p50={percentile(data.time.run_durations_s, 0.5)} />
          </Section>

          <Section title="Cost and tokens">
            <Segmented label="Cost grouped by" value={costView} onChange={setCostView}
                       options={[{ value: 'model', label: 'Model' }, { value: 'day', label: 'Day' }, { value: 'run', label: 'Run' }]} />
            <CostTable data={data} view={costView} />
            {data.unattributed.calls > 0 && (
              <p style={{ margin: '8px 0 0', fontSize: 12.5, color: MUTED }}>
                {formatInt(data.unattributed.calls)} model calls could not be attributed to a run.
              </p>
            )}
            <p style={{ margin: '8px 0 0', fontSize: 12, color: MUTED }}>
              {data.price_table.note || 'Dollar figures are estimates from the price table.'}
              {data.price_table.as_of ? ` Price table of ${data.price_table.as_of}.` : ''}
            </p>
          </Section>

          <Section title="Sources and papers">
            <DataTable caption="Full texts by source" head={['Source', 'Full texts', 'Share', 'Failures']} right={[1, 2, 3]}
                       empty="No full texts were downloaded in this period."
                       rows={data.sources_usage.rows.map((r) => [
                         r.source === 'europepmc' ? 'Europe PMC' : 'PMC', formatInt(r.fulltexts),
                         formatPct(r.share), formatInt(r.failures),
                       ])} />
            <p style={{ margin: '8px 0 0', fontSize: 13, color: '#3f464c' }}>
              Median papers read per KER: {k.median_papers_per_ker == null ? '-' : k.median_papers_per_ker}
            </p>
          </Section>

          <Section title="Signed-in users">
            <DataTable caption="Signed-in users" head={['Display name', 'Role', 'Signed in since', 'Last active']}
                       empty="Nobody is signed in."
                       rows={data.users.rows.map((u) => [
                         u.display_name, u.role, dateTime(u.signed_in_since), dateTime(u.last_active),
                       ])} />
          </Section>
        </>
      )}
    </div>
  )
}

function CostTable({ data, view }: { data: PerfPayload; view: CostView }) {
  const usd = (v: number | null) => (v == null ? 'cost unknown' : `${formatUsd(v)} est.`)
  const tail = (r: { input_tokens: number; output_tokens: number; cache_read_tokens: number; cache_write_tokens: number; total_tokens: number; est_usd: number | null }) => [
    formatInt(r.input_tokens), formatInt(r.output_tokens), formatInt(r.cache_read_tokens),
    formatInt(r.cache_write_tokens), formatInt(r.total_tokens), usd(r.est_usd),
  ]
  const common = ['Input', 'Output', 'Cache read', 'Cache write', 'Total tokens', 'Est. USD']
  const right = [1, 2, 3, 4, 5, 6]
  if (view === 'day') {
    return <DataTable caption="Tokens and estimated cost by day" head={['Day', ...common]} right={right}
                      empty="No runs in this period." rows={data.cost.by_day.map((r) => [r.day, ...tail(r)])} />
  }
  if (view === 'run') {
    const rows = data.cost.by_run.slice(0, SHOWN_ROWS)
    return (
      <>
        <DataTable caption="Tokens and estimated cost by run" head={['Run', ...common]} right={right}
                   empty="No runs in this period."
                   rows={rows.map((r) => [`${r.label || r.kind}${r.model ? ` (${r.model.replace(/^claude-/, '')})` : ''}`, ...tail(r)])} />
        {data.cost.by_run.length > SHOWN_ROWS && (
          <p style={{ margin: '6px 0 0', fontSize: 12, color: MUTED }}>
            Showing the first {SHOWN_ROWS} of {data.cost.by_run.length} runs.
          </p>
        )}
      </>
    )
  }
  return <DataTable caption="Tokens and estimated cost by model" head={['Model', ...common]} right={right}
                    empty="No runs in this period." rows={data.cost.by_model.map((r) => [r.model, ...tail(r)])} />
}
