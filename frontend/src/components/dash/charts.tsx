/**
 * The dashboard's charts, drawn as plain inline SVG: no chart library.
 * Each sits in a ChartFrame, so every chart has its table, its sample size and
 * its empty sentence, and each mark is focusable and carries its own words.
 */
import { BAR_SEGMENT_SEPARATOR, DASHBOARD, modelColour } from '../../design/tokens'
import ChartFrame, { Legend, useTip } from './ChartFrame'
import {
  fillDays, fmtSecs, formatInt, formatTokens, formatUsd, jitter, niceMax, rankCosts,
  nLabel, stackGeometry,
} from './perfHelpers'
import type { DayRow, RunCostRow } from './perfTypes'

const INK = '#1f2328'
const MUTED = '#6b7178'
const shortModel = (m: string) => m.replace(/^claude-/, '')
const usdEst = (v: number | null) => (v == null ? 'cost unknown' : `${formatUsd(v)} est.`)

const svgStyle: React.CSSProperties = { width: '100%', height: 'auto', display: 'block' }

// ---- (a) daily tokens by model -------------------------------------------

export function TokenChart({ days, runs }: { days: DayRow[]; runs: number }) {
  const W = 720, H = 270, L = 52, R = 130, T = 20, B = 36
  const plotW = W - L - R, plotH = H - T - B
  const tip = useTip(W, H)
  const cols = fillDays(days)
  const breakdown = (d: DayRow) => (d.model_breakdown?.length ? d.model_breakdown
    : [{ model: 'other', input_tokens: d.input_tokens, output_tokens: d.output_tokens, est_usd: d.est_usd }])
  const models = [...new Set(days.flatMap((d) => breakdown(d).map((b) => b.model)))].sort()
  const dayTotal = (d: DayRow) => breakdown(d).reduce((t, b) => t + b.input_tokens + b.output_tokens, 0)
  const max = niceMax(Math.max(0, ...days.map(dayTotal)))
  const colW = cols.length ? plotW / cols.length : plotW
  const barW = Math.min(44, colW * 0.7)
  const everyNth = Math.ceil(cols.length / 14)
  const lastFull = [...cols].reverse().findIndex((c) => !('empty' in c))
  const lastIdx = lastFull < 0 ? -1 : cols.length - 1 - lastFull

  const tableRows = days.flatMap((d) => breakdown(d).map((b) => [
    d.day, shortModel(b.model), formatInt(b.input_tokens), formatInt(b.output_tokens),
    usdEst(b.est_usd),
  ]))

  return (
    <ChartFrame title="Tokens per day, by model" n={nLabel(runs)}
                empty={days.length === 0 ? 'No runs in this period.' : null}
                table={{ head: ['Day', 'Model', 'Input', 'Output', 'Est. USD'], rows: tableRows, right: [2, 3, 4] }}>
      <div style={{ position: 'relative' }} onKeyDown={tip.onKeyDown}>
        <svg viewBox={`0 0 ${W} ${H}`} style={svgStyle} role="group" aria-label="Tokens per day, stacked by model">
          {[0, 0.5, 1].map((f) => {
            const y = T + plotH - f * plotH
            return (
              <g key={f}>
                <line x1={L} x2={L + plotW} y1={y} y2={y} stroke="#e4e5e0" strokeWidth={1} />
                <text x={L - 6} y={y + 4} textAnchor="end" fontSize={11} fill={MUTED}>{formatTokens(max * f)}</text>
              </g>
            )
          })}
          {cols.map((c, i) => {
            const cx = L + colW * i + colW / 2
            const x = cx - barW / 2
            const label = i % everyNth === 0 ? (
              <text x={cx} y={H - 14} textAnchor="middle" fontSize={11} fill={MUTED}>{c.day.slice(5)}</text>
            ) : null
            if ('empty' in c) {
              return (
                <g key={c.day}>
                  <rect x={x} y={T} width={barW} height={plotH} fill="transparent"
                        {...tip.mark(`${c.day}: no runs`, cx, T + plotH)} />
                  {label}
                </g>
              )
            }
            const parts = breakdown(c)
            const ordered = models.map((m) => parts.find((p) => p.model === m)).filter(Boolean) as typeof parts
            const geo = stackGeometry(ordered.map((p) => p.input_tokens + p.output_tokens), max, plotH)
            const total = dayTotal(c)
            return (
              <g key={c.day}>
                {ordered.map((p, k) => {
                  const text = `${c.day}, ${shortModel(p.model)}: ${formatInt(p.input_tokens + p.output_tokens)} tokens `
                    + `(input ${formatInt(p.input_tokens)}, output ${formatInt(p.output_tokens)}), ${usdEst(p.est_usd)}`
                  return (
                    <rect key={p.model} x={x} y={T + geo[k].y} width={barW} height={geo[k].h}
                          fill={modelColour(p.model)} stroke={BAR_SEGMENT_SEPARATOR.colour}
                          strokeWidth={BAR_SEGMENT_SEPARATOR.width}
                          {...tip.mark(text, cx, T + geo[k].y)} />
                  )
                })}
                {colW >= 34 && (
                  <text x={cx} y={T + plotH - (total / max) * plotH - 4} textAnchor="middle" fontSize={11}
                        fill={INK}>{formatTokens(total)}</text>
                )}
                {label}
                {i === lastIdx && ordered.map((p, k) => (geo[k].h >= 11 ? (
                  <text key={p.model} x={x + barW + 6} y={T + geo[k].y + geo[k].h / 2 + 4} fontSize={11}
                        fill={INK}>{shortModel(p.model)}</text>
                ) : null))}
              </g>
            )
          })}
        </svg>
        {tip.view}
      </div>
      <Legend items={models.map((m) => ({ label: shortModel(m), colour: modelColour(m) }))} />
    </ChartFrame>
  )
}

// ---- (b) cost per run ----------------------------------------------------

export function CostChart({ runs }: { runs: RunCostRow[] }) {
  const ranked = rankCosts(runs, 10)
  const rowH = 28, L = 230, R = 110, W = 720, T = 4
  const H = T + ranked.length * rowH + 4
  const tip = useTip(W, H)
  const max = Math.max(0, ...ranked.map((r) => r.usd ?? 0))
  const barMax = W - L - R
  const models = [...new Set(runs.map((r) => r.model).filter(Boolean) as string[])].sort()
  const textOf = (r: (typeof ranked)[number]) => r.run
    ? `${r.label}: ${usdEst(r.usd)}, ${r.run.model ? shortModel(r.run.model) : 'model unknown'}, `
      + `${fmtSecs(r.run.duration_s)}, ${r.run.status}`
    : `${r.label}: ${usdEst(r.usd)}`

  return (
    <ChartFrame title="Cost per run, highest first" n={`n = ${runs.length}`} est
                empty={runs.length === 0 ? 'No runs in this period.' : null}
                table={{
                  head: ['Run', 'Model', 'Status', 'Est. USD'],
                  rows: ranked.map((r) => [r.label, r.run?.model ? shortModel(r.run.model) : '-', r.run?.status ?? '-', usdEst(r.usd)]),
                  right: [3],
                }}>
      <div style={{ position: 'relative' }} onKeyDown={tip.onKeyDown}>
        <svg viewBox={`0 0 ${W} ${H}`} style={svgStyle} role="group" aria-label="Estimated cost per run">
          {ranked.map((r, i) => {
            const y = T + i * rowH
            const w = max > 0 && r.usd ? Math.max(2, (r.usd / max) * barMax) : 0
            const name = r.label.length > 34 ? `${r.label.slice(0, 33)}…` : r.label
            return (
              <g key={r.label + i} {...tip.mark(textOf(r), L + w, y)}>
                <rect x={0} y={y} width={W} height={rowH} fill="transparent" />
                <text x={L - 8} y={y + rowH / 2 + 4} textAnchor="end" fontSize={12} fill={INK}>{name}</text>
                <rect x={L} y={y + 5} width={w} height={rowH - 10} fill={modelColour(r.run?.model)} />
                <text x={L + w + 6} y={y + rowH / 2 + 4} fontSize={12} fill={INK}>{usdEst(r.usd)}</text>
              </g>
            )
          })}
          <line x1={L} x2={L} y1={T} y2={H - 4} stroke="#c9ccc6" />
        </svg>
        {tip.view}
      </div>
      <Legend items={models.map((m) => ({ label: shortModel(m), colour: modelColour(m) }))} />
    </ChartFrame>
  )
}

// ---- (c) full-text source split ------------------------------------------

const SOURCE_NAME = { europepmc: 'Europe PMC', pmc: 'NCBI PMC' } as const

export function SourceSplit({ rows }: { rows: { source: 'europepmc' | 'pmc'; fulltexts: number }[] }) {
  const W = 720, H = 74
  const tip = useTip(W, H)
  const total = rows.reduce((t, r) => t + r.fulltexts, 0)
  let at = 0
  return (
    <ChartFrame title="Where full texts came from" n={`n = ${formatInt(total)} full texts`}
                empty={total === 0 ? 'No full texts were downloaded in this period.' : null}
                table={{
                  head: ['Source', 'Full texts', 'Share'],
                  rows: rows.map((r) => [SOURCE_NAME[r.source] ?? r.source, formatInt(r.fulltexts),
                    total ? `${Math.round((r.fulltexts / total) * 1000) / 10}%` : '-']),
                  right: [1, 2],
                }}>
      <div style={{ position: 'relative' }} onKeyDown={tip.onKeyDown}>
        <svg viewBox={`0 0 ${W} ${H}`} style={svgStyle} role="group" aria-label="Share of full texts by source">
          {rows.filter((r) => r.fulltexts > 0).map((r) => {
            const w = (r.fulltexts / total) * W
            const x = at
            at += w
            const pct = Math.round((r.fulltexts / total) * 1000) / 10
            const name = SOURCE_NAME[r.source] ?? r.source
            return (
              <g key={r.source} {...tip.mark(`${name}: ${formatInt(r.fulltexts)} full texts, ${pct}%`, x + w / 2, 10)}>
                <rect x={x} y={10} width={w} height={26} fill={DASHBOARD.sources[r.source] ?? DASHBOARD.models.other}
                      stroke={BAR_SEGMENT_SEPARATOR.colour} strokeWidth={BAR_SEGMENT_SEPARATOR.width} />
                <text x={x + (x === 0 ? 0 : w)} textAnchor={x === 0 ? 'start' : 'end'} y={56} fontSize={12} fill={INK}>
                  {name} {pct}%
                </text>
              </g>
            )
          })}
        </svg>
        {tip.view}
      </div>
    </ChartFrame>
  )
}

// ---- run durations -------------------------------------------------------

const STRIP_CAP = 200

export function DurationStrip({ durations, p50 }: { durations: number[]; p50: number | null }) {
  const W = 720, H = 120, L = 16, R = 16
  const tip = useTip(W, H)
  const shown = durations.slice(0, STRIP_CAP)
  const max = niceMax(Math.max(0, ...shown))
  const x = (s: number) => L + (s / max) * (W - L - R)
  return (
    <ChartFrame title="Duration of each run" n={nLabel(durations.length)}
                note={durations.length > STRIP_CAP ? `Showing the first ${STRIP_CAP} runs.` : undefined}
                empty={durations.length === 0 ? 'No runs in this period.' : null}
                table={{ head: ['Run', 'Duration'], rows: shown.map((d, i) => [`Run ${i + 1}`, fmtSecs(d)]), right: [1] }}>
      <div style={{ position: 'relative' }} onKeyDown={tip.onKeyDown}>
        <svg viewBox={`0 0 ${W} ${H}`} style={svgStyle} role="group" aria-label="Duration of each run">
          <line x1={L} x2={W - R} y1={86} y2={86} stroke="#c9ccc6" />
          {[0, 0.5, 1].map((f) => (
            <text key={f} x={x(max * f)} y={106} fontSize={11} fill={MUTED}
                  textAnchor={f === 0 ? 'start' : f === 1 ? 'end' : 'middle'}>{fmtSecs(max * f)}</text>
          ))}
          {p50 != null && p50 <= max && (
            <g>
              <line x1={x(p50)} x2={x(p50)} y1={14} y2={86} stroke={INK} strokeDasharray="4 3" />
              <text x={x(p50) + 4} y={12} fontSize={11} fill={INK}>p50 {fmtSecs(p50)}</text>
            </g>
          )}
          {shown.map((d, i) => (
            <circle key={i} cx={x(Math.min(d, max))} cy={26 + jitter(i) * 48} r={4.5} fill="#3f464c"
                    stroke="white" strokeWidth={1}
                    {...tip.mark(`Run ${i + 1}: ${fmtSecs(d)}`, x(Math.min(d, max)), 26 + jitter(i) * 48)} />
          ))}
        </svg>
        {tip.view}
      </div>
    </ChartFrame>
  )
}
