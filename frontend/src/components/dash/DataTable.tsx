import type { ReactNode } from 'react'
import { SCROLL_CUE, cell, th } from '../Console'
import { FS } from './typeScale'

/**
 * One table for the whole dashboard: a caption, column headers with scope,
 * numbers right-aligned in tabular figures. It scrolls sideways inside its own
 * box on a narrow screen, and the box can be reached by keyboard.
 */
export default function DataTable({ caption, head, rows, right = [], empty }: {
  caption: string
  head: string[]
  rows: ReactNode[][]
  /** Column indexes that hold numbers. */
  right?: number[]
  empty?: string
}) {
  if (rows.length === 0 && empty) return <p style={{ color: '#6b7178', fontSize: FS.body, margin: '6px 0' }}>{empty}</p>
  const num: React.CSSProperties = { textAlign: 'right', fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }
  return (
    <div role="region" aria-label={caption} tabIndex={0}
         style={{ overflowX: 'auto', border: '1px solid #eceee9', borderRadius: 8, ...SCROLL_CUE }}>
      <table style={{ borderCollapse: 'collapse', width: '100%', minWidth: 480 }}>
        <caption style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)' }}>
          {caption}
        </caption>
        <thead>
          <tr>{head.map((h, i) => (
            <th key={h} scope="col" style={{ ...th, fontSize: FS.small, padding: '4px 11px', ...(right.includes(i) ? { textAlign: 'right' } : {}) }}>{h}</th>
          ))}</tr>
        </thead>
        <tbody>
          {rows.map((r, ri) => (
            <tr key={ri}>{r.map((c, ci) => (
              ci === 0
                ? <th key={ci} scope="row" style={{ ...cell, fontSize: FS.body, padding: '4px 11px', textAlign: 'left', fontWeight: 600 }}>{c}</th>
                : <td key={ci} style={{ ...cell, fontSize: FS.body, padding: '4px 11px', ...(right.includes(ci) ? num : {}) }}>{c}</td>
            ))}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
