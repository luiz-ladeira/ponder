import { useState, type ReactNode } from 'react'
import DataTable from './DataTable'
import { FS } from './typeScale'

/**
 * A tooltip shared by the marks of one chart. Each mark gets tabIndex 0 and an
 * aria-label, and the tooltip shows the same words; Escape closes it. The
 * chart's box is `position: relative` and the tooltip is placed in viewBox
 * units, so it follows the drawing when the SVG scales.
 */
export function useTip(width: number, height: number) {
  const [tip, setTip] = useState<{ text: string; x: number; y: number } | null>(null)
  const mark = (text: string, x: number, y: number) => ({
    tabIndex: 0, role: 'img', 'aria-label': text,
    onMouseEnter: () => setTip({ text, x, y }), onMouseLeave: () => setTip(null),
    onFocus: () => setTip({ text, x, y }), onBlur: () => setTip(null),
  })
  const view = tip && (
    <div role="tooltip" style={{
      position: 'absolute', pointerEvents: 'none', zIndex: 5, maxWidth: 260,
      left: `${Math.min(Math.max(tip.x / width, 0.12), 0.88) * 100}%`, top: `${(tip.y / height) * 100}%`,
      transform: 'translate(-50%, calc(-100% - 6px))', background: '#2b3136', color: 'white',
      padding: '5px 9px', borderRadius: 6, fontSize: FS.small, lineHeight: 1.4,
    }}>{tip.text}</div>
  )
  const onKeyDown = (e: React.KeyboardEvent) => { if (e.key === 'Escape') setTip(null) }
  return { mark, view, onKeyDown }
}

export function Legend({ items }: { items: { label: string; colour: string }[] }) {
  return (
    <ul aria-label="Legend" style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 14px', listStyle: 'none',
                                      padding: 0, margin: '6px 0 0', fontSize: FS.small, color: '#3f464c' }}>
      {items.map((i) => (
        <li key={i.label} style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
          <span aria-hidden style={{ width: 11, height: 11, background: i.colour, display: 'inline-block', borderRadius: 2 }} />
          {i.label}
        </li>
      ))}
    </ul>
  )
}

/**
 * The frame every chart sits in: title, sample size, an estimate flag, and a
 * switch to the same numbers as a table. `empty` replaces the chart with its
 * one-sentence reason.
 */
export default function ChartFrame({ title, n, est, note, empty, table, children }: {
  title: string
  n: string
  est?: boolean
  note?: string
  empty: string | null
  table: { head: string[]; rows: ReactNode[][]; right?: number[] }
  children: ReactNode
}) {
  const [asTable, setAsTable] = useState(false)
  return (
    <figure style={{ margin: 0, border: '1px solid #eceee9', borderRadius: 8, padding: '8px 12px', background: 'white' }}>
      <figcaption style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '2px 10px', marginBottom: 8 }}>
        <strong style={{ fontSize: FS.body, fontWeight: 600, color: '#1f2328' }}>{title}</strong>
        <span style={{ fontSize: FS.small, color: '#6b7178' }}>{n}</span>
        {est && <span style={{ fontSize: FS.small, color: '#6b7178' }}>est.</span>}
        {!empty && (
          <button type="button" aria-pressed={asTable} onClick={() => setAsTable((v) => !v)}
                  style={{ marginLeft: 'auto', fontSize: FS.small, padding: '3px 9px', borderRadius: 6,
                           border: '1px solid #c9ccc6', background: 'white', color: '#3f464c', cursor: 'pointer' }}>
            {asTable ? 'View as chart' : 'View as table'}
          </button>
        )}
      </figcaption>
      {empty ? <p style={{ color: '#6b7178', fontSize: FS.body, margin: '10px 0' }}>{empty}</p>
        : asTable ? <DataTable caption={`${title} (table)`} head={table.head} rows={table.rows} right={table.right} />
        : children}
      {note && !empty && <p style={{ color: '#6b7178', fontSize: FS.small, margin: '6px 0 0' }}>{note}</p>}
    </figure>
  )
}
