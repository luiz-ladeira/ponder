/**
 * The list the KE and AOP tabs share, laid out as the KER tab is.
 *
 * A heading and a count, a search box with a Cards / Table switch, an "Order by"
 * bar, one collapsible card per item with its versions folded inside, and a
 * sortable table with one row per version. Each version row carries the shared
 * row actions (ItemActions). Loading, error and empty states are the caller's
 * to word, drawn here in one place.
 *
 * A search opens the cards that matched, as the KER tab does; clearing it folds
 * them again. Sorting only reorders the rows already loaded.
 */
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { useStoredState } from '../useStoredState'
import ItemActions, { type ItemActionsProps } from './ItemActions'
import { useNarrow } from './DatabasePanel'

const INK = '#1f2328'
const MUTED = '#6b7178'

export interface ListVersion {
  key: string
  /** 'v2'. */
  version: string
  /** The citable code of this version, if it has one. */
  code: string
  /** Chips that state the status in words. */
  chips: ReactNode
  /** The same status as plain text, for sorting. */
  statusText: string
  detail: string
  /** ISO date, '' when unknown. */
  date: string
  actions: ItemActionsProps
}

export interface ListGroup {
  key: string
  /** 'AOP 42' or 'KE 398'. */
  heading: string
  title: string
  /** Numeric part, for the "by number" order. */
  number: number
  project: string
  /** Newest first. */
  versions: ListVersion[]
  /** Extra text a search should reach. */
  search: string
  /** Shown on the collapsed card, beside the heading. */
  headerNote?: ReactNode
}

/** Date and time, as the KER card shows them; an unreadable date shows as it came. */
function fmtDate(iso: string): string {
  const t = new Date(iso)
  return iso && !Number.isNaN(t.getTime()) ? t.toLocaleString() : iso
}

const th: React.CSSProperties = {
  padding: '8px 11px', borderBottom: '2px solid #d7d9d3', textAlign: 'left',
  background: '#3f464c', fontSize: 12, fontWeight: 700, color: '#ffffff',
  textTransform: 'uppercase', letterSpacing: '0.05em', whiteSpace: 'nowrap',
}
const td: React.CSSProperties = {
  padding: '9px 11px', borderBottom: '1px solid #f6f7f4', fontSize: 13,
  color: '#3f464c', verticalAlign: 'top',
}
const sortBtn: React.CSSProperties = {
  font: 'inherit', fontWeight: 700, color: '#ffffff', background: 'none', border: 'none',
  padding: '2px 0', cursor: 'pointer', minHeight: 24, textTransform: 'inherit',
  letterSpacing: 'inherit',
}

type Col = 'code' | 'item' | 'project' | 'version' | 'status' | 'detail' | 'date'
const COLS: { key: Col; label: string }[] = [
  { key: 'code', label: 'Code' }, { key: 'item', label: 'Item' },
  { key: 'project', label: 'Project' }, { key: 'version', label: 'Version' },
  { key: 'status', label: 'Status' }, { key: 'detail', label: 'Detail' },
  { key: 'date', label: 'Date' },
]

export default function ItemList({ title, intro, noun, numberLabel, groups, loading, error,
  emptyText, filterLabel, countTestId, rowTestId, placeholder, storeKey, action }: {
  title: string
  /** A button placed after the title, on the same line. */
  action?: ReactNode
  intro: ReactNode
  /** 'AOP' or 'key event', for messages. */
  noun: string
  /** Label of the by-number order, e.g. 'AOP number'. */
  numberLabel: string
  groups: ListGroup[] | null
  loading?: boolean
  error?: string
  emptyText: string
  filterLabel: string
  countTestId: string
  rowTestId: string
  placeholder: string
  /** Remember the search and sort under this name, so Back from an item finds them again. */
  storeKey?: string
}) {
  const narrow = useNarrow()
  const store = (name: string) => (storeKey ? `${storeKey}.${name}` : null)
  const [search, setSearch] = useStoredState(store('search'), '')
  const [view, setView] = useStoredState<'cards' | 'table'>(store('view'), 'cards')
  const [cardSort, setCardSort] = useStoredState<'recent' | 'number'>(store('cardSort'), 'recent')
  const [asc, setAsc] = useStoredState(store('asc'), false)
  const [col, setCol] = useStoredState<Col | null>(store('col'), null)
  const [colAsc, setColAsc] = useStoredState(store('colAsc'), true)
  const [expanded, setExpanded] = useState<Set<string>>(new Set())

  const all = groups ?? []
  const nVersions = all.reduce((n, g) => n + g.versions.length, 0)
  const shown = useMemo(() => {
    const terms = search.trim().toLowerCase().split(/\s+/).filter(Boolean)
    return all.filter((g) => {
      const hay = `${g.heading} ${g.title} ${g.project} ${g.search} `
        + g.versions.map((v) => `${v.code} ${v.version} ${v.statusText} ${v.detail}`).join(' ')
      return terms.every((t) => hay.toLowerCase().includes(t))
    })
  }, [all, search])

  useEffect(() => {
    setExpanded(search.trim() ? new Set(shown.map((g) => g.key)) : new Set())
  }, [search, groups])  // eslint-disable-line react-hooks/exhaustive-deps

  const latest = (g: ListGroup) => g.versions[0]?.date ?? ''
  const ordered = useMemo(() => [...shown].sort((a, b) => {
    const cmp = cardSort === 'number' ? a.number - b.number : latest(a).localeCompare(latest(b))
    return asc ? cmp : -cmp
  }), [shown, cardSort, asc])

  const rows = useMemo(() => {
    const flat = shown.flatMap((g) => g.versions.map((v) => ({ g, v })))
    if (!col) return flat
    const val = ({ g, v }: { g: ListGroup; v: ListVersion }) => ({
      code: v.code, item: `${g.heading} ${g.title}`, project: g.project, version: v.version,
      status: v.statusText, detail: v.detail, date: v.date,
    }[col].toLowerCase())
    return flat.sort((x, y) => {
      const cmp = val(x).localeCompare(val(y), undefined, { numeric: true })
      return colAsc ? cmp : -cmp
    })
  }, [shown, col, colAsc])

  const toggle = (key: string) => setExpanded((prev) => {
    const next = new Set(prev)
    if (next.has(key)) next.delete(key); else next.add(key)
    return next
  })

  const seg = (on: boolean): React.CSSProperties => ({
    fontSize: 12, padding: '7px 12px', border: 'none', cursor: 'pointer',
    background: on ? '#f0f1ee' : 'white', color: on ? INK : '#4b5157', fontWeight: on ? 600 : 400,
  })

  return (
    <div>
      <div style={{ marginBottom: 18 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap',
                      margin: '0 0 4px' }}>
          <h2 style={{ fontSize: 21, margin: 0, color: INK, letterSpacing: '-0.015em' }}>
            {title}</h2>
          {action}
        </div>
        {groups !== null && (
          <p style={{ fontSize: 13, color: MUTED, margin: '0 0 4px' }} data-testid={countTestId}>
            {nVersions} assessment{nVersions === 1 ? '' : 's'} in {all.length} {noun}
            {all.length === 1 ? '' : 's'}.
            {search.trim() && ` ${shown.length} of ${all.length} shown.`}
          </p>
        )}
        <p style={{ fontSize: 13, color: MUTED, margin: 0, lineHeight: 1.6 }}>{intro}</p>
      </div>
      {error && <p role="alert" style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>}
      {loading && !error && <p style={{ color: MUTED, fontSize: 13 }}>Loading {noun}s…</p>}
      {groups !== null && (
        <>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12, alignItems: 'center',
                        flexWrap: 'wrap' }}>
            <input aria-label={filterLabel} placeholder={placeholder} value={search}
                   onChange={(e) => setSearch(e.target.value)}
                   style={{ flex: '1 1 220px', minWidth: 0, padding: '8px 12px', borderRadius: 6,
                            border: '1px solid #c9ccc6', fontSize: 13 }} />
            {search && (
              <button onClick={() => setSearch('')}
                      style={{ fontSize: 12, padding: '7px 12px', borderRadius: 6,
                               border: '1px solid #c9ccc6', background: 'white',
                               color: '#4b5157', cursor: 'pointer' }}>Clear</button>
            )}
            <div style={{ display: 'flex', flexShrink: 0, border: '1px solid #c9ccc6',
                          borderRadius: 6, overflow: 'hidden' }}>
              <button onClick={() => setView('cards')} style={seg(view === 'cards')}
                      title="One card per item, versions folded inside">Cards</button>
              <button onClick={() => setView('table')} style={seg(view === 'table')}
                      title="One row per version, sortable by any column">Table</button>
            </div>
          </div>

          {view === 'cards' && ordered.length > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12,
                          flexWrap: 'wrap' }}>
              <span style={{ fontSize: 11.5, color: MUTED }}>Order by</span>
              <div style={{ display: 'inline-flex', border: '1px solid #c9ccc6', borderRadius: 6,
                            overflow: 'hidden' }}>
                {([['recent', 'Last evaluated'], ['number', numberLabel]] as const).map(([k, l]) => (
                  <button key={k} style={{ ...seg(cardSort === k), fontSize: 11.5, padding: '5px 11px' }}
                          onClick={() => { if (cardSort !== k) { setCardSort(k); setAsc(k === 'number') } }}>
                    {l}</button>
                ))}
              </div>
              <button onClick={() => setAsc((v) => !v)} title="Reverse the order"
                      style={{ fontSize: 11.5, padding: '5px 11px', borderRadius: 6,
                               border: '1px solid #c9ccc6', background: 'white',
                               color: '#4b5157', cursor: 'pointer' }}>
                {cardSort === 'number' ? (asc ? '▲ lowest first' : '▼ highest first')
                                       : (asc ? '▲ oldest first' : '▼ newest first')}
              </button>
            </div>
          )}

          {shown.length === 0 && (
            <p style={{ color: MUTED, fontSize: 13 }}>
              {all.length === 0 ? emptyText : `No ${noun} matches this filter.`}</p>
          )}

          {view === 'cards' && ordered.map((g) => {
            const isOpen = expanded.has(g.key)
            const top = g.versions[0]
            return (
              <div key={g.key} data-testid={rowTestId}
                   style={{ border: '1px solid #e4e5e0', borderRadius: 10, marginBottom: 12,
                            overflow: 'hidden' }}>
                <button onClick={() => toggle(g.key)} aria-expanded={isOpen}
                        title={isOpen ? 'Hide versions' : 'Show versions'}
                        style={{ width: '100%', textAlign: 'left', border: 'none', cursor: 'pointer',
                                 background: isOpen ? '#f6f7f4' : '#fcfcfb', padding: '10px 16px',
                                 display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap',
                                 borderBottom: isOpen ? '1px solid #e4e5e0' : 'none' }}>
                  <span style={{ fontSize: 11, color: MUTED, width: 10 }}>{isOpen ? '▾' : '▸'}</span>
                  <span style={{ fontWeight: 700, fontSize: 14 }}>{g.heading}</span>
                  <span style={{ fontSize: 12, color: MUTED }}>{g.title || '(untitled)'}</span>
                  {g.project && <span style={{ fontSize: 12, color: MUTED }}>{g.project}</span>}
                  <span style={{ fontSize: 12, color: MUTED, marginLeft: 'auto' }}>
                    {g.versions.length} version{g.versions.length === 1 ? '' : 's'}</span>
                  {top?.chips}
                  {g.headerNote}
                </button>
                {isOpen && g.versions.map((v) => (
                  <div key={v.key} style={{ display: 'flex', alignItems: 'center', gap: 10,
                        padding: narrow ? '10px 10px' : '10px 16px',
                        borderBottom: '1px solid #f6f7f4', flexWrap: 'wrap' }}>
                    <span style={{ fontSize: 13, color: '#4b5157', minWidth: 32 }}>{v.version}</span>
                    <span style={{ fontSize: 11.5, color: MUTED, minWidth: 104,
                                   fontFamily: 'ui-monospace, monospace' }}>{v.code || '-'}</span>
                    {v.chips}
                    <span style={{ fontSize: 12, color: MUTED }}>{v.detail}</span>
                    <span style={{ fontSize: 12, color: MUTED, marginLeft: 'auto' }}>
                      {fmtDate(v.date)}</span>
                    <ItemActions {...v.actions} />
                  </div>
                ))}
              </div>
            )
          })}

          {view === 'table' && rows.length > 0 && (
            <div style={{ overflowX: 'auto', background: 'white', border: '1px solid #e4e5e0',
                          borderRadius: 12 }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 960 }}>
                <thead><tr>
                  {COLS.map((c) => (
                    <th key={c.key} style={th} scope="col"
                        aria-sort={col === c.key ? (colAsc ? 'ascending' : 'descending') : 'none'}>
                      <button type="button" style={sortBtn}
                              onClick={() => col === c.key ? setColAsc((a) => !a)
                                : (setCol(c.key), setColAsc(true))}>
                        {c.label}{col === c.key ? (colAsc ? ' ▲' : ' ▼') : ''}</button>
                    </th>
                  ))}
                  <th style={th}><span style={{ position: 'absolute', width: 1, height: 1,
                    overflow: 'hidden', clip: 'rect(0 0 0 0)' }}>Actions</span></th>
                </tr></thead>
                <tbody>
                  {rows.map(({ g, v }) => (
                    <tr key={`${g.key}:${v.key}`} data-testid={rowTestId}>
                      <td style={{ ...td, fontFamily: 'ui-monospace, monospace' }}>{v.code || '-'}</td>
                      <td style={td}><strong>{g.heading}</strong> {g.title || '(untitled)'}</td>
                      <td style={td}>{g.project || '-'}</td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}>{v.version}</td>
                      <td style={td}>{v.chips}</td>
                      <td style={td}>{v.detail}</td>
                      <td style={{ ...td, whiteSpace: 'nowrap', color: MUTED }}>{fmtDate(v.date)}</td>
                      <td style={{ ...td, whiteSpace: 'nowrap' }}><ItemActions {...v.actions} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  )
}
