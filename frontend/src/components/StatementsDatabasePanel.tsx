import { useCallback, useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { paperUrl } from '../links'
import { RejectPicker, type VoteSummary } from './RejectReason'
import StatementCard, { DESIGN_PENDING, KeyedQuote, chipHint, designChips, stanceChip, type PaperRow } from './StatementCard'

interface BankStatement {
  statement_id: string
  evaluation_id: string
  ker_id: string
  upstream_title: string
  downstream_title: string
  consideration: string
  claim: string
  supports: boolean
  stance?: string | null
  counter_reason?: string | null
  study_type: string | null
  pmcid: string | null
  validation_status: string
  created_at: string
  /** Readable, reuse-stable statement code. Null on rows stored before the scheme. */
  public_id?: string | null
  pmid?: string | null
  /** One row per paper behind the statement, when the list sends it. */
  papers?: PaperRow[] | null
  n_papers?: number | null
  /** The vote tally; named voters see reasons only inside the originating project. */
  validation?: VoteSummary | null
  /** Every relationship this statement appears in, with the evaluation behind it. */
  appears_in_kers?: { ker_id: string; evaluation_id: string; version?: number | null }[] | null
  /** The verbatim passage the claim was cut from — the evidence itself. */
  quote?: string | null
  /** Where the key phrase sits in the quote (end exclusive). */
  key_start?: number | null
  key_end?: number | null
  /** JATS address of the passage. Machinery, not shown: it is not a section name. */
  section_xpath?: string | null
}

interface BankStats {
  total: number
  validated: number
  unvalidated: number
  rejected: number
  distinct_kers: number
}

/** The papers behind a statement: the list's `papers` array when it sends one,
 *  otherwise the one paper the row itself carries. */
function papersOf(r: BankStatement): PaperRow[] {
  if (r.papers?.length) return r.papers
  if (!r.pmcid && !r.quote) return []
  return [{ pmcid: r.pmcid || '', quote: r.quote || '', key_start: r.key_start, key_end: r.key_end }]
}

const sourceCount = (r: BankStatement) => r.n_papers ?? papersOf(r).length
const keysOf = (r: BankStatement) =>
  r.appears_in_kers && r.appears_in_kers.length > 0
    ? r.appears_in_kers
    : [{ ker_id: r.ker_id, evaluation_id: r.evaluation_id }]

const SHOW_FIRST = 3

/** Each paper's quotation followed at once by that paper's link, so a reader can
 *  tell which paper a quote came from. Long lists fold behind "show all n". */
function PaperQuotes({ r }: { r: BankStatement }) {
  const [all, setAll] = useState(false)
  const papers = papersOf(r)
  const shown = all ? papers : papers.slice(0, SHOW_FIRST)
  return (
    <>
      {shown.map((p, i) => (
        <div key={`${p.pmcid}-${i}`} data-testid="paper-quote">
          {p.quote && (
            <blockquote style={{
              margin: '4px 0 0', paddingLeft: 7, borderLeft: '3px solid #c9ccc6',
              color: '#4b5157', fontStyle: 'italic', fontSize: 11, lineHeight: 1.5,
            }}>
              “<KeyedQuote quote={p.quote} start={p.key_start} end={p.key_end} />”
            </blockquote>
          )}
          {p.pmcid && (
            <a href={p.url || paperUrl(p.pmcid, papers.length === 1 ? r.pmid : null)}
               target="_blank" rel="noreferrer"
               title={papers.length === 1 && r.pmid ? `PubMed ${r.pmid}` : 'Europe PMC article page'}
               style={{ color: '#3f464c', textDecoration: 'none', fontSize: 10.5 }}>{p.pmcid} ↗</a>
          )}
        </div>
      ))}
      {papers.length > SHOW_FIRST && (
        <button type="button" onClick={() => setAll((v) => !v)}
          style={{ marginTop: 4, fontSize: 11, color: '#3f464c', background: 'none', border: 'none',
            textDecoration: 'underline', cursor: 'pointer', padding: 0 }}>
          {all ? 'show fewer' : `show all ${papers.length}`}
        </button>
      )}
    </>
  )
}

interface Column {
  key: string
  label: string
  hint: string
  /** What the column sorts on. Numbers sort as numbers, text alphabetically. */
  sort: (r: BankStatement) => string | number
  render: (r: BankStatement) => React.ReactNode
  nowrap?: boolean
  minWidth?: number
}

const DASH = <span style={{ color: '#c9ccc6' }}>-</span>

/** One definition per column: its heading, the value it sorts on and its cell.
 *  The header and the body are both drawn from this list, so a column cannot be
 *  sortable in one place and not the other. */
const COLUMNS: Column[] = [
  {
    key: 'code', label: 'Code', hint: 'Sort by statement code', nowrap: true,
    sort: (r) => (r.public_id || '').toLowerCase(),
    render: (r) => <span style={{ fontFamily: 'ui-monospace, monospace' }}>{r.public_id || DASH}</span>,
  },
  {
    key: 'stance', label: 'Stance', hint: 'Sort supporting, then contradicting, then context', nowrap: true,
    // Supporting first when ascending: the order is by meaning, not alphabetical.
    sort: (r) => (r.stance === 'context' ? 2 : r.stance === 'contradicts' || !r.supports ? 1 : 0),
    render: (r) => <span style={{ color: stanceChip(r).color }}>{stanceChip(r).text}</span>,
  },
  {
    key: 'claim', label: 'Claim and quotations', hint: 'Sort by claim text', minWidth: 320,
    sort: (r) => (r.claim || '').toLowerCase(),
    render: (r) => <><div>{r.claim}</div><PaperQuotes r={r} /></>,
  },
  {
    key: 'sources', label: 'Sources', hint: 'Sort by the number of papers behind the statement', nowrap: true,
    sort: (r) => sourceCount(r),
    render: (r) => {
      const n = sourceCount(r)
      return n > 0 ? `${n} ${n === 1 ? 'paper' : 'papers'}` : DASH
    },
  },
  {
    key: 'design', label: 'Study design', hint: 'Sort by study design',
    sort: (r) => (r.study_type || '').toLowerCase(),
    render: (r) => {
      const chips = designChips(r.study_type)
      if (chips.length === 0) chips.push(DESIGN_PENDING)
      return (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 3 }}>
          {chips.map((c) => (
            <span key={c.text}
              title={chipHint(c)}
              style={{
                fontSize: 10.5, padding: '1px 7px', borderRadius: 10, fontWeight: 500,
                ...(c.waiting
                  ? { background: '#fbefd0', color: '#7a5a12', border: '1px solid #e8d49a' }
                  : { background: '#f0f1ee', color: '#1f2328' }),
              }}>{c.text}</span>
          ))}
        </div>
      )
    },
  },
  {
    key: 'kers', label: 'Relationships', hint: 'Sort by the lowest relationship number it appears in', nowrap: true,
    sort: (r) => Math.min(...keysOf(r).map((k) => Number(k.ker_id) || Infinity)),
    render: (r) => {
      const kers = keysOf(r)
      return (
        <>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
            {kers.map((k) => (
              <a key={k.evaluation_id} href={`/api/evaluation/${k.evaluation_id}/report.html`}
                target="_blank" rel="noreferrer" title={`Open the report for KER ${k.ker_id}`}
                style={{
                  fontSize: 10.5, fontWeight: 600, padding: '1px 8px', borderRadius: 10,
                  background: '#f0f1ee', border: '1px solid #d7d9d3', color: '#1f2328',
                  textDecoration: 'none', whiteSpace: 'nowrap',
                }}>KER {k.ker_id} ↗</a>
            ))}
          </div>
          {kers.length > 1 && (
            <div style={{ color: '#6b7178', fontSize: 10.5, marginTop: 2 }}>
              reused in {kers.length} relationships
            </div>
          )}
        </>
      )
    },
  },
  {
    key: 'status', label: 'Status', hint: 'Sort by validation status', nowrap: true,
    sort: (r) => (STATUS_STYLE[r.validation_status] || STATUS_STYLE.pending).label,
    render: (r) => {
      const st = STATUS_STYLE[r.validation_status] || STATUS_STYLE.pending
      return (
        <span style={{
          fontSize: 10.5, background: st.bg, color: st.color,
          padding: '1px 7px', borderRadius: 9, fontWeight: 600,
        }}>{st.label}</span>
      )
    },
  },
]

function compareValues(a: string | number, b: string | number): number {
  if (typeof a === 'number' && typeof b === 'number') return a === b ? 0 : a < b ? -1 : 1
  return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: 'base' })
}

const STATUS_STYLE: Record<string, { bg: string; color: string; label: string }> = {
  accepted: { bg: '#d9e8cf', color: '#35611f', label: 'validated' },
  pending: { bg: '#d9dbde', color: '#3f464c', label: 'unvalidated' },
  rejected: { bg: '#f3d0c3', color: '#8d3621', label: 'rejected' },
}

const FILTERS: { key: string; label: string; status?: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'accepted', label: 'Validated', status: 'accepted' },
  { key: 'pending', label: 'Unvalidated', status: 'pending' },
  { key: 'rejected', label: 'Rejected', status: 'rejected' },
]

export default function StatementsDatabasePanel({
  onClose,
  embedded = false,
  onOpenEvaluation,
}: {
  onClose: () => void
  /** Render as a full page inside the app shell instead of a modal overlay. */
  embedded?: boolean
  onOpenEvaluation?: (evalId: string) => void
}) {
  const [rows, setRows] = useState<BankStatement[]>([])
  const [stats, setStats] = useState<BankStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('all')
  const [showQuotes, setShowQuotes] = useState(() => localStorage.getItem('ponder.showQuotes') === '1')
  const toggleQuotes = (on: boolean) => { setShowQuotes(on); localStorage.setItem('ponder.showQuotes', on ? '1' : '0') }
  const [search, setSearch] = useState('')
  const [coding, setCoding] = useState(false)
  // The bank holds hundreds of statements; drawing them all made a page tens of
  // thousands of pixels tall. Rows are drawn in pages, and the page resets
  // whenever the filter or the search changes what is listed.
  const PAGE = 50
  const [shownCount, setShownCount] = useState(PAGE)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  // The statement whose rejection reason is being chosen.
  const [rejectingId, setRejectingId] = useState<string | null>(null)
  const rejectButton = (r: BankStatement, render: (onClick: () => void) => React.ReactNode) =>
    rejectingId === r.statement_id
      ? <RejectPicker
          onConfirm={(code) => { setRejectingId(null); validate(r.statement_id, 'rejected', code) }}
          onCancel={() => setRejectingId(null)} />
      : render(() => r.validation_status === 'rejected'
          ? validate(r.statement_id, 'pending') : setRejectingId(r.statement_id))
  // Cards read one statement at a time; the table compares many at a glance.
  const [view, setView] = useState<'cards' | 'table'>('cards')
  // Table sorting. Each column sorts on the value a reader would sort by, which
  // is not always the value displayed: the source column sorts by study design,
  // not by the arbitrary order of PMCIDs.
  const [sortKey, setSortKey] = useState<string | null>(null)
  const [sortAsc, setSortAsc] = useState(true)
  // What the box contains, and what has actually been queried. Typing updates the
  // first; the second follows a beat later, so a query is not issued per keystroke.
  const [query, setQuery] = useState('')
  useEffect(() => {
    const t = setTimeout(() => setQuery(search.trim()), 300)
    return () => clearTimeout(t)
  }, [search])

  // Responses can arrive out of order; only the newest one is allowed to land,
  // or a slow early request overwrites the results of a later, narrower one.
  const requestSeq = useRef(0)

  const load = useCallback(() => {
    const seq = ++requestSeq.current
    setLoading(true)
    setLoadError('')
    const f = FILTERS.find(x => x.key === filter)
    const params: Record<string, string> = {}
    if (f?.status) params.status = f.status
    if (query) params.search = query
    Promise.all([
      axios.get('/api/statements', { params }),
      axios.get('/api/statements/stats'),
    ])
      .then(([r, s]) => {
        if (seq !== requestSeq.current) return
        setRows(r.data)
        setStats(s.data)
      })
      .catch((e) => {
        if (seq === requestSeq.current) {
          setLoadError(e?.response?.data?.detail || e?.message || 'The statement bank could not be loaded.')
        }
      })
      .finally(() => {
        if (seq === requestSeq.current) setLoading(false)
      })
  }, [filter, query])

  useEffect(() => { load() }, [load])
  useEffect(() => { setShownCount(PAGE) }, [filter, query])

  // Rows predating the code scheme, among those currently listed.
  const uncoded = rows.filter((r) => !r.public_id).length
  // Codes issued before the prefix was capitalised read "ps…" instead of "PS…".
  const lowerPrefixed = rows.filter((r) => r.public_id && r.public_id.startsWith('ps')).length
  const needsCodeWork = uncoded > 0 || lowerPrefixed > 0

  // Sorting is applied to what is already loaded, so it never re-queries and
  // never changes which statements are shown.
  const sortCol = COLUMNS.find((c) => c.key === sortKey)
  const sortedRows = sortCol
    ? [...rows].sort((a, b) => {
        const cmp = compareValues(sortCol.sort(a), sortCol.sort(b))
        return sortAsc ? cmp : -cmp
      })
    : rows

  const toggleSort = (key: string) => {
    if (sortKey === key) { setSortAsc((v) => !v); return }
    setSortKey(key)
    setSortAsc(true)
  }

  // 'pending' withdraws an earlier decision: pressing the active button again
  // undoes it. A control that is already in the state you are asking for should
  // take you out of it, not sit inert.
  const validate = (id: string, action: 'accepted' | 'rejected' | 'pending', reasonCode?: string) => {
    axios.post(`/api/statements/${id}/validate`,
      action === 'rejected' ? { action, reason_code: reasonCode } : { action })
      .then(() => { setActionError(''); load() })
      .catch((e) => setActionError(
        `The change was not saved: ${e?.response?.data?.detail || e?.message || 'unknown error'}`))
  }

  return (
    <div style={embedded
      ? { height: '100%', overflowY: 'auto', padding: '1.5rem', background: 'white' }
      : {
        position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(0,0,0,0.5)',
        display: 'flex', alignItems: 'flex-start', justifyContent: 'center',
        padding: '2rem 1rem', overflowY: 'auto',
      }} onClick={embedded ? undefined : onClose}>
      <div style={embedded
        ? { width: '100%', position: 'relative' }
        : {
          background: 'white', borderRadius: 12, padding: '1.5rem',
          maxWidth: 900, width: '100%', position: 'relative',
          boxShadow: '0 25px 60px rgba(0,0,0,0.3)',
        }} onClick={e => e.stopPropagation()}>
        {!embedded && <button onClick={onClose} style={{
          position: 'absolute', top: 16, right: 16, background: '#f6f7f4', border: 'none',
          borderRadius: 6, padding: '4px 12px', cursor: 'pointer', fontSize: 13, color: '#4b5157',
        }}>✕ Close</button>}

        <h2 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: 4 }}>
          Evidence bank
        </h2>
        <p style={{ fontSize: 13, color: '#5a6168', marginBottom: 12 }}>
          Statements: the shared bank. Grounded statements reused across assessments by mechanism similarity (validated
          preferred). {stats && (
            <>
              <b>{stats.total}</b> stored · <b style={{ color: '#35611f' }}>{stats.validated}</b> validated
              {' · '}<b>{stats.unvalidated}</b> unvalidated · {stats.distinct_kers} relationship{stats.distinct_kers === 1 ? '' : 's'}.
            </>
          )}
        </p>

        {/* Statements stored before the code scheme existed carry no code. The
            backfill rewrites stored rows, so it is an explicit action rather than
            something that happens quietly when the database is opened. */}
        {needsCodeWork && (
          <div style={{
            fontSize: 12, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
            borderRadius: 8, padding: '9px 12px', marginBottom: 12, lineHeight: 1.6,
          }}>
            {uncoded > 0 && (
              <><strong>{uncoded}</strong> of the statements shown were stored before statement
              codes existed, so they have none. </>
            )}
            {lowerPrefixed > 0 && (
              <><strong>{lowerPrefixed}</strong> carry the old lower-case <code>ps</code> prefix
              and should read <code>PS</code>. </>
            )}
            Both are fixed by the same action. It rewrites stored rows — and moves the code
            allocator with them, so no code is ever issued twice — which is why it is deliberate
            rather than something that happens on its own.
            <div style={{ marginTop: 6 }}>
              <button
                onClick={() => {
                  setCoding(true)
                  axios.post('/api/statements/backfill-ids')
                    .then(() => load())
                    .finally(() => setCoding(false))
                }}
                disabled={coding}
                style={{
                  fontSize: 12, padding: '4px 11px', borderRadius: 6, cursor: coding ? 'default' : 'pointer',
                  background: coding ? '#f6f7f4' : '#3f464c', border: 'none',
                  color: coding ? '#9aa0a6' : 'white',
                }}
              >{coding ? 'Updating…' : (uncoded > 0 ? 'Assign and correct statement codes' : 'Correct statement codes')}</button>
            </div>
          </div>
        )}

        <div style={{ display: 'flex', gap: 6, marginBottom: 12, flexWrap: 'wrap' }}>
          {FILTERS.map(f => (
            <button key={f.key} onClick={() => setFilter(f.key)}
              style={{
                fontSize: 12, padding: '4px 12px', borderRadius: 16, cursor: 'pointer',
                border: '1px solid ' + (filter === f.key ? '#1f2328' : '#e4e5e0'),
                background: filter === f.key ? '#1f2328' : 'white',
                color: filter === f.key ? 'white' : '#4b5157',
              }}>{f.label}</button>
          ))}
          <label style={{ fontSize: 12, color: '#4b5157', display: 'flex', alignItems: 'center', gap: 4, marginLeft: 6 }}>
            <input type="checkbox" checked={showQuotes} onChange={e => toggleQuotes(e.target.checked)} />
            Show quotes
          </label>
        </div>

        <div style={{ display: 'flex', gap: 8, marginBottom: 16, alignItems: 'center' }}>
          <input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search claims, key events, statement code, PMCID or KER id…"
            style={{ flex: 1, padding: '8px 12px', borderRadius: 6, border: '1px solid #c9ccc6', fontSize: 13 }}
          />
          <div style={{ display: 'flex', flexShrink: 0, border: '1px solid #c9ccc6', borderRadius: 6, overflow: 'hidden' }}>
            {(['cards', 'table'] as const).map((v) => (
              <button
                key={v}
                onClick={() => setView(v)}
                title={v === 'cards'
                  ? 'One statement per card, with its full claim and quotation'
                  : 'One row per statement, for comparing many at once'}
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

        {loading && <p role="status" style={{ color: '#5a6168', fontSize: 13 }}>
          {rows.length > 0 ? 'Updating the list…' : 'Loading statements…'}</p>}
        {loadError && (
          <div role="alert" style={{ background: '#f3d0c3', border: '1px solid #e8b89a', color: '#8d3621',
            borderRadius: 8, padding: '9px 12px', fontSize: 13, marginBottom: 12 }}>
            {loadError}{' '}
            <button onClick={load} style={{ fontSize: 12, padding: '3px 10px', borderRadius: 5,
              border: '1px solid #e8b89a', background: 'white', color: '#8d3621', cursor: 'pointer' }}>Retry</button>
          </div>
        )}
        {actionError && (
          <div role="alert" style={{ background: '#f3d0c3', border: '1px solid #e8b89a', color: '#8d3621',
            borderRadius: 8, padding: '9px 12px', fontSize: 13, marginBottom: 12 }}>{actionError}</div>
        )}
        {!loading && !loadError && rows.length === 0 && (
          <p style={{ color: '#5a6168', fontSize: 13, lineHeight: 1.55 }}>
            {query
              ? <>Nothing matches “{query}”. The search covers claim text, key-event titles, the
                  statement code, the PMCID and the KER id.</>
              : 'No statements stored yet. Statements appear here after a relationship has been assessed.'}
          </p>
        )}

        {view === 'table' && rows.length > 0 && (
          <div style={{ overflowX: 'auto', marginBottom: 12, opacity: loading ? 0.5 : 1 }}>
            <table style={{ borderCollapse: 'collapse', width: '100%', minWidth: 940 }}>
              <thead>
                <tr>
                  {COLUMNS.map((col) => (
                    <th key={col.key} aria-sort={sortKey === col.key ? (sortAsc ? 'ascending' : 'descending') : 'none'}
                      style={{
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
                        <span aria-hidden="true" style={{ fontSize: 10, color: sortKey === col.key ? '#ffffff' : '#c9ccc6' }}>
                          {sortKey === col.key ? (sortAsc ? '▲' : '▼') : '▲▼'}
                        </span>
                      </button>
                    </th>
                  ))}
                  <th style={{
                    textAlign: 'left', padding: '6px 8px', background: '#3f464c',
                    borderBottom: '1px solid #e4e5e0', fontSize: 12, fontWeight: 600, color: '#e4e5e0',
                  }}>Review</th>
                </tr>
              </thead>
              <tbody>
                {sortedRows.slice(0, shownCount).map((r) => {
                  const td: React.CSSProperties = {
                    padding: '6px 8px', borderBottom: '1px solid #f6f7f4', fontSize: 12,
                    color: '#2b3136', verticalAlign: 'top',
                  }
                  return (
                    <tr key={r.statement_id} style={{ opacity: r.validation_status === 'rejected' ? 0.6 : 1 }}>
                      {COLUMNS.map((col) => (
                        <td key={col.key} style={{
                          ...td, ...(col.nowrap ? { whiteSpace: 'nowrap' } : {}),
                          ...(col.minWidth ? { minWidth: col.minWidth } : {}),
                        }}>{col.render(r)}</td>
                      ))}
                      <td style={{ ...td, whiteSpace: 'nowrap' }}>
                        <button onClick={() => validate(r.statement_id,
                            r.validation_status === 'accepted' ? 'pending' : 'accepted')}
                          title={r.validation_status === 'accepted'
                            ? 'Undo — return to not reviewed' : 'Accept this statement'}
                          style={{
                            fontSize: 11, padding: '2px 7px', borderRadius: 5, border: 'none',
                            marginRight: 4, cursor: 'pointer',
                            background: r.validation_status === 'accepted' ? '#35611f' : '#e4e5e0',
                            color: r.validation_status === 'accepted' ? 'white' : '#4b5157',
                          }}>✓</button>
                        {rejectButton(r, (onClick) => (
                          <button onClick={onClick}
                            title={r.validation_status === 'rejected'
                              ? 'Undo — return to not reviewed' : 'Reject this statement'}
                            style={{
                              fontSize: 11, padding: '2px 7px', borderRadius: 5, border: 'none',
                              cursor: 'pointer',
                              background: r.validation_status === 'rejected' ? '#8d3621' : '#e4e5e0',
                              color: r.validation_status === 'rejected' ? 'white' : '#4b5157',
                            }}>✗</button>
                        ))}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <p style={{ fontSize: 11, color: '#6b7178', marginTop: 6, lineHeight: 1.55 }}>
              Click any column heading to sort by it, and again to reverse. Sorting reorders only
              what is already listed; the filters and the search decide what that is.
            </p>
          </div>
        )}

        {view === 'cards' && rows.slice(0, shownCount).map(r => (
          <StatementCard
            key={r.statement_id}
            statement={{
              id: r.statement_id, public_id: r.public_id, claim: r.claim, status: r.validation_status,
              supports: r.supports, stance: r.stance, counter_reason: r.counter_reason,
              study_type: r.study_type || '', pmid: r.pmid, appears_in_kers: r.appears_in_kers,
              key_start: r.key_start, key_end: r.key_end, validation: r.validation,
              papers: r.papers, n_papers: r.n_papers,
              span: { pmcid: r.pmcid || '', verbatim_quote: r.quote || '', section_xpath: r.section_xpath },
            }}
            onValidate={validate}
            showQuote={showQuotes}
            sourceUrl={r.pmcid ? paperUrl(r.pmcid, r.pmid) : undefined}
            footer={
              <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginTop: 6 }}>
                <span style={{ fontSize: 11, color: '#6b7178' }}>
                  KER {r.ker_id}: {r.upstream_title} → {r.downstream_title}
                </span>
                {onOpenEvaluation && (
                  <button onClick={() => onOpenEvaluation(r.evaluation_id)}
                    style={{ fontSize: 12, padding: '2px 8px', borderRadius: 6, background: '#f6f7f4', color: '#4b5157', border: '1px solid #e4e5e0', cursor: 'pointer' }}>
                    Open source
                  </button>
                )}
              </div>
            }
          />
        ))}

        {rows.length > shownCount && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, margin: '12px 0' }}>
            <span style={{ fontSize: 12.5, color: '#5a6168' }} data-testid="statements-shown">
              Showing {shownCount} of {rows.length}
            </span>
            <button onClick={() => setShownCount((n) => n + PAGE)}
              style={{ fontSize: 12.5, padding: '5px 12px', borderRadius: 6, border: '1px solid #c9ccc6',
                background: 'white', color: '#3f464c', cursor: 'pointer' }}>
              Show {Math.min(PAGE, rows.length - shownCount)} more
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
