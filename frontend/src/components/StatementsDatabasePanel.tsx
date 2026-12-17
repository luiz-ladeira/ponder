import { useCallback, useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { paperUrl } from '../links'
import { HeldBack, RejectPicker, type VoteSummary } from './RejectReason'
import { KeyedQuote, stanceChip } from './StatementCard'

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

type SortKey =
  | 'public_id' | 'supports' | 'claim' | 'study_type' | 'ker' | 'validation_status'

const SORT_COLUMNS: { key: SortKey; label: string; hint: string }[] = [
  { key: 'public_id',         label: 'Code',          hint: 'Sort by statement code' },
  { key: 'supports',          label: 'Stance',         hint: 'Sort supporting, then contradicting, then context' },
  { key: 'claim',             label: 'Claim and quotation', hint: 'Sort by claim text' },
  { key: 'study_type',        label: 'Source paper',  hint: 'Sort by study design, not by PMCID' },
  { key: 'ker',               label: 'Relationships', hint: 'Sort by the relationship it was grounded for' },
  { key: 'validation_status', label: 'Status',        hint: 'Sort by validation status' },
]

/** The value a column sorts on. Case-folded so sorting reads alphabetically. */
function sortValue(r: BankStatement, key: SortKey): string {
  switch (key) {
    case 'public_id':   return (r.public_id || '').toLowerCase()
    // Supporting first when ascending: the direction is binary, not alphabetical.
    case 'supports':    return r.stance === 'context' ? '2' : r.supports ? '0' : '1'
    case 'claim':       return (r.claim || '').toLowerCase()
    case 'study_type':  return (r.study_type || '').toLowerCase()
    case 'ker':         return (r.ker_id || '').padStart(8, '0')
    case 'validation_status': return (r.validation_status || '').toLowerCase()
    default:            return ''
  }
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
  const [sortKey, setSortKey] = useState<SortKey | null>(null)
  const [sortAsc, setSortAsc] = useState(true)
  // Cards in the expanded state show the paper link and the statement code.
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const toggleExpanded = (id: string) => setExpanded((prev) => {
    const next = new Set(prev)
    if (next.has(id)) next.delete(id); else next.add(id)
    return next
  })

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
  const sortedRows = sortKey
    ? [...rows].sort((a, b) => {
        const va = sortValue(a, sortKey)
        const vb = sortValue(b, sortKey)
        const cmp = va.localeCompare(vb, undefined, { numeric: true, sensitivity: 'base' })
        return sortAsc ? cmp : -cmp
      })
    : rows

  const toggleSort = (key: SortKey) => {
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
                        <span style={{ fontSize: 10, color: sortKey === col.key ? '#ffffff' : '#c9ccc6' }}>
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
                {sortedRows.slice(0, shownCount).map((r) => {
                  const st = STATUS_STYLE[r.validation_status] || STATUS_STYLE.pending
                  const td: React.CSSProperties = {
                    padding: '6px 8px', borderBottom: '1px solid #f6f7f4', fontSize: 12,
                    color: '#2b3136', verticalAlign: 'top',
                  }
                  const kers = r.appears_in_kers && r.appears_in_kers.length > 0
                    ? r.appears_in_kers
                    : [{ ker_id: r.ker_id, evaluation_id: r.evaluation_id }]
                  return (
                    <tr key={r.statement_id} style={{ opacity: r.validation_status === 'rejected' ? 0.6 : 1 }}>
                      <td style={{ ...td, whiteSpace: 'nowrap', fontFamily: 'ui-monospace, monospace' }}>
                        {r.public_id || <span style={{ color: '#c9ccc6' }}>—</span>}
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap', color: stanceChip(r).color }}>
                        {stanceChip(r).text}
                      </td>
                      <td style={{ ...td, minWidth: 320 }}>
                        <div>{r.claim}</div>
                        {r.quote && (
                          <blockquote style={{
                            margin: '4px 0 0', paddingLeft: 7, borderLeft: '3px solid #c9ccc6',
                            color: '#4b5157', fontStyle: 'italic', fontSize: 11, lineHeight: 1.5,
                          }}>
                            “<KeyedQuote quote={r.quote} start={r.key_start} end={r.key_end} />”
                          </blockquote>
                        )}
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}>
                        {r.pmcid
                          ? <a href={paperUrl(r.pmcid, r.pmid)} target="_blank" rel="noreferrer"
                               title={r.pmid ? `PubMed ${r.pmid}` : 'Europe PMC article page'}
                               style={{ color: '#3f464c', textDecoration: 'none' }}>{r.pmcid} ↗</a>
                          : '—'}
                        {r.study_type && (
                          <div style={{ color: '#6b7178', fontSize: 10.5 }}>{r.study_type}</div>
                        )}
                      </td>
                      <td style={{ ...td }}>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                          {kers.map((k) => (
                            <a
                              key={k.evaluation_id}
                              href={`/api/evaluation/${k.evaluation_id}/report.html`}
                              target="_blank"
                              rel="noreferrer"
                              title={`Open the report for KER ${k.ker_id}`}
                              style={{
                                fontSize: 10.5, fontWeight: 600, padding: '1px 8px', borderRadius: 10,
                                background: '#f0f1ee', border: '1px solid #d7d9d3', color: '#1f2328',
                                textDecoration: 'none', whiteSpace: 'nowrap',
                              }}
                            >KER {k.ker_id} ↗</a>
                          ))}
                        </div>
                        {kers.length > 1 && (
                          <div style={{ color: '#6b7178', fontSize: 10.5, marginTop: 2 }}>
                            reused in {kers.length} relationships
                          </div>
                        )}
                      </td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}>
                        <span style={{
                          fontSize: 10.5, background: st.bg, color: st.color,
                          padding: '1px 7px', borderRadius: 9, fontWeight: 600,
                        }}>{st.label}</span>
                      </td>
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

        {view === 'cards' && rows.slice(0, shownCount).map(r => {
          const st = STATUS_STYLE[r.validation_status] || STATUS_STYLE.pending
          return (
            <div key={r.statement_id} style={{
              border: '1px solid #e4e5e0', borderRadius: 8, padding: 12, marginBottom: 8,
              opacity: r.validation_status === 'rejected' ? 0.6 : 1,
            }}>
              <div style={{ display: 'flex', gap: 6, marginBottom: 4, flexWrap: 'wrap', alignItems: 'center' }}>
                <span style={{ fontSize: 11, background: st.bg, color: st.color, padding: '1px 8px', borderRadius: 10, fontWeight: 600 }}>
                  {st.label}
                </span>
                <span style={{ fontSize: 11, background: stanceChip(r).bg, color: stanceChip(r).color, padding: '1px 6px', borderRadius: 10 }}>
                  {stanceChip(r).text}
                </span>
                {r.study_type && (
                  <span style={{ fontSize: 11, background: '#f0f1ee', color: '#1f2328', padding: '1px 8px', borderRadius: 10 }}>
                    {r.study_type}
                  </span>
                )}
              </div>
              <p style={{ fontSize: 13, fontWeight: 500, marginBottom: 6 }}>{r.claim}</p>
              <HeldBack validation={r.validation} />
              {/* The quotation is the evidence; the claim is a reading of it. A
                  reviewer validating a statement has to see the passage. */}
              {r.quote && (
                <blockquote style={{
                  fontSize: 12, color: '#4b5157', borderLeft: '3px solid #c9ccc6',
                  paddingLeft: 8, margin: '0 0 6px', fontStyle: 'italic', lineHeight: 1.5,
                }}>
                  “<KeyedQuote quote={r.quote} start={r.key_start} end={r.key_end} />”
                </blockquote>
              )}
              <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
                <span style={{ fontSize: 11, color: '#9aa0a6' }}>
                  KER {r.ker_id}: {r.upstream_title} → {r.downstream_title}
                  {expanded.has(r.statement_id) && r.pmcid && (
                    <>
                      {' · '}
                      <a
                        href={paperUrl(r.pmcid, r.pmid)}
                        target="_blank"
                        rel="noreferrer"
                        title={r.pmid ? `PubMed ${r.pmid}` : 'Europe PMC article page (no PMID recorded)'}
                        style={{ color: '#3f464c', textDecoration: 'none' }}
                      >open in paper ↗</a>
                    </>
                  )}
                  {expanded.has(r.statement_id) && r.public_id && (
                    <>
                      {' · '}
                      <code
                        title="Statement code. Stable across reuse."
                        style={{ fontSize: 10.5, color: '#6b7178' }}
                      >{r.public_id}</code>
                      {' '}
                      <button
                        type="button"
                        onClick={() => { void navigator.clipboard?.writeText(r.public_id || '') }}
                        title="Copy the statement code"
                        style={{ fontSize: 10.5, color: '#3f464c', background: 'none', border: '1px solid #c9ccc6', borderRadius: 4, cursor: 'pointer', padding: '0 5px' }}
                      >copy</button>
                    </>
                  )}
                  {' · '}
                  <button
                    type="button"
                    onClick={() => toggleExpanded(r.statement_id)}
                    aria-expanded={expanded.has(r.statement_id)}
                    style={{ fontSize: 11, color: '#3f464c', background: 'none', border: 'none', cursor: 'pointer', textDecoration: 'underline', padding: 0 }}
                  >{expanded.has(r.statement_id) ? 'Hide details' : 'Details'}</button>
                </span>
                {(r.appears_in_kers || []).length > 0 && (
                  <span style={{ display: 'inline-flex', gap: 4, flexWrap: 'wrap', alignItems: 'center' }}>
                    {r.appears_in_kers!.map((k) => (
                      <a
                        key={k.evaluation_id}
                        href={`/api/evaluation/${k.evaluation_id}/report.html`}
                        target="_blank"
                        rel="noreferrer"
                        title={`Open the report for KER ${k.ker_id}`}
                        style={{
                          fontSize: 10.5, fontWeight: 600, padding: '1px 8px', borderRadius: 10,
                          background: '#f0f1ee', border: '1px solid #d7d9d3', color: '#1f2328',
                          textDecoration: 'none', whiteSpace: 'nowrap',
                        }}
                      >KER {k.ker_id} ↗</a>
                    ))}
                  </span>
                )}
                <div style={{ display: 'flex', gap: 6, marginLeft: 'auto' }}>
                  {onOpenEvaluation && (
                    <button onClick={() => onOpenEvaluation(r.evaluation_id)}
                      style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: '#f6f7f4', color: '#4b5157', border: '1px solid #e4e5e0', cursor: 'pointer' }}>
                      Open source
                    </button>
                  )}
                  <button onClick={() => validate(r.statement_id,
                      r.validation_status === 'accepted' ? 'pending' : 'accepted')}
                    title={r.validation_status === 'accepted'
                      ? 'Undo — return to not reviewed' : 'Accept this statement'}
                    style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, border: 'none', cursor: 'pointer', background: r.validation_status === 'accepted' ? '#35611f' : '#e4e5e0', color: r.validation_status === 'accepted' ? 'white' : '#4b5157' }}>
                    ✓ Validate
                  </button>
                  {rejectButton(r, (onClick) => (
                    <button onClick={onClick}
                      title={r.validation_status === 'rejected'
                        ? 'Undo — return to not reviewed' : 'Reject this statement'}
                      style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, border: 'none', cursor: 'pointer', background: r.validation_status === 'rejected' ? '#8d3621' : '#e4e5e0', color: r.validation_status === 'rejected' ? 'white' : '#4b5157' }}>
                      ✗ Reject
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )
        })}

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
