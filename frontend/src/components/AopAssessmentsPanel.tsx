/**
 * The console's "AOP" tab (NU-06; renamed and reworked 2026-12-17).
 *
 * It lists the assembled AOPs of the projects the reader belongs to (an
 * administrator reads every project's), in the same visual language as the KER
 * tab: a heading, a filter, a dark-headed table and the project each row sits
 * in. Open enters the AOP workspace of that project. It used to change the
 * address only, and the console, which owns the screen while the view is
 * "console", ignored the change, so the button appeared to do nothing.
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
  /** The project that holds this AOP; the workspace opens inside it. */
  project_id?: string
  project_name?: string
}

type SortKey = 'title' | 'progress' | 'created_at'

const INK = '#1f2328'
const MUTED = '#6b7178'

const cell: React.CSSProperties = {
  padding: '9px 11px', borderBottom: '1px solid #f6f7f4', fontSize: 13,
  color: '#3f464c', verticalAlign: 'top',
}

// The console's own table head (dark bar, white capitals), as in the KER tab.
const head: React.CSSProperties = {
  padding: '8px 11px', borderBottom: '2px solid #d7d9d3', textAlign: 'left',
  background: '#3f464c', fontSize: 12, fontWeight: 700, color: '#ffffff',
  textTransform: 'uppercase', letterSpacing: '0.05em',
}

const sortButton: React.CSSProperties = {
  font: 'inherit', fontWeight: 700, color: '#ffffff', background: 'none',
  border: 'none', padding: '2px 0', cursor: 'pointer', minHeight: 24,
  textTransform: 'inherit', letterSpacing: 'inherit',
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

export default function AopAssessmentsPanel({ rows, onOpen, isAdmin = false }: {
  /** Supplied by a caller that already has them; otherwise fetched here. */
  rows?: AopRow[]
  /** Open this AOP in its project's workspace. */
  onOpen?: (row: AopRow) => void
  isAdmin?: boolean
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
      ? all.filter((r) => `${r.title} ${r.aop_id} ${r.id} ${r.project_name ?? ''}`.toLowerCase()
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
      <div style={{ marginBottom: 18 }}>
        <h2 style={{ fontSize: 21, margin: '0 0 4px', color: INK,
                     letterSpacing: '-0.015em' }}>Adverse Outcome Pathways</h2>
        <p style={{ fontSize: 13, color: MUTED, margin: 0, lineHeight: 1.6 }}>
          {isAdmin ? 'Every AOP assembled in any project.'
                   : 'Every AOP assembled in a project you belong to.'}{' '}
          The Export column says whether the AOP can be exported yet and, if not,
          what is missing.
        </p>
      </div>
      <div style={{ display: 'flex', gap: 10, alignItems: 'center',
        marginBottom: 12, flexWrap: 'wrap' }}>
        <input
          aria-label="Filter AOPs"
          placeholder="Filter by title, AOP number or project"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          style={{ padding: '8px 10px', border: '1px solid #c9ccc6', background: 'white',
            borderRadius: 8, fontSize: 13, minWidth: 280, boxSizing: 'border-box' }}
        />
        <span style={{ fontSize: 12.5, color: MUTED }} data-testid="aop-row-count">
          {shown.length} of {all.length} shown
        </span>
      </div>

      <div style={{ overflowX: 'auto', background: 'white', border: '1px solid #e4e5e0',
                    borderRadius: 12 }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 760 }}>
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
            <th style={head}>Project</th>
            <th style={head}
                aria-sort={sort === 'created_at' ? 'descending' : 'none'}>
              <button type="button" style={sortButton} onClick={() => setSort('created_at')}>
                Started{sort === 'created_at' ? ' \u25BC' : ''}
              </button>
            </th>
            <th style={{ ...head, cursor: 'default' }}>
              <span style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden',
                             clip: 'rect(0 0 0 0)' }}>Actions</span>
            </th>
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
                <div style={{ color: MUTED, fontSize: 12 }}>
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
              <td style={cell}>{row.project_name || '-'}</td>
              <td style={{ ...cell, color: MUTED, fontSize: 12, whiteSpace: 'nowrap' }}>
                {(row.created_at ?? '').slice(0, 10)}
              </td>
              <td style={cell}>
                <a
                  href={hashFor('aop', [row.id])}
                  aria-label={`Open the AOP ${row.title || row.aop_id}`}
                  onClick={(e) => { if (onOpen) { e.preventDefault(); onOpen(row) } }}
                  style={{ fontSize: 12.5, padding: '5px 11px', borderRadius: 7,
                    background: '#3f464c', color: 'white', fontWeight: 600,
                    textDecoration: 'none', display: 'inline-block' }}
                >Open</a>
              </td>
            </tr>
          ))}
          {shown.length === 0 && (
            <tr><td style={{ ...cell, color: MUTED }} colSpan={6}>
              {all.length === 0
                ? 'No AOP has been assembled in a project you can open. Use \u201CAssemble an AOP\u201D inside a project; it will appear here with its progress and export readiness.'
                : 'No AOP matches this filter.'}
            </td></tr>
          )}
        </tbody>
      </table>
      </div>
    </div>
  )
}
