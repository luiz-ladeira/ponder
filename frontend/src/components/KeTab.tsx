/**
 * The console's KE tab: the key events that Ponder assessments cover.
 *
 * A reader sees the key events assessed in projects they belong to (a platform
 * administrator, every project). One row is one key event, with its latest
 * assessment. Opening a row shows the AOP-Wiki KE page's fields, in the
 * AOP-Wiki order (id, title, level of biological organisation, description,
 * how it is measured), but filled only with what Ponder holds:
 *
 * - the AOP-Wiki *structure* Ponder keeps: id, title, short name and level;
 * - the text Ponder's own assessment drafted from the literature, labelled with
 *   who wrote it. No AOP-Wiki free text is read or shown (structure-only rule,
 *   backend/sources/aopwiki/structure_only.py);
 * - how a key event is measured is a list of links into the Methods tab, never
 *   text.
 *
 * Rating words are written out ("High"), so no state is carried by colour.
 */
import axios from 'axios'
import { useEffect, useMemo, useState } from 'react'
import { apiError } from '../session'
import { aopWikiKeUrl } from '../links'
import { hashFor } from '../useHashRoute'

const INK = '#1f2328'
const MUTED = '#6b7178'

export interface KeRow {
  id: string
  ke_id: string
  version: number
  complete: boolean
  created_at?: string
  title?: string
  short_name?: string
  level?: string
  n_statements?: number
  ratings?: Record<string, string>
  failed_topics?: string[]
  projects?: { id: string; name: string }[]
}

interface KeDetail {
  id: string
  ke_id: string
  version: number
  complete: boolean
  incomplete_reason?: string
  fields: Record<string, { text: string; policy: string; label: string; author_kind: string }>
}

interface KeMethod { id: string; public_id: string; title: string; study_type?: string }

const cell: React.CSSProperties = {
  padding: '9px 11px', borderBottom: '1px solid #f6f7f4', fontSize: 13,
  color: '#3f464c', verticalAlign: 'top',
}
const head: React.CSSProperties = {
  padding: '8px 11px', borderBottom: '2px solid #d7d9d3', textAlign: 'left',
  background: '#3f464c', fontSize: 12, fontWeight: 700, color: '#ffffff',
  textTransform: 'uppercase', letterSpacing: '0.05em',
}
const openBtn: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: 'none',
  background: '#3f464c', color: 'white', fontWeight: 600, cursor: 'pointer',
}
const plainBtn: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
const card: React.CSSProperties = {
  background: 'white', border: '1px solid #e4e5e0', borderRadius: 12,
  padding: '16px 18px', marginBottom: 14,
}

function Chip({ text }: { text: string }) {
  return (
    <span style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 10,
      border: '1px solid #e3e5e0', background: '#f6f6f6', fontSize: 11.5, color: INK,
      whiteSpace: 'nowrap',
    }}>{text}</span>
  )
}

/** The latest assessment of each key event, newest key event run first. */
export function latestPerKe(rows: KeRow[]): KeRow[] {
  const best = new Map<string, KeRow>()
  for (const r of rows) {
    const have = best.get(r.ke_id)
    if (!have || r.version > have.version) best.set(r.ke_id, r)
  }
  return [...best.values()].sort((a, b) =>
    String(b.created_at ?? '').localeCompare(String(a.created_at ?? '')))
}

export function assessmentLabel(row: KeRow): string {
  if (row.complete) return 'complete'
  const failed = row.failed_topics?.length ?? 0
  return failed ? `partial, ${failed} topic${failed === 1 ? '' : 's'} failed` : 'partial'
}

export function ratingSummary(ratings: Record<string, string> | undefined): string {
  const counts: Record<string, number> = {}
  for (const v of Object.values(ratings ?? {})) counts[v] = (counts[v] || 0) + 1
  const parts = ['High', 'Moderate', 'Low'].filter((k) => counts[k])
    .map((k) => `${counts[k]} ${k.toLowerCase()}`)
  return parts.length ? parts.join(', ') : 'none rated'
}

export default function KeTab({ isAdmin = false, rows }: {
  isAdmin?: boolean
  /** Supplied by a caller that already has them; otherwise fetched here. */
  rows?: KeRow[]
}) {
  const [fetched, setFetched] = useState<KeRow[] | null>(rows ?? null)
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('')
  const [openId, setOpenId] = useState('')

  useEffect(() => {
    if (rows) { setFetched(rows); return }
    let live = true
    axios.get('/api/ke-evals')
      .then((r) => { if (live) setFetched(Array.isArray(r.data) ? r.data : []) })
      .catch((e) => { if (live) setError(apiError(e, 'The key events could not be loaded.')) })
    return () => { live = false }
  }, [rows])

  const all = useMemo(() => latestPerKe(fetched ?? []), [fetched])
  const shown = useMemo(() => {
    const needle = filter.trim().toLowerCase()
    if (!needle) return all
    return all.filter((r) => [r.ke_id, r.title, r.short_name, r.level,
      ...(r.projects ?? []).map((p) => p.name)].join(' ').toLowerCase().includes(needle))
  }, [all, filter])

  const open = all.find((r) => r.ke_id === openId)
  if (open) return <KeDetailView row={open} onBack={() => setOpenId('')} />

  return (
    <div>
      <div style={{ marginBottom: 18 }}>
        <h2 style={{ fontSize: 21, margin: '0 0 4px', color: INK,
                     letterSpacing: '-0.015em' }}>Key Events</h2>
        <p style={{ fontSize: 13, color: MUTED, margin: 0, lineHeight: 1.6 }}>
          {isAdmin ? 'Every key event assessed in any project.'
                   : 'Every key event assessed in a project you belong to.'}{' '}
          Each row is the key event&apos;s latest Ponder assessment.
        </p>
      </div>
      {error && <p role="alert" style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>}
      {fetched === null && !error && <p style={{ color: MUTED, fontSize: 13 }}>Loading key events…</p>}
      {fetched !== null && (
        <>
          <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginBottom: 12,
                        flexWrap: 'wrap' }}>
            <input aria-label="Filter key events"
                   placeholder="Filter by number, title, level or project"
                   value={filter} onChange={(e) => setFilter(e.target.value)}
                   style={{ padding: '8px 10px', border: '1px solid #c9ccc6', background: 'white',
                            borderRadius: 8, fontSize: 13, minWidth: 280, boxSizing: 'border-box' }} />
            <span style={{ fontSize: 12.5, color: MUTED }} data-testid="ke-row-count">
              {shown.length} of {all.length} shown
            </span>
          </div>
          <div style={{ overflowX: 'auto', background: 'white', border: '1px solid #e4e5e0',
                        borderRadius: 12 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 760 }}>
              <thead><tr>
                {['Key event', 'Level', 'Assessment', 'Ratings', 'Statements', 'Project']
                  .map((h) => <th key={h} scope="col" style={head}>{h}</th>)}
                <th scope="col" style={head}>
                  <span style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden',
                                 clip: 'rect(0 0 0 0)' }}>Actions</span>
                </th>
              </tr></thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.ke_id} data-testid="ke-row">
                    <td style={cell}>
                      <span style={{ fontFamily: 'ui-monospace, monospace' }}>KE {r.ke_id}</span>
                      {' · '}{r.title || '(untitled)'}
                      <div style={{ color: MUTED, fontSize: 12 }}>version {r.version}</div>
                    </td>
                    <td style={cell}>{r.level || '-'}</td>
                    <td style={cell}><Chip text={assessmentLabel(r)} /></td>
                    <td style={cell}>{ratingSummary(r.ratings)}</td>
                    <td style={cell}>{r.n_statements ?? 0}</td>
                    <td style={cell}>{(r.projects ?? []).map((p) => p.name).join(', ') || '-'}</td>
                    <td style={cell}>
                      <button type="button" style={openBtn}
                              aria-label={`Open key event ${r.ke_id}`}
                              onClick={() => setOpenId(r.ke_id)}>Open</button>
                    </td>
                  </tr>
                ))}
                {shown.length === 0 && (
                  <tr><td style={{ ...cell, color: MUTED }} colSpan={7}>
                    {all.length === 0
                      ? 'No key event has been assessed in a project you can open. A key event appears here once a project has assessed it.'
                      : 'No key event matches this filter.'}
                  </td></tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

function KeDetailView({ row, onBack }: { row: KeRow; onBack: () => void }) {
  const [detail, setDetail] = useState<KeDetail | null>(null)
  const [topics, setTopics] = useState<Record<string, string>>({})
  const [methods, setMethods] = useState<KeMethod[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let live = true
    axios.get(`/api/ke-eval/${encodeURIComponent(row.id)}`)
      .then((r) => { if (live) setDetail(r.data) })
      .catch((e) => { if (live) setError(apiError(e, 'This assessment could not be opened.')) })
    axios.get('/api/ke/topics')
      .then((r) => {
        if (live) setTopics(Object.fromEntries(
          (r.data?.topics ?? []).map((t: { key: string; label: string }) => [t.key, t.label])))
      }).catch(() => undefined)
    axios.get(`/api/catalogue/key-events/${encodeURIComponent(row.ke_id)}/methods`)
      .then((r) => { if (live) setMethods(r.data?.methods ?? []) })
      .catch(() => { if (live) setMethods([]) })
    return () => { live = false }
  }, [row.id, row.ke_id])

  const label = (k: string) => topics[k] || k.replace(/_/g, ' ')
  // Ponder's own text only. The how-it-is-measured field is drafted prose; the
  // catalogue links below carry that content, so it is not repeated here.
  const written = Object.entries(detail?.fields ?? {})
    .filter(([k, v]) => v.text && v.policy !== 'structured_lookup' && v.policy !== 'system'
      && k !== 'how_it_is_measured')
  const facts: [string, string][] = [
    ['Identifier', `KE ${row.ke_id}`],
    ['Title', row.title || ''],
    ['Short name', row.short_name || ''],
    ['Level of biological organisation', row.level || ''],
  ]
  const ratings = Object.entries(row.ratings ?? {})
  const wikiUrl = aopWikiKeUrl(row.ke_id)

  return (
    <div>
      <button type="button" style={plainBtn} onClick={onBack}>← All key events</button>
      <h2 style={{ fontSize: 21, margin: '14px 0 4px', color: INK, letterSpacing: '-0.015em' }}>
        {row.title || `KE ${row.ke_id}`}
      </h2>
      <p style={{ fontSize: 13, color: MUTED, margin: '0 0 16px', lineHeight: 1.6 }}>
        {wikiUrl ? (
          <a href={wikiUrl} target="_blank" rel="noopener noreferrer">KE {row.ke_id} on AOP-Wiki</a>
        ) : <span>KE {row.ke_id}</span>}
        {wikiUrl ? ' (opens in a new tab)' : ''}. Ponder keeps only the identifier, title and level from
        AOP-Wiki; the rest below is Ponder&apos;s own.
      </p>
      {error && <p role="alert" style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>}

      <section style={card} aria-label="Key event identity">
        <dl style={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '4px 14px',
                     fontSize: 13, margin: 0 }}>
          {facts.filter(([, v]) => v).map(([k, v]) => (
            <div key={k} style={{ display: 'contents' }}>
              <dt style={{ color: MUTED }}>{k}</dt><dd style={{ margin: 0 }}>{v}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section style={card} aria-label="Ponder assessment">
        <h3 style={{ fontSize: 15, margin: '0 0 8px', color: INK }}>Ponder assessment</h3>
        <p style={{ fontSize: 13, color: '#3f464c', margin: '0 0 8px' }}>
          Version {row.version}, <Chip text={assessmentLabel(row)} />
          {' '}{row.n_statements ?? 0} statement{row.n_statements === 1 ? '' : 's'}
          {(row.projects ?? []).length > 0 && <> · in {row.projects!.map((p) => p.name).join(', ')}</>}
        </p>
        {detail && !detail.complete && detail.incomplete_reason && (
          <p style={{ fontSize: 12.5, color: MUTED }}>Not complete: {detail.incomplete_reason}</p>
        )}
        {ratings.length === 0 ? (
          <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>No topic has been rated yet.</p>
        ) : (
          <table style={{ borderCollapse: 'collapse', fontSize: 13 }}>
            <tbody>
              {ratings.map(([k, v]) => (
                <tr key={k}>
                  <td style={{ padding: '3px 18px 3px 0', color: MUTED }}>{label(k)}</td>
                  <td style={{ padding: '3px 0', fontWeight: 600 }}>{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {written.length > 0 && (
        <section style={card} aria-label="Fields written by Ponder">
          <h3 style={{ fontSize: 15, margin: '0 0 8px', color: INK }}>Written by Ponder</h3>
          {written.map(([k, v]) => (
            <div key={k} style={{ marginBottom: 12 }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: MUTED, textTransform: 'uppercase',
                            letterSpacing: '0.05em' }}>{label(k)}</div>
              <p style={{ fontSize: 13.5, lineHeight: 1.6, margin: '3px 0' }}>{v.text}</p>
              <div style={{ fontSize: 12, color: MUTED }}>{v.label}</div>
            </div>
          ))}
        </section>
      )}

      <section style={card} aria-label="How the key event is measured">
        <h3 style={{ fontSize: 15, margin: '0 0 8px', color: INK }}>How it is measured</h3>
        {methods === null ? (
          <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>Loading…</p>
        ) : methods.length === 0 ? (
          <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>
            No method in the catalogue is linked to this key event yet.
          </p>
        ) : (
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13.5, lineHeight: 1.7 }}>
            {methods.map((m) => (
              <li key={m.id}>
                <a href={hashFor('console', ['methods', m.public_id])}>{m.title}</a>
                {' '}<code style={{ fontSize: 12 }}>{m.public_id}</code>
                {m.study_type ? <span style={{ color: MUTED }}> · {m.study_type}</span> : null}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
