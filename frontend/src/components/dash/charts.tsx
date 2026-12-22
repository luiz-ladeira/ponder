/**
 * The page's charts, drawn as plain inline SVG: no chart library.
 * Each sits in a ChartFrame, so every chart has its table, its one-line summary
 * and its empty sentence, and each mark is focusable and carries its own words.
 * Days are UTC, by run start. A day with no data is a gap, never a zero.
 */
import { useId } from 'react'
import ChartFrame, { useTip } from './ChartFrame'
import { fillDays, fmtSecs, formatInt, formatUsd, formatUsdTick, niceMax, stackGeometry } from './perfHelpers'
import type { DailyRow } from './perfTypes'
import { FS } from './typeScale'

const INK = '#1f2328'
const MUTED = '#6b7178'
const DONE_FILL = '#6b7885' // 4.5:1 on white
const USD_FILL = '#0072B2'
const NOTE = 'Days are UTC, by run start.'

const svgStyle: React.CSSProperties = { width: '100%', height: 'auto', display: 'block' }
const summaryStyle: React.CSSProperties = { margin: '0 0 6px', fontSize: FS.small, color: '#3f464c' }
const W = 720, H = 240, L = 52, R = 16, T = 18, B = 32
const plotW = W - L - R, plotH = H - T - B

/** Column centre and a thinned x label for each of `count` days. */
function columns(count: number) {
  const colW = count ? plotW / count : plotW
  const everyNth = Math.max(1, Math.ceil(count / 14))
  return { colW, barW: Math.min(44, colW * 0.7), x: (i: number) => L + colW * i + colW / 2, everyNth }
}

const dayLabel = (day: string, cx: number) => (
  <text x={cx} y={H - 12} textAnchor="middle" fontSize={FS.axis} fill={MUTED}>{day.slice(5)}</text>
)

/** Three gridlines at 0, half and the top. With `integer`, a line whose value is not a whole number is left out. */
function Gridlines({ max, fmt, integer = false }: { max: number; fmt: (v: number) => string; integer?: boolean }) {
  return (
    <>
      {[0, 0.5, 1].filter((f) => !integer || Number.isInteger(max * f)).map((f) => {
        const y = T + plotH - f * plotH
        return (
          <g key={f}>
            <line x1={L} x2={L + plotW} y1={y} y2={y} stroke="#e4e5e0" strokeWidth={1} />
            <text x={L - 6} y={y + 4} textAnchor="end" fontSize={FS.axis} fill={MUTED}>{fmt(max * f)}</text>
          </g>
        )
      })}
    </>
  )
}

const legendStyle: React.CSSProperties = {
  display: 'flex', flexWrap: 'wrap', gap: '4px 14px', listStyle: 'none', padding: 0, margin: '6px 0 0',
  fontSize: FS.small, color: '#3f464c',
}

// ---- outcomes and dollars per day ----------------------------------------

export function DailyBars({ days, mode }: { days: DailyRow[]; mode: 'outcomes' | 'usd' }) {
  const hatch = useId()
  const tip = useTip(W, H)
  const cols = fillDays(days)
  const { colW, barW, x, everyNth } = columns(cols.length)
  const outcomes = mode === 'outcomes'
  const max = outcomes
    ? niceMax(Math.max(0, ...days.map((d) => d.done + d.failed)))
    : niceMax(Math.max(0, ...days.map((d) => d.est_usd ?? 0)))
  const title = outcomes ? 'Finished runs per day' : 'Estimated spend per day'
  const runs = days.reduce((t, d) => t + d.done + d.failed + d.cancelled, 0)
  const done = days.reduce((t, d) => t + d.done, 0)
  const failed = days.reduce((t, d) => t + d.failed, 0)
  const spent = days.reduce((t, d) => t + (d.est_usd ?? 0), 0)
  const priced = days.some((d) => d.est_usd != null)
  const summary = outcomes
    ? `${formatInt(done)} done and ${formatInt(failed)} failed or interrupted over ${days.length} day${days.length === 1 ? '' : 's'}.`
    : priced ? `${formatUsd(spent)} est. over ${days.length} day${days.length === 1 ? '' : 's'}.` : 'No priced spend in this period.'
  const usdText = (d: DailyRow) => (d.est_usd == null
    ? `${d.day}: cost unknown`
    : `${d.day}: ${d.unpriced_tokens > 0 ? 'at least ' : ''}${formatUsd(d.est_usd)} est.`)
  const table = outcomes
    ? { head: ['Day', 'Done', 'Failed or interrupted', 'Cancelled'], right: [1, 2, 3],
        rows: days.map((d) => [d.day, formatInt(d.done), formatInt(d.failed), formatInt(d.cancelled)]) }
    : { head: ['Day', 'Est. USD', 'Tokens on unpriced models'], right: [1, 2],
        rows: days.map((d) => [d.day, d.est_usd == null ? 'cost unknown' : `${formatUsd(d.est_usd)} est.`, formatInt(d.unpriced_tokens)]) }

  return (
    <ChartFrame title={title} n={`${formatInt(runs)} runs`} est={!outcomes} note={NOTE}
                empty={days.length === 0 ? 'No runs in this period.' : null} table={table}>
      <p style={summaryStyle}>{summary}</p>
      <div style={{ position: 'relative' }} onKeyDown={tip.onKeyDown}>
        <svg viewBox={`0 0 ${W} ${H}`} style={svgStyle} role="group" aria-label={title}>
          <defs>
            <pattern id={hatch} width={6} height={6} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width={6} height={6} fill="#3a2a28" />
              <line x1={0} y1={0} x2={0} y2={6} stroke="#ffffff" strokeWidth={2} />
            </pattern>
          </defs>
          <Gridlines max={max} integer={outcomes}
                     fmt={outcomes ? (v) => String(Math.round(v)) : (v) => formatUsdTick(v, max)} />
          {cols.map((c, i) => {
            const cx = x(i)
            const label = i % everyNth === 0 ? dayLabel(c.day, cx) : null
            // A day with no runs is a gap: no mark and no tab stop.
            if ('empty' in c) return <g key={c.day}>{label}</g>
            // One focusable hit area per day, over the drawn marks.
            const hit = (text: string, top: number) => (
              <rect x={cx - colW / 2} y={T} width={colW} height={plotH} fill="transparent" {...tip.mark(text, cx, top)} />
            )
            if (!outcomes) {
              if (c.est_usd == null) {
                // Unknown cost: a dashed empty box, never a zero-height bar.
                return (
                  <g key={c.day}>
                    <rect aria-hidden x={cx - barW / 2} y={T} width={barW} height={plotH} fill="none"
                          stroke={MUTED} strokeWidth={1.5} strokeDasharray="4 3" />
                    {hit(usdText(c), T)}
                    {label}
                  </g>
                )
              }
              const h = (c.est_usd / max) * plotH
              return (
                <g key={c.day}>
                  {c.est_usd > 0
                    ? <rect aria-hidden x={cx - barW / 2} y={T + plotH - Math.max(h, 1)} width={barW} height={Math.max(h, 1)} fill={USD_FILL} />
                    : <line aria-hidden x1={cx - barW / 2} x2={cx + barW / 2} y1={T + plotH - 1} y2={T + plotH - 1} stroke={USD_FILL} strokeWidth={2} />}
                  {hit(usdText(c), T + plotH - h)}
                  {label}
                </g>
              )
            }
            const geo = stackGeometry([c.done, c.failed], max, plotH)
            const total = c.done + c.failed
            const words = `${c.day}: ${c.done} done, ${c.failed} failed or interrupted${c.cancelled > 0 ? `, ${c.cancelled} cancelled` : ''}`
            return (
              <g key={c.day}>
                {c.done > 0 && <rect aria-hidden x={cx - barW / 2} y={T + geo[0].y} width={barW} height={geo[0].h} fill={DONE_FILL} />}
                {c.failed > 0 && <rect aria-hidden x={cx - barW / 2} y={T + geo[1].y} width={barW} height={geo[1].h} fill={`url(#${hatch})`} />}
                {total === 0 && <line aria-hidden x1={cx - barW / 2} x2={cx + barW / 2} y1={T + plotH - 1} y2={T + plotH - 1} stroke={DONE_FILL} strokeWidth={2} />}
                {colW >= 30 && total > 0 && (
                  <text aria-hidden x={cx} y={T + geo[1].y - 4} textAnchor="middle" fontSize={FS.axis} fill={INK}>
                    {c.failed > 0 ? `${c.failed} failed` : total}
                  </text>
                )}
                {hit(words, T + geo[1].y)}
                {label}
              </g>
            )
          })}
        </svg>
        {tip.view}
      </div>
      {outcomes ? (
        <ul aria-label="Legend" style={legendStyle}>
          <li><span aria-hidden style={{ display: 'inline-block', width: 11, height: 11, background: DONE_FILL, marginRight: 5 }} />Done</li>
          <li>
            <svg width={11} height={11} aria-hidden style={{ marginRight: 5, verticalAlign: '-1px' }}>
              <rect width={11} height={11} fill="#3a2a28" />
              <line x1={0} y1={11} x2={11} y2={0} stroke="#fff" strokeWidth={2} />
            </svg>Failed or interrupted
          </li>
        </ul>
      ) : days.some((d) => d.est_usd == null) && (
        <ul aria-label="Legend" style={legendStyle}>
          <li>
            <svg width={11} height={11} aria-hidden style={{ marginRight: 5, verticalAlign: '-1px' }}>
              <rect x={0.75} y={0.75} width={9.5} height={9.5} fill="none" stroke={MUTED} strokeWidth={1.5} strokeDasharray="3 2" />
            </svg>Dashed box: cost unknown
          </li>
        </ul>
      )}
    </ChartFrame>
  )
}

// ---- KER assessment time per day -----------------------------------------

export function LatencyLines({ days }: { days: DailyRow[] }) {
  const tip = useTip(W, H)
  const cols = fillDays(days)
  const { x, everyNth } = columns(cols.length)
  const timed = (c: (typeof cols)[number]): c is DailyRow => !('empty' in c) && c.n_timed >= 5 && c.p50_s != null
  const max = niceMax(Math.max(0, ...days.filter((d) => d.n_timed >= 5).map((d) => (d.p90_s ?? d.p50_s ?? 0) / 60)))
  const y = (s: number) => T + plotH - ((s / 60) / max) * plotH
  const draw = (pick: (d: DailyRow) => number | null) => {
    let path = ''
    let pen = false
    cols.forEach((c, i) => {
      const v = timed(c) ? pick(c) : null
      if (v == null) { pen = false; return }
      path += `${pen ? 'L' : 'M'}${x(i)} ${y(v)} `
      pen = true
    })
    return path.trim()
  }
  const usable = days.filter((d) => d.n_timed >= 5 && d.p50_s != null)
  const last = usable[usable.length - 1]
  const summary = last
    ? `Latest day with enough runs (${last.day}): median ${fmtSecs(last.p50_s)}, p90 ${fmtSecs(last.p90_s)}.`
    : 'No day has 5 KER assessments yet.'

  return (
    <ChartFrame title="KER assessment time per day" n={`${formatInt(usable.length)} of ${formatInt(days.length)} days with 5 or more runs`}
                note={`${NOTE} Days with fewer than 5 assessments are left blank.`}
                empty={usable.length === 0 ? 'Too few KER assessments per day to draw a trend.' : null}
                table={{
                  head: ['Day', 'Assessments', 'p50', 'p90'], right: [1, 2, 3],
                  rows: days.map((d) => [d.day, formatInt(d.n_timed),
                    d.n_timed >= 5 ? fmtSecs(d.p50_s) : '-', d.n_timed >= 5 ? fmtSecs(d.p90_s) : '-']),
                }}>
      <p style={summaryStyle}>{summary}</p>
      <div style={{ position: 'relative' }} onKeyDown={tip.onKeyDown}>
        <svg viewBox={`0 0 ${W} ${H}`} style={svgStyle} role="group" aria-label="KER assessment time per day, median and p90">
          <Gridlines max={max} fmt={(v) => `${Math.round(v * 100) / 100} min`} />
          <path d={draw((d) => d.p90_s)} fill="none" stroke={MUTED} strokeWidth={2} strokeDasharray="5 3" />
          <path d={draw((d) => d.p50_s)} fill="none" stroke={USD_FILL} strokeWidth={2.5} />
          {cols.map((c, i) => {
            const cx = x(i)
            const label = i % everyNth === 0 ? dayLabel(c.day, cx) : null
            if (!timed(c)) return <g key={c.day}>{label}</g>
            return (
              <g key={c.day}>
                <circle cx={cx} cy={y(c.p50_s as number)} r={4.5} fill={USD_FILL} stroke="white" strokeWidth={1}
                        {...tip.mark(`${c.day}: median ${fmtSecs(c.p50_s)}, p90 ${fmtSecs(c.p90_s)}, ${c.n_timed} assessments`, cx, y(c.p50_s as number))} />
                {label}
              </g>
            )
          })}
        </svg>
        {tip.view}
      </div>
      <ul aria-label="Legend" style={legendStyle}>
        <li>Solid line: median (p50)</li>
        <li>Dashed line: p90</li>
      </ul>
    </ChartFrame>
  )
}

// ---- distinct users per week -----------------------------------------------

/** Weeks start on Monday (UTC). A week with no runs is a measured 0, drawn as a baseline. */
export function WeeklyUsers({ weeks, since }: { weeks: { week: string; users: number }[]; since: string }) {
  const tip = useTip(W, H)
  const count = weeks.length
  const colW = count ? plotW / count : plotW
  const barW = Math.min(44, colW * 0.7)
  const everyNth = Math.max(1, Math.ceil(count / 14))
  const max = niceMax(Math.max(0, ...weeks.map((w) => w.users)))
  const title = 'Users who started a run, per week (UTC, Monday start)'
  return (
    <ChartFrame title={title} n={`${count} weeks`} note={`Metered since ${since}. A user who ran in two weeks counts in each.`}
                empty={count === 0 ? 'No runs metered yet' : null}
                table={{ head: ['Week starting', 'Users'], right: [1], rows: weeks.map((w) => [w.week, formatInt(w.users)]) }}>
      <div style={{ position: 'relative' }} onKeyDown={tip.onKeyDown}>
        <svg viewBox={`0 0 ${W} ${H}`} style={svgStyle} role="group" aria-label={title}>
          <Gridlines max={max} integer fmt={(v) => String(Math.round(v))} />
          {weeks.map((w, i) => {
            const cx = L + colW * i + colW / 2
            const h = (w.users / max) * plotH
            return (
              <g key={w.week}>
                {w.users > 0
                  ? <rect aria-hidden x={cx - barW / 2} y={T + plotH - h} width={barW} height={h} fill={USD_FILL} />
                  : <line aria-hidden x1={cx - barW / 2} x2={cx + barW / 2} y1={T + plotH - 1} y2={T + plotH - 1} stroke={USD_FILL} strokeWidth={2} />}
                <rect x={cx - colW / 2} y={T} width={colW} height={plotH} fill="transparent"
                      {...tip.mark(`Week of ${w.week}: ${w.users} user${w.users === 1 ? '' : 's'}`, cx, T + plotH - h)} />
                {i % everyNth === 0 && dayLabel(w.week, cx)}
              </g>
            )
          })}
        </svg>
        {tip.view}
      </div>
    </ChartFrame>
  )
}
