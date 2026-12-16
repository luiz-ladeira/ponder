import { useEffect, useMemo, useState } from 'react'
import axios from 'axios'
import AdminEditModal, { ProjectChecklist } from './AdminEditModal'

/**
 * Narrow-viewport layout (P-20, CP-02).
 *
 * The console is styled inline, and an inline style cannot carry a media
 * query, so the one breakpoint lives here as a hook rather than in a
 * stylesheet. Below it the left rail becomes a strip of sections above the
 * content and every control row is allowed the full width. 720px is where the
 * 212px rail starts costing more than a quarter of the screen; a tablet in
 * portrait (768px) keeps the rail. Where `matchMedia` does not exist (a test
 * DOM) the wide layout is used, which is what the tests were written against.
 */
const NARROW_QUERY = '(max-width: 719px)'
export function useNarrow(): boolean {
  const read = () => typeof window !== 'undefined' && !!window.matchMedia
    && window.matchMedia(NARROW_QUERY).matches
  const [narrow, setNarrow] = useState(read)
  useEffect(() => {
    if (!window.matchMedia) return
    const mq = window.matchMedia(NARROW_QUERY)
    const on = () => setNarrow(mq.matches)
    on()
    mq.addEventListener?.('change', on)
    return () => mq.removeEventListener?.('change', on)
  }, [])
  return narrow
}

interface EvalSummary {
  id: string
  ker_id: string
  ker_aop_wiki_id: string
  /** Readable, derived code for this version (backend.store.evaluation_ids). */
  public_id?: string | null
  version: number
  created_at: string
  upstream_title: string
  upstream_aop_wiki_id: string | null
  downstream_title: string
  downstream_aop_wiki_id: string | null
  overall_woe: string
  ratings_stale?: boolean
  n_statements: number
}

const WOE_BG: Record<string, string> = {
  High: '#d9e8cf', Moderate: '#f8eabe', Low: '#f3d0c3', 'Not Specified': '#d9dbde',
}
const WOE_COLOR: Record<string, string> = {
  High: '#35611f', Moderate: '#7d5200', Low: '#8d3621', 'Not Specified': '#3f464c',
}

const WOE_RANK: Record<string, number> = { High: 3, Moderate: 2, Low: 1, 'Not Specified': 0 }

/** How the card list is ordered: by relationship number, or by when it was last run. */
type CardSort = 'recent' | 'ker'

/** Relationship number for ordering. Custom relationships have none, so they
 *  sort after every numbered one rather than silently landing at zero. */
function kerSortValue(kerId: string): number {
  const m = /\d+/.exec(kerId || '')
  return m ? Number(m[0]) : Number.MAX_SAFE_INTEGER
}

type SortKey =
  | 'public_id' | 'ker' | 'relationship' | 'version' | 'overall_woe' | 'n_statements' | 'created_at'

const SORT_COLUMNS: { key: SortKey; label: string; hint: string }[] = [
  { key: 'public_id',    label: 'Code',          hint: 'Sort by evaluation code' },
  { key: 'ker',          label: 'KER',           hint: 'Sort by relationship id' },
  { key: 'relationship', label: 'Key events',    hint: 'Sort by upstream key-event title' },
  { key: 'version',      label: 'Version',       hint: 'Sort by version number' },
  { key: 'overall_woe',  label: 'Weight of evidence', hint: 'Sort by overall weight of evidence' },
  { key: 'n_statements', label: 'Statements',    hint: 'Sort by number of grounded statements' },
  { key: 'created_at',   label: 'Run',           hint: 'Sort by when the evaluation was run' },
]

/** The value a column sorts on. Case-folded so sorting reads alphabetically. */
function sortValue(e: EvalSummary, key: SortKey): string {
  switch (key) {
    case 'public_id':    return (e.public_id || '').toLowerCase()
    case 'ker':          return (e.ker_aop_wiki_id || e.ker_id || '').toLowerCase()
    case 'relationship': return `${e.upstream_title} ${e.downstream_title}`.toLowerCase()
    // Numeric fields are padded so the alphabetical comparison orders them as numbers.
    case 'version':      return String(e.version).padStart(6, '0')
    // By strength, not by spelling: alphabetically "Low" sorted between "High"
    // and "Moderate" (CK-04). Unknown values sort with Not Specified.
    case 'overall_woe':  return String(WOE_RANK[e.overall_woe] ?? 0)
    case 'n_statements': return String(e.n_statements).padStart(8, '0')
    case 'created_at':   return e.created_at || ''
  }
}

/**
 * Everything one evaluation can be found by, lower-cased in one string.
 *
 * The id is included both bare and with the `ker ` / `ke ` prefixes a reader
 * types, so "KER 31", "ker31" and "31" all reach the same card — the previous
 * search compared a lower-cased query against a raw id and matched titles only.
 */
function haystack(e: EvalSummary): string {
  const ker = e.ker_aop_wiki_id || e.ker_id || ''
  const parts = [
    ker, `ker ${ker}`, `ker${ker}`, e.ker_id || '', e.public_id || '',
    e.upstream_title, e.downstream_title, e.overall_woe,
    e.upstream_aop_wiki_id ? `ke ${e.upstream_aop_wiki_id} ke${e.upstream_aop_wiki_id}` : '',
    e.downstream_aop_wiki_id ? `ke ${e.downstream_aop_wiki_id} ke${e.downstream_aop_wiki_id}` : '',
    `v${e.version} version ${e.version}`,
    e.ratings_stale ? 'stale' : '',
    (() => { try { return new Date(e.created_at).toLocaleString() } catch { return '' } })(),
  ]
  return parts.join(' ').toLowerCase()
}

/** Every whitespace-separated term must appear, so two words narrow the list. */
function matches(e: EvalSummary, query: string): boolean {
  const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (terms.length === 0) return true
  const hay = haystack(e)
  return terms.every((t) => hay.includes(t))
}

export default function DatabasePanel({
  onClose,
  embedded = false,
  onOpen,
  admin = false,
  projects = [],
}: {
  onClose: () => void
  /** Render as a full page inside the app shell instead of a modal overlay. */
  embedded?: boolean
  onOpen: (evalId: string) => void
  /**
   * Administration controls: an Edit button on every row and card, opening a
   * dialog that reassigns the project or removes the assessment. Off by
   * default, so this is the same screen everywhere else in the app.
   */
  admin?: boolean
  projects?: { id: string; name: string }[]
}) {
  const narrow = useNarrow()
  const [evals, setEvals] = useState<EvalSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [view, setView] = useState<'cards' | 'table'>('cards')
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const [sortKey, setSortKey] = useState<SortKey | null>(null)
  const [sortAsc, setSortAsc] = useState(true)
  const [cardSort, setCardSort] = useState<CardSort>('recent')
  const [cardAsc, setCardAsc] = useState(false)
  const [editing, setEditing] = useState<EvalSummary | null>(null)
  // Card-level editing acts on every version of one relationship.
  const [editingKer, setEditingKer] = useState<string | null>(null)

  const reload = () =>
    axios.get('/api/evaluations').then(r => setEvals(r.data))

  useEffect(() => {
    axios.get('/api/evaluations').then(r => setEvals(r.data)).finally(() => setLoading(false))
  }, [])

  const filtered = useMemo(() => evals.filter(e => matches(e, search)), [evals, search])

  // Group by relationship, newest version first inside each group.
  const grouped = useMemo(() => {
    const acc: Record<string, EvalSummary[]> = {}
    for (const e of filtered) {
      const key = e.ker_aop_wiki_id || e.ker_id
      ;(acc[key] = acc[key] || []).push(e)
    }
    for (const list of Object.values(acc)) list.sort((a, b) => b.version - a.version)
    return acc
  }, [filtered])

  const groupedAll = useMemo(() => {
    const acc: Record<string, true> = {}
    for (const e of evals) acc[e.ker_aop_wiki_id || e.ker_id] = true
    return acc
  }, [evals])

  // Card order: either the relationship number, or the most recent run in the
  // group — the two ways a reader looks for a KER they have assessed before.
  const orderedGroups = useMemo(() => {
    const entries = Object.entries(grouped)
    entries.sort((a, b) => {
      let cmp: number
      if (cardSort === 'ker') {
        cmp = kerSortValue(a[0]) - kerSortValue(b[0])
        if (cmp === 0) cmp = a[0].localeCompare(b[0], undefined, { numeric: true })
      } else {
        const latest = (vs: EvalSummary[]) =>
          Math.max(...vs.map(v => new Date(v.created_at).getTime() || 0))
        cmp = latest(a[1]) - latest(b[1])
      }
      return cardAsc ? cmp : -cmp
    })
    return entries
  }, [grouped, cardSort, cardAsc])

  // A search is a request to see what matched, so the matching cards open; the
  // cards collapse again when the box is cleared.
  useEffect(() => {
    if (!search.trim()) { setExpanded(new Set()); return }
    setExpanded(new Set(filtered.map(e => e.ker_aop_wiki_id || e.ker_id)))
  }, [search, evals])

  const toggleCard = (kerId: string) => setExpanded(prev => {
    const next = new Set(prev)
    next.has(kerId) ? next.delete(kerId) : next.add(kerId)
    return next
  })

  // Sorting is applied to what is already loaded: it reorders rows, it never
  // changes which evaluations are shown.
  const sortedRows = useMemo(() => {
    if (!sortKey) return filtered
    return [...filtered].sort((a, b) => {
      const cmp = sortValue(a, sortKey).localeCompare(
        sortValue(b, sortKey), undefined, { numeric: true, sensitivity: 'base' },
      )
      return sortAsc ? cmp : -cmp
    })
  }, [filtered, sortKey, sortAsc])

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) { setSortAsc(v => !v); return }
    setSortKey(key)
    setSortAsc(true)
  }

  const actionLink = (e: EvalSummary, kerId: string) => (
    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
      {admin && (
        <button
          onClick={() => setEditing(e)}
          title="Change the project, or remove this assessment"
          style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'white', color: '#3f464c', border: '1px solid #c9ccc6', cursor: 'pointer' }}
        >
          Edit
        </button>
      )}
      <button
        onClick={() => onOpen(e.id)}
        title="Open this evaluation in the app"
        style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: '#1f2328', color: 'white', border: 'none', cursor: 'pointer' }}
      >
        Open
      </button>
      <a
        href={`/api/evaluation/${e.id}/report.html`}
        target="_blank"
        rel="noreferrer"
        title="Print-ready report (File → Print → Save as PDF)"
        style={BTN_LINK}
      >
        PDF
      </a>
      <a
        href={`/api/evaluation/${e.id}/report`}
        download={`KER-${kerId}-v${e.version}.txt`}
        title="Report as plain text"
        style={BTN_LINK}
      >
        TXT
      </a>
      <a
        href={`/api/evaluation/${e.id}/session-log`}
        download={`KER-${kerId}-v${e.version}-session-log.txt`}
        title="Session log: every step of the run, as plain text"
        style={BTN_LINK}
      >
        Log
      </a>
    </div>
  )

  return (
    <>
    {editingKer && (
      <KerEditModal
        kerId={editingKer}
        versions={(grouped[editingKer] || []).length}
        projects={projects}
        onClose={() => setEditingKer(null)}
        onChanged={async () => { setEditingKer(null); await reload() }}
      />
    )}
    {editing && (
      <AssessmentEditModal
        row={editing}
        projects={projects}
        onClose={() => setEditing(null)}
        onChanged={async () => { setEditing(null); await reload() }}
      />
    )}
    <div style={embedded
      ? { height: '100%', overflowY: 'auto', padding: narrow ? '0.75rem' : '1.5rem',
          background: 'white', boxSizing: 'border-box' }
      : {
        position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(0,0,0,0.5)',
        display: 'flex', alignItems: 'flex-start', justifyContent: 'center',
        padding: '2rem 1rem', overflowY: 'auto',
      }} onClick={embedded ? undefined : onClose}>
      <div style={embedded
        ? { width: '100%', position: 'relative' }
        : {
          background: 'white', borderRadius: 12, padding: '1.5rem',
          maxWidth: 1100, width: '100%', position: 'relative',
          boxShadow: '0 25px 60px rgba(0,0,0,0.3)',
        }} onClick={e => e.stopPropagation()}>
        {!embedded && <button onClick={onClose} style={{
          position: 'absolute', top: 16, right: 16,
          background: '#f6f7f4', border: 'none', borderRadius: 6,
          padding: '4px 12px', cursor: 'pointer', fontSize: 13, color: '#4b5157',
        }}>✕ Close</button>}

        <h2 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: 4 }}>PonderDB — Evaluated KERs</h2>
        <p style={{ fontSize: 13, color: '#6b7178', marginBottom: 12 }}>
          {evals.length} evaluation{evals.length !== 1 ? 's' : ''} in {Object.keys(groupedAll).length} relationship{Object.keys(groupedAll).length !== 1 ? 's' : ''}, stored locally in PonderDB.
          {search.trim() && ` ${filtered.length} match${filtered.length === 1 ? 'es' : ''} the search.`}
        </p>

        <div style={{ display: 'flex', gap: 8, marginBottom: 16, alignItems: 'center', flexWrap: 'wrap' }}>
          <input
            value={search}
            aria-label="Search the stored evaluations"
            onChange={e => setSearch(e.target.value)}
            placeholder="Search KER id, evaluation code, key-event id or title, weight of evidence…"
            style={{ flex: '1 1 220px', minWidth: 0, padding: '8px 12px', borderRadius: 6, border: '1px solid #c9ccc6', fontSize: 13 }}
          />
          {search && (
            <button
              onClick={() => setSearch('')}
              style={{ fontSize: 12, padding: '7px 12px', borderRadius: 6, border: '1px solid #c9ccc6', background: 'white', color: '#4b5157', cursor: 'pointer' }}
            >Clear</button>
          )}
          <div style={{ display: 'flex', flexShrink: 0, border: '1px solid #c9ccc6', borderRadius: 6, overflow: 'hidden' }}>
            {(['cards', 'table'] as const).map((v) => (
              <button
                key={v}
                onClick={() => setView(v)}
                title={v === 'cards'
                  ? 'One card per relationship, versions folded inside'
                  : 'One row per version, sortable by any column'}
                style={{
                  fontSize: 12, padding: '7px 12px', border: 'none', cursor: 'pointer',
                  background: view === v ? '#f0f1ee' : 'white',
                  color: view === v ? '#1f2328' : '#4b5157',
                  fontWeight: view === v ? 600 : 400,
                }}
              >{v === 'cards' ? 'Cards' : 'Table'}</button>
            ))}
          </div>
        </div>

        {!loading && view === 'cards' && orderedGroups.length > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
            <span style={{ fontSize: 11.5, color: '#6b7178' }}>Order by</span>
            <div style={{ display: 'inline-flex', border: '1px solid #c9ccc6', borderRadius: 6, overflow: 'hidden' }}>
              {([['recent', 'Last evaluated'], ['ker', 'KER number']] as const).map(([key, label]) => (
                <button
                  key={key}
                  onClick={() => {
                    // Each ordering keeps the direction a reader expects first:
                    // newest run at the top, lowest relationship number at the top.
                    if (cardSort !== key) { setCardSort(key); setCardAsc(key === 'ker') }
                  }}
                  style={{
                    fontSize: 11.5, padding: '5px 11px', border: 'none', cursor: 'pointer',
                    background: cardSort === key ? '#f0f1ee' : 'white',
                    color: cardSort === key ? '#1f2328' : '#4b5157',
                    fontWeight: cardSort === key ? 600 : 400,
                  }}
                >{label}</button>
              ))}
            </div>
            <button
              onClick={() => setCardAsc(v => !v)}
              title="Reverse the order"
              style={{
                fontSize: 11.5, padding: '5px 11px', borderRadius: 6, border: '1px solid #c9ccc6',
                background: 'white', color: '#4b5157', cursor: 'pointer',
              }}
            >
              {cardSort === 'ker'
                ? (cardAsc ? '▲ 31 → 3356' : '▼ 3356 → 31')
                : (cardAsc ? '▲ oldest first' : '▼ newest first')}
            </button>
          </div>
        )}

        {loading && <p style={{ color: '#6b7178', fontSize: 13 }}>Loading…</p>}

        {!loading && filtered.length === 0 && (
          <p style={{ color: '#6b7178', fontSize: 13 }}>
            {search.trim()
              ? <>Nothing matches “{search.trim()}”. The search covers the KER id, the evaluation
                  code, key-event ids and titles, the weight of evidence and the run date.</>
              : 'No evaluations found.'}
          </p>
        )}

        {/* Cards: one per relationship, versions revealed by clicking the header. */}
        {!loading && view === 'cards' && orderedGroups.map(([kerId, versions]) => {
          const latest = versions[0]
          const isOpen = expanded.has(kerId)
          return (
            <div key={kerId} style={{ border: '1px solid #e4e5e0', borderRadius: 10, marginBottom: 12, overflow: 'hidden' }}>
              <div style={{
                display: 'flex', alignItems: 'center',
                background: isOpen ? '#f6f7f4' : '#fcfcfb',
                borderBottom: isOpen ? '1px solid #e4e5e0' : 'none',
              }}>
              <button
                onClick={() => toggleCard(kerId)}
                aria-expanded={isOpen}
                title={isOpen ? 'Hide versions' : 'Show versions'}
                style={{
                  flex: 1, minWidth: 0, textAlign: 'left', background: 'transparent',
                  padding: '10px 16px', border: 'none', cursor: 'pointer',
                  display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap',
                }}
              >
                <span style={{ fontSize: 11, color: '#6b7178', width: 10, flexShrink: 0 }}>
                  {isOpen ? '▾' : '▸'}
                </span>
                <span style={{ fontWeight: 700, fontSize: 14 }}>KER {kerId}</span>
                <span style={{ fontSize: 12, color: '#6b7178' }}>
                  KE {latest.upstream_aop_wiki_id ?? '?'}: {latest.upstream_title}
                  {' → '}
                  KE {latest.downstream_aop_wiki_id ?? '?'}: {latest.downstream_title}
                </span>
                <span style={{ fontSize: 12, color: '#6b7178', marginLeft: 'auto' }}>
                  {versions.length} version{versions.length !== 1 ? 's' : ''}
                </span>
                <span style={{
                  background: WOE_BG[latest.overall_woe] || '#f6f7f4',
                  color: WOE_COLOR[latest.overall_woe] || '#4b5157',
                  padding: '2px 8px', borderRadius: 10, fontSize: 12, fontWeight: 600,
                }}>
                  latest: {latest.overall_woe}
                </span>
              </button>
              {admin && (
                <button
                  onClick={() => setEditingKer(kerId)}
                  title="Share every version of this relationship, or delete all of them"
                  style={{
                    margin: '0 12px 0 4px', fontSize: 12, padding: '4px 10px',
                    borderRadius: 6, background: 'white', color: '#3f464c',
                    border: '1px solid #c9ccc6', cursor: 'pointer', flexShrink: 0,
                  }}
                >
                  Edit all
                </button>
              )}
              </div>
              {isOpen && versions.map(e => (
                <div key={e.id} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: narrow ? '10px 10px' : '10px 16px', borderBottom: '1px solid #f6f7f4', flexWrap: 'wrap' }}>
                  <span style={{ fontSize: 13, color: '#4b5157', minWidth: 32 }}>v{e.version}</span>
                  <span
                    title="Evaluation code — this version's citable identity"
                    style={{ fontSize: 11.5, color: '#6b7178', fontFamily: 'ui-monospace, monospace', minWidth: 104 }}
                  >
                    {e.public_id || '—'}
                  </span>
                  <span style={{
                    background: WOE_BG[e.overall_woe] || '#f6f7f4',
                    color: WOE_COLOR[e.overall_woe] || '#4b5157',
                    padding: '2px 8px', borderRadius: 10, fontSize: 12, fontWeight: 600,
                  }}>
                    {e.overall_woe}
                  </span>
                  {e.ratings_stale && (
                    <span title="The ratings were made before the statements last changed; re-run to refresh them."
                          style={{ background: '#f8eabe', color: '#7d5200', padding: '2px 8px', borderRadius: 10, fontSize: 12, fontWeight: 600 }}>
                      ⚠ stale
                    </span>
                  )}
                  <span style={{ fontSize: 12, color: '#6b7178' }}>
                    {e.n_statements === 0 ? '0 statements' : `${e.n_statements} statements`}
                  </span>
                  <span style={{ fontSize: 12, color: '#6b7178', marginLeft: 'auto' }}>
                    {new Date(e.created_at).toLocaleString()}
                  </span>
                  {actionLink(e, kerId)}
                </div>
              ))}
            </div>
          )
        })}

        {/* Table: one row per version, every heading a sort button. */}
        {!loading && view === 'table' && filtered.length > 0 && (
          <div style={{ overflowX: 'auto', marginBottom: 12 }}>
            <table style={{ borderCollapse: 'collapse', width: '100%', minWidth: 960 }}>
              <thead>
                <tr>
                  {SORT_COLUMNS.map((col) => (
                    <th key={col.key} style={{
                      textAlign: 'left', padding: 0, background: '#3f464c',
                      borderBottom: '1px solid #d7d9d3', whiteSpace: 'nowrap',
                    }}>
                      <button
                        onClick={() => toggleSort(col.key)}
                        title={`${col.hint} (click again to reverse)`}
                        style={{
                          width: '100%', textAlign: 'left', padding: '6px 8px', border: 'none',
                          background: 'transparent', cursor: 'pointer', fontSize: 12,
                          fontWeight: 600, color: sortKey === col.key ? '#ffffff' : '#e4e5e0',
                          display: 'flex', alignItems: 'center', gap: 4,
                        }}
                      >
                        {col.label}
                        <span aria-hidden style={{ fontSize: 11, color: sortKey === col.key ? '#ffffff' : '#c9ccc6' }}>
                          {sortKey === col.key ? (sortAsc ? '▲' : '▼') : '▲▼'}
                        </span>
                      </button>
                    </th>
                  ))}
                  <th style={{
                    textAlign: 'left', padding: '6px 8px', background: '#3f464c',
                    borderBottom: '1px solid #e4e5e0',
                  }} />
                </tr>
              </thead>
              <tbody>
                {sortedRows.map((e) => {
                  const td: React.CSSProperties = {
                    padding: '6px 8px', borderBottom: '1px solid #f6f7f4', fontSize: 12,
                    color: '#2b3136', verticalAlign: 'middle',
                  }
                  const kerId = e.ker_aop_wiki_id || e.ker_id
                  return (
                    <tr key={e.id}>
                      <td style={{ ...td, whiteSpace: 'nowrap', fontFamily: 'ui-monospace, monospace' }}>
                        {e.public_id || <span style={{ color: '#6b7178' }}>—</span>}
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap', fontWeight: 600 }}>KER {kerId}</td>
                      <td style={td}>
                        KE {e.upstream_aop_wiki_id ?? '?'}: {e.upstream_title}
                        {' → '}
                        KE {e.downstream_aop_wiki_id ?? '?'}: {e.downstream_title}
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}>
                        v{e.version}
                        {e.ratings_stale && (
                          <span title="The ratings were made before the statements last changed; re-run to refresh them."
                                style={{ marginLeft: 6, background: '#f8eabe', color: '#7d5200', padding: '1px 6px', borderRadius: 8, fontSize: 12, fontWeight: 600 }}>
                            ⚠ stale
                          </span>
                        )}
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}>
                        <span style={{
                          background: WOE_BG[e.overall_woe] || '#f6f7f4',
                          color: WOE_COLOR[e.overall_woe] || '#4b5157',
                          padding: '2px 8px', borderRadius: 10, fontSize: 12, fontWeight: 600,
                        }}>
                          {e.overall_woe}
                        </span>
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}>{e.n_statements}</td>
                      <td style={{ ...td, whiteSpace: 'nowrap', color: '#6b7178' }}>
                        {new Date(e.created_at).toLocaleString()}
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}>{actionLink(e, kerId)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <p style={{ fontSize: 12, color: '#6b7178', marginTop: 8 }}>
              Click any column heading to sort by it, and again to reverse. Sorting reorders only
              what the search has already loaded.
            </p>
          </div>
        )}
      </div>
    </div>
    </>
  )
}

const BTN_LINK: React.CSSProperties = {
  fontSize: 12, padding: '4px 10px', borderRadius: 6, background: '#f6f7f4',
  color: '#4b5157', border: '1px solid #e4e5e0', textDecoration: 'none',
  whiteSpace: 'nowrap',
}


/** Reassign or remove one stored assessment. */
function AssessmentEditModal({ row, projects, onClose, onChanged }: {
  row: EvalSummary
  projects: { id: string; name: string }[]
  onClose: () => void
  onChanged: () => void
}) {
  const [chosen, setChosen] = useState<string[]>(
    (row as EvalSummary & { project_ids?: string[]; project_id?: string }).project_ids
    || [(row as EvalSummary & { project_id?: string }).project_id || ''].filter(Boolean))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const original = JSON.stringify(
    [...((row as EvalSummary & { project_ids?: string[]; project_id?: string }).project_ids
      || [(row as EvalSummary & { project_id?: string }).project_id || ''].filter(Boolean))].sort())

  async function run(fn: () => Promise<unknown>) {
    setSaving(true); setError('')
    try { await fn(); onChanged() }
    catch (e) {
      const d = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setError(d || 'The change was refused.')
      setSaving(false)
    }
  }

  return (
    <AdminEditModal
      title={`KER ${row.ker_aop_wiki_id || row.ker_id} · version ${row.version}`}
      subtitle={`${row.upstream_title} → ${row.downstream_title}`}
      error={error}
      saving={saving}
      dirty={JSON.stringify([...chosen].sort()) !== original}
      onCancel={onClose}
      onSave={() => {
        if (chosen.length === 0) {
          setError('An assessment must stay available in at least one project. '
                   + 'To remove it entirely, use Remove below.')
          return
        }
        run(() => axios.patch(`/api/admin/evaluations/${row.id}/project`,
                              { project_ids: chosen }))
      }}
      removeLabel="Remove this assessment"
      removeConsequence={
        'The assessment and its narrative are deleted and cannot be '
        + 'recovered. Its statements are NOT deleted: they stay in the '
        + 'statement bank, available to other assessments, and the accept '
        + 'and reject decisions recorded against them are kept.'}
      onRemove={() => run(() => axios.delete(`/api/admin/evaluations/${row.id}`))}
    >
      <div style={{ fontSize: 11, fontWeight: 700, color: '#6b7178',
                    letterSpacing: '0.05em', textTransform: 'uppercase',
                    marginBottom: 7 }}>
        Available in these projects
      </div>
      <ProjectChecklist
        options={projects.map((p) => ({ id: p.id, label: p.name }))}
        value={chosen}
        onToggle={(id) => setChosen((c) =>
          c.includes(id) ? c.filter((x) => x !== id) : [...c, id])}
        note={'Tick as many as apply. It stays ONE assessment seen from each '
            + 'project — the same statements and the same review history, not a copy.'}
      />
    </AdminEditModal>
  )
}

/** Act on every version of one relationship at once. */
function KerEditModal({ kerId, versions, projects, onClose, onChanged }: {
  kerId: string
  versions: number
  projects: { id: string; name: string }[]
  onClose: () => void
  onChanged: () => void
}) {
  const [chosen, setChosen] = useState<string[]>([])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function run(fn: () => Promise<unknown>) {
    setSaving(true); setError('')
    try { await fn(); onChanged() }
    catch (e) {
      const d = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setError(d || 'The change was refused.')
      setSaving(false)
    }
  }

  return (
    <AdminEditModal
      title={`KER ${kerId} — all ${versions} version${versions === 1 ? '' : 's'}`}
      subtitle={'What you choose here is applied to every version of this '
              + 'relationship, not just the most recent one.'}
      error={error}
      saving={saving}
      dirty={chosen.length > 0}
      onCancel={onClose}
      onSave={() => run(() => axios.patch(`/api/admin/kers/${kerId}/projects`,
                                          { project_ids: chosen }))}
      removeLabel={`Delete all ${versions} version${versions === 1 ? '' : 's'}`}
      removeConsequence={
        `Every version of KER ${kerId} is deleted and cannot be recovered. `
        + 'Their statements are NOT deleted: those stay in the statement bank '
        + 'with the accept and reject decisions recorded against them.'}
      onRemove={() => run(() => axios.delete(`/api/admin/kers/${kerId}`))}
    >
      <div style={{ fontSize: 11, fontWeight: 700, color: '#6b7178',
                    letterSpacing: '0.05em', textTransform: 'uppercase',
                    marginBottom: 7 }}>
        Make every version available in
      </div>
      <ProjectChecklist
        options={projects.map((p) => ({ id: p.id, label: p.name }))}
        value={chosen}
        onToggle={(id) => setChosen((c) =>
          c.includes(id) ? c.filter((x) => x !== id) : [...c, id])}
        note={'This REPLACES the current sharing of every version. Nothing is '
            + 'applied until you press Save, and an empty selection is refused.'}
      />
    </AdminEditModal>
  )
}
