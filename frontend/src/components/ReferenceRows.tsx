/**
 * The list of supporting references an expert types in: one row per DOI or
 * PMID, each checked against Europe PMC as it is entered.
 *
 * The override dialog and the "add references" action of the Review strategy
 * tab both use it, so a reference is validated the same way in both. A
 * reference Europe PMC does not know is kept as entered, with a warning,
 * because a real paper can be missing from the index.
 */
import axios from 'axios'
import type { Dispatch, SetStateAction } from 'react'

export type RefType = 'doi' | 'pmid'
type CheckState = 'idle' | 'checking' | 'found' | 'not_found' | 'error'

export interface RefRow {
  key: number
  type: RefType
  value: string
  touched: boolean
  check: { state: CheckState; citation?: string }
}

let nextKey = 1
export const newRow = (): RefRow => ({ key: nextKey++, type: 'doi', value: '', touched: false, check: { state: 'idle' } })

const DOI_RE = /^10\.\d{4,9}\/\S+$/
const PMID_RE = /^\d{1,9}$/
const DOI_HINT = 'Enter a DOI such as 10.1000/xyz123'
const PMID_HINT = 'Enter a PMID, digits only'
export const NO_REFERENCE = 'Add at least one reference'

/** The identifier without whitespace and, for a DOI, without a https://doi.org/ prefix. */
export function cleanValue(type: RefType, value: string): string {
  const v = value.trim()
  return type === 'doi' ? v.replace(/^https?:\/\/(dx\.)?doi\.org\//i, '') : v
}

const sameRef = (a: RefRow, b: RefRow) =>
  a.type === b.type && cleanValue(a.type, a.value).toLowerCase() === cleanValue(b.type, b.value).toLowerCase()

/** What is wrong with a row, in words; an empty string when it is acceptable. */
export function rowProblem(row: RefRow, rows: RefRow[]): string {
  const v = cleanValue(row.type, row.value)
  if (!(row.type === 'doi' ? DOI_RE : PMID_RE).test(v)) return row.type === 'doi' ? DOI_HINT : PMID_HINT
  if (rows.some((o) => o.key !== row.key && o.key < row.key && sameRef(o, row))) return 'This reference is already listed'
  return ''
}

/** True when there is at least one row, every row is valid and none is still being checked. */
export function rowsReady(rows: RefRow[]): boolean {
  return rows.length > 0 && rows.every((r) => !rowProblem(r, rows) && r.check.state !== 'checking')
}

/** The shape the server takes: [{type, value}]. */
export const rowsToReferences = (rows: RefRow[]) =>
  rows.map((r) => ({ type: r.type, value: cleanValue(r.type, r.value) }))

async function checkReference(type: RefType, value: string): Promise<RefRow['check']> {
  try {
    const { data } = await axios.post('/api/evaluation/override/check-reference', { type, value })
    if (data?.status === 'found') return { state: 'found', citation: data.citation }
    if (data?.status === 'not_found') return { state: 'not_found' }
  } catch { /* shown as a failed check, which can be retried */ }
  return { state: 'error' }
}

const inputStyle: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 8px', borderRadius: 6, border: '1px solid #c9ccc6',
}

export default function ReferenceRows({ rows, setRows, idPrefix }: {
  rows: RefRow[]
  setRows: Dispatch<SetStateAction<RefRow[]>>
  idPrefix: string
}) {
  const patch = (key: number, change: Partial<RefRow>) =>
    setRows((all) => all.map((r) => (r.key === key ? { ...r, ...change } : r)))

  async function check(row: RefRow) {
    const type = row.type
    const value = cleanValue(type, row.value)
    patch(row.key, { check: { state: 'checking' } })
    const result = await checkReference(type, value)
    // A reply for a value the reader has since changed is dropped.
    setRows((all) => all.map((r) => (r.key === row.key && r.type === type && cleanValue(type, r.value) === value
      ? { ...r, check: result } : r)))
  }

  function leave(row: RefRow) {
    const value = cleanValue(row.type, row.value)
    patch(row.key, { touched: true, value })
    const next = { ...row, value, touched: true }
    if (row.check.state === 'idle' && !rowProblem(next, rows)) void check(next)
  }

  return (
    <div>
      <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
        {rows.map((row, i) => {
          const problem = row.touched || row.value.trim() ? rowProblem(row, rows) : ''
          const id = `${idPrefix}-ref-${row.key}`
          const { state, citation } = row.check
          return (
            <li key={row.key}>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                <select aria-label={`Reference ${i + 1} type`} value={row.type} style={inputStyle}
                  onChange={(e) => patch(row.key, { type: e.target.value as RefType, check: { state: 'idle' } })}>
                  <option value="doi">DOI</option>
                  <option value="pmid">PMID</option>
                </select>
                <input aria-label={`Reference ${i + 1} identifier`} value={row.value} style={{ ...inputStyle, flex: '1 1 220px', minWidth: 0 }}
                  aria-invalid={problem ? true : undefined} aria-describedby={`${id}-note`}
                  onChange={(e) => patch(row.key, { value: e.target.value, check: { state: 'idle' } })}
                  onBlur={() => leave(row)} />
                <button type="button" onClick={() => setRows((all) => all.filter((r) => r.key !== row.key))}
                  aria-label={`Remove reference ${i + 1}`}
                  style={{ ...inputStyle, background: 'white', cursor: 'pointer', color: '#4b5157' }}>Remove</button>
              </div>
              <div id={`${id}-note`} aria-live="polite" style={{ fontSize: 12, marginTop: 3, minHeight: 16 }}>
                {problem
                  ? <span style={{ color: '#8d3621' }}>{problem}</span>
                  : state === 'checking' ? <span style={{ color: '#4b5157' }}>Checking…</span>
                  : state === 'found' ? <span style={{ color: '#27501a' }}>Found: {citation}</span>
                  : state === 'not_found' ? <span style={{ color: '#7d5200' }}>Not found at Europe PMC, kept as entered</span>
                  : state === 'error'
                    ? <button type="button" onClick={() => void check(row)}
                        style={{ fontSize: 12, background: 'none', border: 'none', padding: 0, color: '#7d5200', textDecoration: 'underline', cursor: 'pointer' }}>
                        Check failed, retry</button>
                    : null}
              </div>
            </li>
          )
        })}
      </ul>
      {rows.length === 0 && <div role="alert" style={{ fontSize: 12, color: '#8d3621', marginBottom: 6 }}>{NO_REFERENCE}</div>}
      <button type="button" onClick={() => setRows((all) => [...all, newRow()])}
        style={{ ...inputStyle, marginTop: 8, background: 'white', cursor: 'pointer', color: '#3f464c' }}>+ Add reference</button>
    </div>
  )
}
