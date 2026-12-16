/**
 * The console's "AOP assessments" tab (NU-06).
 *
 * The tab beside it lists KER assessments and is now named for what it holds;
 * before this, "Assessments" meant KERs only and an assembled AOP appeared
 * nowhere in the console at all, so the only way to reach one was to remember
 * its workspace.
 *
 * Three things this table does that the KER table next door also does, for
 * the same reasons: it filters and sorts in the browser over rows the server
 * already sent (the list is one request and is small), it states the row
 * count beside the filter so a filtered view cannot be mistaken for an empty
 * installation, and Open navigates by hash so the link can be copied.
 *
 * The status chip is NOT colour-only. Every chip carries its own words —
 * "4/6 assessed", "export ready" — because a chip whose meaning is its colour
 * is a chip that means nothing to a reader who cannot distinguish the two
 * colours, and nothing at all in a printed page.
 */
import axios from 'axios'
import { useEffect, useMemo, useState } from 'react'
import { apiError } from '../session'
import { hashFor } from '../useHashRoute'

export interface AopRow {
  id: string
  aop_id: string
  title: string
  version: number
  created_at?: string
  n_kers: number
  n_done: number
  origin?: string
  export_ready?: boolean
  export_blockers?: string[]
}

type SortKey = 'title' | 'progress' | 'created_at'

const INK = '#1f2328'
const MUTED = '#6b7178'

const cell: React.CSSProperties = {
  padding: '9px 11px', borderBottom: '1px solid #f6f7f4', fontSize: 13,
  verticalAlign: 'top',
}

const head: React.CSSProperties = {
  ...cell, fontWeight: 650, color: MUTED, fontSize: 12, textAlign: 'left',
  background: '#fbfbfa',
}

const sortButton: React.CSSProperties = {
  font: 'inherit', fontWeight: 650, color: MUTED, background: 'none',
  border: 'none', padding: '2px 0', cursor: 'pointer', minHeight: 24,
}

const SORT_LABEL: Record<SortKey, string> = {
  title: 'AOP', progress: 'Relationships', created_at: 'Started',
}

/** The words a chip carries, which are the chip's meaning. */
export function progressLabel(row: AopRow): string {
  if (row.n_kers === 0) return 'no relationships'
  if (row.n_done === 0) return `0/${row.n_kers} assessed`
  if (row.n_done >= row.n_kers) return `all ${row.n_kers} assessed`
  return `${row.n_done}/${row.n_kers} assessed`
}

export function readinessLabel(row: AopRow): string {
  if (row.export_ready === true) return 'export ready'
  if (row.export_ready === false) return 'not export ready'
  return 'readiness not reported'
}

/**
 * What the Export cell shows: the chip words and the reasons behind them.
 *
 * GET /api/aops (the console's list, which spans projects) returns summary
 * rows WITHOUT export_ready or export_blockers; only the per-project route
 * computes them (backend/api/project_items_routes.py). So on this screen the
 * server's verdict is normally absent and the cells used to read "readiness
 * not reported" for every row, which answers nothing. What the row DOES carry
 * is n_kers and n_done, and two of the server's blockers follow from those
 * alone: no relationships, and relationships not yet assessed. Those are
 * stated as fact. The remaining checks (key events, MIE, AO) need the payload,
 * so a row that passes the counts says "all assessed; open to check the rest"
 * rather than claiming it is ready. When the server does send its verdict, it
 * wins.
 */
export function readinessState(row: AopRow): {
  label: string; blockers: string[]; tone: 'done' | 'part' | 'none'
} {
  if (row.export_ready === true) {
    return { label: 'export ready', blockers: [], tone: 'done' }
  }
  if (row.export_ready === false) {
    return { label: 'not export ready', blockers: row.export_blockers ?? [], tone: 'none' }
  }
  if (row.n_kers === 0) {
    return { label: 'not export ready', blockers: ['It has no relationships.'], tone: 'none' }
  }
  if (row.n_done < row.n_kers) {
    const left = row.n_kers - row.n_done
    return { label: 'not export ready',
      blockers: [`${left} relationship(s) are not assessed.`], tone: 'none' }
  }
  return { label: 'all assessed; open to check the rest', blockers: [], tone: 'part' }
}

function Chip({ text, tone }: { text: string; tone: 'done' | 'part' | 'none' }) {
  const background = tone === 'done' ? '#eef2ec'
    : tone === 'part' ? '#f3f1ea' : '#f6f6f6'
  return (
    <span style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 10,
      border: '1px solid #e3e5e0', background, fontSize: 11.5, color: INK,
      whiteSpace: 'nowrap',
    }}>{text}</span>
  )
}

export default function AopAssessmentsPanel({ rows, onOpen }: {
  /** Supplied by a caller that already has them; otherwise fetched here. */
  rows?: AopRow[]
  onOpen?: (id: string) => void
}) {
  const [fetched, setFetched] = useState<AopRow[] | null>(rows ?? null)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('')
  const [sort, setSort] = useState<SortKey>('created_at')

  useEffect(() => {
    if (rows) { setFetched(rows); return }
    let live = true
    axios.get('/api/aops')
      .then((r) => { if (live) setFetched(Array.isArray(r.data) ? r.data : []) })
      .catch((e) => { if (live) setError(apiError(e)) })
    return () => { live = false }
  }, [rows])

  const all = fetched ?? []
  const shown = useMemo(() => {
    const needle = filter.trim().toLowerCase()
    const matched = needle
      ? all.filter((r) => `${r.title} ${r.aop_id} ${r.id}`.toLowerCase()
        .includes(needle))
      : all.slice()
    matched.sort((a, b) => {
      if (sort === 'title') return a.title.localeCompare(b.title)
      if (sort === 'progress') {
        const ratio = (r: AopRow) => (r.n_kers ? r.n_done / r.n_kers : -1)
        return ratio(b) - ratio(a)
      }
      return String(b.created_at ?? '').localeCompare(String(a.created_at ?? ''))
    })
    return matched
  }, [all, filter, sort])

  if (error) {
    return <p style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>
  }
  if (fetched === null) {
    return <p style={{ color: MUTED, fontSize: 13 }}>Loading AOP assessments…</p>
  }

  return (
    <div>
      <h2 style={{ fontSize: 16, margin: '0 0 4px', color: INK }}>AOP assessments</h2>
      <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 12px', lineHeight: 1.5 }}>
        Every AOP assembled in a project you can open. The Export column says
        whether the AOP can be exported yet and, if not, what is missing.
      </p>
      <div style={{ display: 'flex', gap: 10, alignItems: 'center',
        marginBottom: 10, flexWrap: 'wrap' }}>
        <input
          aria-label="Filter AOP assessments"
          placeholder="Filter by title or AOP number"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          style={{ padding: '6px 9px', border: '1px solid #e3e5e0',
            borderRadius: 6, fontSize: 13, minWidth: 260 }}
        />
        <span style={{ fontSize: 12.5, color: MUTED }} data-testid="aop-row-count">
          {shown.length} of {all.length} shown
        </span>
      </div>

      <table style={{ width: '100%', borderCollapse: 'collapse',
        background: 'white' }}>
        <thead>
          <tr>
            {(['title', 'progress'] as SortKey[]).map((k) => (
              <th key={k} style={head}
                  aria-sort={sort === k ? (k === 'title' ? 'ascending' : 'descending') : 'none'}>
                <button type="button" style={sortButton} onClick={() => setSort(k)}>
                  {SORT_LABEL[k]}{sort === k ? (k === 'title' ? ' \u25B2' : ' \u25BC') : ''}
                </button>
              </th>
            )).concat([<th key="export" style={head}>Export</th>])}
            <th style={head}
                aria-sort={sort === 'created_at' ? 'descending' : 'none'}>
              <button type="button" style={sortButton} onClick={() => setSort('created_at')}>
                Started{sort === 'created_at' ? ' \u25BC' : ''}
              </button>
            </th>
            <th style={{ ...head, cursor: 'default' }}>&nbsp;</th>
          </tr>
        </thead>
        <tbody>
          {shown.map((row) => (
            <tr key={row.id} data-testid="aop-row">
              <td style={cell}>
                <span style={{ fontFamily: 'ui-monospace, monospace' }}>
                  {row.origin === 'user' || String(row.aop_id).startsWith('user:')
                    ? 'Authored here' : `AOP ${row.aop_id}`}
                </span>
                {' · '}{row.title || '(untitled)'}
                <div style={{ color: MUTED, fontSize: 11.5 }}>
                  version {row.version}
                </div>
              </td>
              <td style={cell}>
                <Chip
                  text={progressLabel(row)}
                  tone={row.n_kers && row.n_done >= row.n_kers ? 'done'
                    : row.n_done ? 'part' : 'none'}
                />
              </td>
              <td style={cell}>
                {(() => {
                  const r = readinessState(row)
                  return (
                    <>
                      <Chip text={r.label} tone={r.tone} />
                      {r.blockers.length > 0 && (
                        <ul data-testid="aop-blockers" style={{ margin: '4px 0 0',
                          paddingLeft: 16, color: MUTED, fontSize: 12, lineHeight: 1.45 }}>
                          {r.blockers.map((b) => <li key={b}>{b}</li>)}
                        </ul>
                      )}
                    </>
                  )
                })()}
              </td>
              <td style={{ ...cell, color: MUTED, fontSize: 12, whiteSpace: 'nowrap' }}>
                {(row.created_at ?? '').slice(0, 10)}
              </td>
              <td style={cell}>
                <a
                  href={hashFor('aop', [row.id])}
                  onClick={() => onOpen?.(row.id)}
                  style={{ fontSize: 12.5, color: '#3f464c', fontWeight: 600 }}
                >Open</a>
              </td>
            </tr>
          ))}
          {shown.length === 0 && (
            <tr><td style={{ ...cell, color: MUTED }} colSpan={5}>
              {all.length === 0
                ? 'No AOP has been assembled in a project you can open. Use \u201CAssemble an AOP\u201D inside a project; it will appear here with its progress and export readiness.'
                : 'No AOP matches this filter.'}
            </td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
