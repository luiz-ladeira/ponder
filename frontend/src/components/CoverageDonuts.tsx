/**
 * How much of the AOP-Wiki actually carries an assessment, as two donuts.
 *
 * The figures and the arc geometry come from src/data/aopwikiCoverage.ts,
 * which is generated from the local snapshot — nothing here is typed in by
 * hand, and re-running the generator after a quarterly update moves every
 * number and every arc.
 *
 * Labels are permanent: a dot on the arc centroid, an elbow leader line, the
 * name and then the count and share. Hover is for emphasis only — it dims the
 * other arcs, nudges the hovered one along its bisector, swaps the figure in
 * the middle, and opens a card saying what that segment holds.
 */
import { useEffect, useState } from 'react'
import { COVERAGE_CHARTS, type CoverageSegment } from '../aopwikiCoverage'

const CSS = `
.cov-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:40px}
@media (max-width:980px){.cov-grid{grid-template-columns:1fr}}
.cov-card h3{color:#1f2328;font-size:13px;font-weight:600;letter-spacing:.04em;
 text-transform:uppercase;margin:0 0 2px;padding-bottom:10px;border-bottom:1px solid #e4e5e0}
.cov-card svg{display:block;width:100%;height:auto;overflow:visible}
.cov-seg{cursor:pointer;outline:none}
.cov-slice{transform-origin:150px 150px;transition:transform .18s cubic-bezier(.2,.8,.3,1)}
.cov-ring.on .cov-seg{opacity:.32;transition:opacity .18s}
.cov-ring.on .cov-seg.hot{opacity:1}
.cov-ring.on .cov-seg.hot .cov-slice{transform:translate(var(--dx),var(--dy))}
.cov-seg:focus-visible .cov-slice{stroke:#1f2328;stroke-width:2}
.cov-dot{fill:#a7adb3}
.cov-lead{fill:none;stroke:#a7adb3;stroke-width:1}
.cov-lab{fill:#4b5157;font-size:13.5px}
.cov-lab .v{fill:#1f2328;font-weight:650;font-variant-numeric:tabular-nums}
.cov-lab .p{fill:#6b7178;font-weight:400}
.cov-ctr-n{text-anchor:middle;fill:#1f2328;font-size:33px;font-weight:650;
 letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.cov-ctr-l{text-anchor:middle;fill:#6b7178;font-size:12px;letter-spacing:.05em;
 text-transform:uppercase}
.cov-tip{position:fixed;z-index:60;pointer-events:none;width:300px;background:#fff;
 border:1px solid #e4e5e0;border-radius:9px;padding:14px 16px 15px;
 box-shadow:0 10px 30px -8px rgba(31,35,40,.22),0 2px 6px rgba(31,35,40,.06)}
.cov-tip .h{color:#1f2328;font-weight:600;font-size:14.5px}
.cov-tip .fig{color:#1f2328;font-size:25px;font-weight:650;letter-spacing:-.02em;
 margin:7px 0 2px;font-variant-numeric:tabular-nums}
.cov-tip .fig em{font-style:normal;font-size:14px;font-weight:500;color:#6b7178;
 margin-left:7px}
.cov-tip p{font-size:13.5px;line-height:1.5;margin:8px 0 0;color:#4b5157}
@media (prefers-reduced-motion:reduce){.cov-slice{transition:none}}
`

const n = (v: number) => v.toLocaleString('en-GB')

/** Pale fills need a readable accent on the card. */
const ACCENT: Record<string, string> = {
  'url(#hatch)': '#cfd2cc',   // no pathway drawn
  '#8cba6e': '#4f8a3d',       // fully assessed
  '#f0cf6a': '#9a7b14',       // partly written
  '#eebcaa': '#8d3621',       // nothing written
}
function accent(colour: string) {
  return ACCENT[colour] ?? colour
}

export default function CoverageDonuts() {
  const [hot, setHot] = useState<{ chart: string; i: number; seg: CoverageSegment } | null>(null)
  const [at, setAt] = useState({ x: 0, y: 0 })

  useEffect(() => {
    if (!hot) return
    const drop = () => setHot(null)
    window.addEventListener('scroll', drop, { passive: true })
    window.addEventListener('blur', drop)
    return () => {
      window.removeEventListener('scroll', drop)
      window.removeEventListener('blur', drop)
    }
  }, [hot])

  function place(e: React.MouseEvent) {
    const w = 300, h = 210
    let x = e.clientX + 18
    if (x + w > window.innerWidth - 12) x = e.clientX - w - 18
    const y = Math.min(Math.max(12, e.clientY - h / 2), window.innerHeight - h - 12)
    setAt({ x: Math.max(12, x), y })
  }

  return (
    <>
      <style>{CSS}</style>
      <div className="cov-grid" onMouseLeave={() => setHot(null)}>
        {COVERAGE_CHARTS.map((chart) => {
          const live = hot?.chart === chart.id ? hot : null
          const hatched = chart.segments.some((s) => s.color.startsWith('url'))
          return (
            <section className="cov-card" key={chart.id}
                     onMouseLeave={() => setHot(null)}>
              <h3>{chart.title}</h3>
              <svg viewBox={chart.viewBox} role="list"
                   aria-label={`${chart.title}: assessment coverage`}>
                {hatched && (
                  <defs>
                    <pattern id={`cov-hatch-${chart.id}`} width="7" height="7"
                             patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                      <rect width="7" height="7" fill="#f6f7f4" />
                      <line x1="0" y1="0" x2="0" y2="7" stroke="#cfd2cc" strokeWidth="2.2" />
                    </pattern>
                  </defs>
                )}
                <g className={`cov-ring${live ? ' on' : ''}`}>
                  {chart.segments.map((s, i) => (
                    <g key={s.label} className={`cov-seg${live?.i === i ? ' hot' : ''}`}
                       tabIndex={0} role="listitem"
                       aria-label={`${s.label}: ${n(s.n)} of ${n(chart.total)}`}
                       onMouseEnter={(e) => { setHot({ chart: chart.id, i, seg: s }); place(e) }}
                       onMouseMove={place}
                       onFocus={() => setHot({ chart: chart.id, i, seg: s })}
                       onBlur={() => setHot(null)}>
                      <path className="cov-slice" d={s.d} strokeWidth={0}
                            fill={s.color.startsWith('url')
                              ? `url(#cov-hatch-${chart.id})` : s.color}
                            style={{ ['--dx' as string]: `${s.dx}px`,
                                     ['--dy' as string]: `${s.dy}px` }} />
                      <circle className="cov-dot" cx={s.ctx} cy={s.cty} r={2.2} />
                      <polyline className="cov-lead"
                                points={`${s.ctx},${s.cty} ${s.ix},${s.iy} ${s.lx},${s.iy}`} />
                      <text className="cov-lab" x={s.lx + (s.right ? 3 : -3)} y={s.iy}
                            textAnchor={s.right ? 'start' : 'end'}>
                        {s.label}
                        <tspan className="v" x={s.lx + (s.right ? 3 : -3)} dy="1.35em">
                          {n(s.n)}<tspan className="p">{`  ${s.pct.toFixed(1)}%`}</tspan>
                        </tspan>
                      </text>
                    </g>
                  ))}
                </g>
                <text className="cov-ctr-n" x={150} y={146}>
                  {live ? n(live.seg.n) : n(chart.total)}
                </text>
                <text className="cov-ctr-l" x={150} y={169}>
                  {live ? `${live.seg.pct.toFixed(1)}% of ${n(chart.total)}` : chart.unit}
                </text>
              </svg>
            </section>
          )
        })}
      </div>

      {hot && (
        <div className="cov-tip" role="tooltip"
             style={{ left: at.x, top: at.y, borderTop: `3px solid ${accent(hot.seg.color)}` }}>
          <div className="h">{hot.seg.label}</div>
          <div className="fig">{n(hot.seg.n)}
            <em>{hot.seg.pct.toFixed(1)}% of {n(
              COVERAGE_CHARTS.find((c) => c.id === hot.chart)!.total)}</em>
          </div>
          <p>{hot.seg.what}</p>
        </div>
      )}
    </>
  )
}
