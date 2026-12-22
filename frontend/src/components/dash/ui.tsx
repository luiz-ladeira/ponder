/** Shared pieces of the Platform health panels: section, tile, level mark, toolbar and their styles. */
import { useId, type ReactNode } from 'react'
import { LEVEL_COLOUR, type Level } from './perfHelpers'
import { FS } from './typeScale'

export const INK = '#1f2328'
export const MUTED = '#6b7178'

export const BANNER: Record<Level, { bg: string; border: string }> = {
  ok: { bg: '#e3f1e4', border: '#a9cfac' }, warn: { bg: '#f8eabe', border: '#e0b73f' },
  bad: { bg: '#f3d0c3', border: '#e8b89a' }, unknown: { bg: '#eceee9', border: '#c9ccc6' },
  off: { bg: '#eceee9', border: '#c9ccc6' },
}
export const btn: React.CSSProperties = {
  fontSize: FS.body, padding: '4px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
const card: React.CSSProperties = {
  border: '1px solid #eceee9', borderRadius: 8, padding: '8px 12px', background: 'white', listStyle: 'none',
}
export const note: React.CSSProperties = { margin: 0, fontSize: FS.small, color: MUTED }
export const grid = (min = 170): React.CSSProperties => ({
  display: 'grid', gridTemplateColumns: `repeat(auto-fit, minmax(${min}px, 1fr))`, gap: 8, padding: 0, margin: 0,
})
export const column: React.CSSProperties = { display: 'grid', gap: 8 }

export function Section({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) {
  const id = useId()
  return (
    <section aria-labelledby={id} style={{ marginTop: 18, borderTop: '1px solid #d7d9d3', paddingTop: 8 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12, margin: '0 0 8px' }}>
        <h2 id={id} style={{ fontSize: FS.heading, fontWeight: 600, margin: 0, color: INK }}>{title}</h2>
        {actions}
      </div>
      <div style={column}>{children}</div>
    </section>
  )
}

/** A mark with a distinct shape per level, and always its word beside it. */
export function StatusMark({ level }: { level: Level }) {
  const c = LEVEL_COLOUR[level]
  return (
    <svg width={14} height={14} viewBox="0 0 14 14" aria-hidden style={{ flexShrink: 0 }}>
      {level === 'ok' && <circle cx={7} cy={7} r={5.5} fill={c} />}
      {level === 'warn' && <polygon points="7,1.5 13,12 1,12" fill={c} />}
      {level === 'bad' && <rect x={1.5} y={1.5} width={11} height={11} fill={c} />}
      {level === 'off' && <circle cx={7} cy={7} r={4.5} fill="none" stroke={c} strokeWidth={2} />}
      {level === 'unknown' && <path d="M2 7h10" stroke={c} strokeWidth={2.5} />}
    </svg>
  )
}

/** The word is always in ink: only the mark carries the level colour. */
export function Marked({ level, word }: { level: Level; word: string }) {
  return <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7 }}><StatusMark level={level} />{word}</span>
}

/** A figure that is not known: a word, never 0, with the reason as a tooltip. */
export function Unknown({ why, word = 'unknown' }: { why: string; word?: string }) {
  return <span title={why} style={{ color: MUTED, fontWeight: 400 }}>{word}</span>
}

/**
 * Label, one value, and at most one secondary line (the `lines` joined by a dot).
 * With a `mark`, the status word is the value and `value` becomes the first secondary text.
 */
export function Tile({ label, value, mark, lines = [], children }: {
  label: string; value: ReactNode; mark?: { level: Level; word: string }
  lines?: (string | null | false)[]; children?: ReactNode
}) {
  const second: ReactNode[] = [...(mark ? [value] : []), ...lines].filter((l) => l !== null && l !== false && l !== '')
  return (
    <li style={card}>
      <div style={{ fontSize: FS.small, color: MUTED }}>{label}</div>
      <div style={{ fontSize: FS.value, fontWeight: 600, color: INK, fontVariantNumeric: 'tabular-nums' }}>
        {mark ? <Marked level={mark.level} word={mark.word} /> : value}
      </div>
      {second.length > 0 && (
        <div style={{ fontSize: FS.small, color: MUTED }}>
          {second.map((l, i) => <span key={i}>{i > 0 && ' · '}<span>{l}</span></span>)}
        </div>
      )}
      {children}
    </li>
  )
}

export function Alert({ children }: { children: ReactNode }) {
  return (
    <div role="alert" style={{ padding: '6px 12px', background: BANNER.bad.bg, border: `1px solid ${BANNER.bad.border}`,
                               borderRadius: 8, color: '#8d3621', fontSize: FS.body }}>
      {children}
    </div>
  )
}

export const Loading = ({ what = '' }: { what?: string }) => (
  <p role="status" style={{ ...note, fontSize: FS.body }}>Loading{what ? ` ${what}` : ''}.</p>
)

/** "Data as of 10:00 UTC." for an ISO instant, or '' when there is none. */
export const asOfUtc = (iso: string | null | undefined) => {
  const t = iso ? Date.parse(iso) : NaN
  return Number.isNaN(t) ? '' : `Data as of ${new Date(t).toISOString().slice(11, 16)} UTC.`
}

export function Toolbar({ busy, asOf, onRefresh, children }: {
  busy: boolean; asOf: string | null | undefined; onRefresh: () => void; children?: ReactNode
}) {
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10, marginTop: 12 }}>
      {children}
      <button type="button" style={btn} disabled={busy} onClick={onRefresh}>{busy ? 'Refreshing.' : 'Refresh now'}</button>
      <span style={{ fontSize: FS.small, color: MUTED }}>{asOfUtc(asOf)}</span>
    </div>
  )
}

export function About({ children }: { children: ReactNode }) {
  return (
    <details style={{ marginTop: 18, fontSize: FS.small, color: '#3f464c' }}>
      <summary style={{ cursor: 'pointer', fontSize: FS.body }}>About these figures</summary>
      <div style={{ display: 'grid', gap: 6, marginTop: 6, maxWidth: 760 }}>{children}</div>
    </details>
  )
}
