/**
 * The console's Methods tab: methods for quantifying key events.
 *
 * Read-only. Two lists, kept apart on purpose (decision D2):
 *
 * - methods under key events that a project has assessed, filterable and
 *   exportable. The list starts empty, because a key event appears only after
 *   someone has assessed it;
 * - the Methods2AOP reference methods, a list of links tied to no key event.
 *
 * The server has cut every quote for this reader, so what is shown and what is
 * exported are the same text. #/console/methods/<public_id> opens a method.
 */
import axios from 'axios'
import { useEffect, useId, useRef, useState } from 'react'
import { apiError } from '../session'
import { useNarrow } from './DatabasePanel'
import {
  AUTHORITY_LABEL, download, isDraft, toCsv, toJson,
  type Attribution, type Facets, type MethodRow, type ReferenceMethod,
} from './methodsData'

const MUTED = '#6b7178'
const RULE = '#e4e5e0'

const th: React.CSSProperties = {
  textAlign: 'left', padding: '8px 10px', background: '#3f464c', color: 'white',
  fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em',
}
const td: React.CSSProperties = {
  padding: '8px 10px', borderBottom: `1px solid ${RULE}`, fontSize: 13,
  verticalAlign: 'top', color: '#3f464c',
}
const control: React.CSSProperties = {
  fontSize: 13, padding: '7px 9px', borderRadius: 8, border: '1px solid #c9ccc6',
  background: 'white', boxSizing: 'border-box', width: '100%',
}
const button: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
const badge: React.CSSProperties = {
  display: 'inline-block', padding: '1px 7px', borderRadius: 10, fontSize: 11.5,
  border: `1px solid ${RULE}`, background: '#fbfbfa',
}

const SR_ONLY: React.CSSProperties = {
  position: 'absolute', width: 1, height: 1, padding: 0, margin: -1,
  overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap', border: 0,
}

/** A control with a visible label bound by id. */
function Field({ label, children }: {
  label: string
  children: (id: string, style: React.CSSProperties) => React.ReactNode
}) {
  const id = useId()
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 3, minWidth: 0,
                  flex: '1 1 170px' }}>
      <label htmlFor={id} style={{ fontSize: 12, color: MUTED, fontWeight: 600 }}>{label}</label>
      {children(id, control)}
    </div>
  )
}

export function AuthorityBadge({ authority }: { authority: string }) {
  return (
    <span data-testid="authority-badge" data-authority={authority}
          style={{ ...badge, ...(isDraft(authority) ? { background: '#f8eabe' } : {}) }}>
      {AUTHORITY_LABEL[authority] || authority}
    </span>
  )
}

/** The Methods2AOP credit and the note that Ponder adapted the row (D8). */
export function AttributionLines({ attribution }: { attribution: Attribution }) {
  return (
    <p data-testid="attribution" style={{ fontSize: 12, color: MUTED, margin: '4px 0 0', lineHeight: 1.5 }}>
      {attribution.credit}<br />{attribution.adaptation}
    </p>
  )
}

interface Filters {
  ke: string; level: string; system: string; method_kind: string
  study_type: string; guideline: boolean
}
const NO_FILTERS: Filters = {
  ke: '', level: '', system: '', method_kind: '', study_type: '', guideline: false,
}

export default function MethodsPanel({ methodId, onOpen, onClose }: {
  /** The method open in the detail view, from the hash; empty for the lists. */
  methodId: string
  onOpen: (publicId: string) => void
  onClose: () => void
}) {
  if (methodId) return <MethodDetail methodId={methodId} onClose={onClose} />
  return <MethodLists onOpen={onOpen} />
}

function MethodLists({ onOpen }: { onOpen: (publicId: string) => void }) {
  const narrow = useNarrow()
  const [filters, setFilters] = useState<Filters>(NO_FILTERS)
  const [query, setQuery] = useState<Filters>(NO_FILTERS)
  const [rows, setRows] = useState<MethodRow[]>([])
  const [facets, setFacets] = useState<Facets>({ levels: [], method_kinds: [], study_types: [] })
  const [loaded, setLoaded] = useState(false)
  const [error, setError] = useState('')
  const [reference, setReference] = useState<ReferenceMethod[]>([])
  const [recordUrl, setRecordUrl] = useState('')
  const [attribution, setAttribution] = useState<Attribution | null>(null)
  const seq = useRef(0)

  // The text boxes wait a beat, so a query is not sent per keystroke.
  useEffect(() => {
    const t = setTimeout(() => setQuery(filters), 250)
    return () => clearTimeout(t)
  }, [filters])

  useEffect(() => {
    const mine = ++seq.current
    const params: Record<string, string | boolean> = {}
    for (const [k, v] of Object.entries(query)) if (v) params[k] = v
    axios.get('/api/catalogue/explore', { params })
      .then((r) => {
        if (mine !== seq.current) return
        setRows(r.data?.methods ?? [])
        // The option lists come from the unfiltered set, so a chosen filter
        // does not remove the choices that would undo it.
        if (r.data?.facets) setFacets((old) => ({
          levels: [...new Set([...old.levels, ...r.data.facets.levels])].sort(),
          method_kinds: [...new Set([...old.method_kinds, ...r.data.facets.method_kinds])].sort(),
          study_types: [...new Set([...old.study_types, ...r.data.facets.study_types])].sort(),
        }))
        setError(''); setLoaded(true)
      })
      .catch((e) => {
        if (mine !== seq.current) return
        setError(apiError(e, 'The methods could not be loaded.')); setLoaded(true)
      })
  }, [query])

  useEffect(() => {
    axios.get('/api/catalogue/reference-methods')
      .then((r) => {
        setReference(r.data?.methods ?? [])
        setRecordUrl(r.data?.record_url ?? '')
        setAttribution(r.data?.attribution ?? null)
      })
      .catch(() => undefined)   // the reference list is optional; the explorer reports errors
  }, [])

  const set = <K extends keyof Filters>(key: K, value: Filters[K]) =>
    setFilters((f) => ({ ...f, [key]: value }))
  const filtered = Object.values(query).some(Boolean)

  return (
    <>
      <h2 style={{ margin: '0 0 4px', fontSize: 20 }}>Methods</h2>
      <p style={{ margin: '0 0 18px', fontSize: 13, color: MUTED, lineHeight: 1.55 }}>
        How key events are measured. A key event is listed after a project has assessed it;
        nothing is filled in beforehand. This catalogue describes methods. It never rates
        a relationship.
      </p>
      {error && <div role="alert" style={{ color: '#8d3621', margin: '8px 0' }}>{error}</div>}

      <section aria-labelledby="methods-explorer">
        <h3 id="methods-explorer" style={{ fontSize: 15, margin: '0 0 8px' }}>
          Methods under assessed key events
        </h3>
        <form role="search" aria-label="Filter methods" onSubmit={(e) => e.preventDefault()}
              style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginBottom: 12,
                       flexDirection: narrow ? 'column' : 'row' }}>
          <Field label="Key event (id or title)">
            {(id, style) => <input id={id} style={style} value={filters.ke}
              onChange={(e) => set('ke', e.target.value)} />}
          </Field>
          <Field label="Level of organisation">
            {(id, style) => (
              <select id={id} style={style} value={filters.level}
                      onChange={(e) => set('level', e.target.value)}>
                <option value="">Any level</option>
                {facets.levels.map((v) => <option key={v} value={v}>{v}</option>)}
              </select>
            )}
          </Field>
          <Field label="Test system">
            {(id, style) => <input id={id} style={style} value={filters.system}
              onChange={(e) => set('system', e.target.value)} />}
          </Field>
          <Field label="Method type">
            {(id, style) => (
              <select id={id} style={style} value={filters.method_kind}
                      onChange={(e) => set('method_kind', e.target.value)}>
                <option value="">Any type</option>
                {facets.method_kinds.map((v) => <option key={v} value={v}>{v}</option>)}
              </select>
            )}
          </Field>
          <Field label="Study type">
            {(id, style) => (
              <select id={id} style={style} value={filters.study_type}
                      onChange={(e) => set('study_type', e.target.value)}>
                <option value="">Any study type</option>
                {facets.study_types.map((v) => <option key={v} value={v}>{v}</option>)}
              </select>
            )}
          </Field>
          <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 13,
                          flex: '1 1 170px', minHeight: 34, alignSelf: 'flex-end' }}>
            <input type="checkbox" checked={filters.guideline}
                   onChange={(e) => set('guideline', e.target.checked)} />
            Has a test guideline
          </label>
        </form>

        <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 8,
                      flexWrap: 'wrap' }}>
          <span role="status" style={{ fontSize: 12.5, color: MUTED }}>
            {loaded ? `${rows.length} ${rows.length === 1 ? 'method' : 'methods'}` : 'Loading…'}
          </span>
          <button type="button" style={button} disabled={rows.length === 0}
                  onClick={() => download('ponder-methods.csv', toCsv(rows), 'text/csv')}>
            Export CSV
          </button>
          <button type="button" style={button} disabled={rows.length === 0}
                  onClick={() => download('ponder-methods.json', toJson(rows), 'application/json')}>
            Export JSON
          </button>
        </div>

        {loaded && rows.length === 0 ? (
          <p data-testid="methods-empty" style={{ fontSize: 13, color: MUTED, lineHeight: 1.55 }}>
            {filtered
              ? 'No method matches these filters.'
              : 'No method is listed yet. A key event appears here once a project has '
                + 'assessed it, and methods are added as papers are read.'}
          </p>
        ) : (
          <div style={{ overflowX: 'auto' }} tabIndex={0} role="region"
               aria-label="Methods table, scrolls sideways on a narrow screen">
            <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 720 }}>
              <thead><tr>
                {['Id', 'Method', 'Study type', 'Detection', 'Endpoint', 'Key events',
                  'Guideline', 'Authority'].map((h) => <th key={h} scope="col" style={th}>{h}</th>)}
              </tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} data-testid="method-row">
                    <td style={td}><code>{r.public_id}</code></td>
                    <td style={td}>
                      <button type="button" onClick={() => onOpen(r.public_id)}
                              style={{ ...button, border: 'none', padding: 0, color: '#1f4e79',
                                       textDecoration: 'underline', textAlign: 'left' }}>
                        {r.title}
                      </button>
                      {r.attribution && <AttributionLines attribution={r.attribution} />}
                    </td>
                    <td style={td}>{r.study_type || '—'}</td>
                    <td style={td}>{r.detection_technology || '—'}</td>
                    <td style={td}>{r.endpoint_free_text || r.endpoint || '—'}</td>
                    <td style={td}>{r.links.map((l) => `KE ${l.ke_id}`).join(', ')}</td>
                    <td style={td}>{r.test_guideline || '—'}</td>
                    <td style={td}><AuthorityBadge authority={r.authority} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section aria-labelledby="methods-reference" style={{ marginTop: 32 }}>
        <h3 id="methods-reference" style={{ fontSize: 15, margin: '0 0 4px' }}>
          Methods2AOP reference methods
        </h3>
        <p style={{ margin: '0 0 8px', fontSize: 12.5, color: MUTED, lineHeight: 1.55 }}>
          Worked examples published by the Methods2AOP collaboration. They are links to
          its record, tied to no key event.
        </p>
        {reference.length === 0 ? (
          <p style={{ fontSize: 13, color: MUTED }}>No reference methods are loaded.</p>
        ) : (
          <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            {reference.map((r) => (
              <li key={r.id} data-testid="reference-row"
                  style={{ padding: '10px 0', borderBottom: `1px solid ${RULE}` }}>
                <strong>{r.title}</strong>{' '}
                <code style={{ fontSize: 12 }}>{r.public_id}</code>{' '}
                <span style={badge}>{r.study_type || 'study type not stated'}</span>
                <div style={{ fontSize: 13, color: '#3f464c', marginTop: 3 }}>
                  {[r.detection_technology, r.test_guideline].filter(Boolean).join(' · ')}
                </div>
                <div style={{ fontSize: 12.5, marginTop: 3 }}>
                  {recordUrl && (
                    <a href={recordUrl} target="_blank" rel="noopener noreferrer">
                      Methods2AOP record<span style={SR_ONLY}> (opens in a new tab)</span>
                    </a>
                  )}
                  <span style={{ color: MUTED }}> · {r.locator}</span>
                </div>
                {attribution && <AttributionLines attribution={attribution} />}
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  )
}

interface Detail {
  method: MethodRow
  missing_required: string[]
  test_systems: Record<string, string>[]
  references: { source_id: string; role: string; locator: string }[]
  links: MethodRow['links']
  provenance: { id: string; activity: string; agent: string; generated_at: string; note: string }[]
}

function MethodDetail({ methodId, onClose }: { methodId: string; onClose: () => void }) {
  const [data, setData] = useState<Detail | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setData(null); setError('')
    axios.get(`/api/catalogue/methods/${encodeURIComponent(methodId)}`)
      .then((r) => setData(r.data))
      .catch((e) => setError(apiError(e, 'This method could not be opened.')))
  }, [methodId])

  const back = <button type="button" style={button} onClick={onClose}>← All methods</button>
  if (!data) {
    return <>{back}<p role={error ? 'alert' : undefined}>{error || 'Loading…'}</p></>
  }
  const { method: m } = data
  const facts: [string, string | null | undefined][] = [
    ['Study type', m.study_type], ['Method type', m.method_kind],
    ['Detection technology', m.detection_technology], ['Instrument', m.instrument],
    ['Endpoint', m.endpoint_free_text || m.endpoint], ['Test system', m.test_system],
    ['Test guideline', m.test_guideline], ['Source licence', m.source_licence],
  ]
  return (
    <>
      {back}
      <h2 style={{ margin: '14px 0 4px', fontSize: 20 }}>{m.title}</h2>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <code>{m.public_id}</code>
        <AuthorityBadge authority={m.authority} />
      </div>
      {m.attribution && <AttributionLines attribution={m.attribution} />}
      {m.description && <p style={{ fontSize: 13.5, lineHeight: 1.6 }}>{m.description}</p>}

      <dl style={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '4px 14px',
                   fontSize: 13, margin: '12px 0' }}>
        {facts.filter(([, v]) => v).map(([k, v]) => (
          <div key={k} style={{ display: 'contents' }}><dt style={{ color: MUTED }}>{k}</dt><dd style={{ margin: 0 }}>{v}</dd></div>
        ))}
      </dl>

      <h3 style={{ fontSize: 15, margin: '18px 0 6px' }}>Key events</h3>
      {data.links.length === 0 ? (
        <p style={{ fontSize: 13, color: MUTED }}>
          No assessed key event is linked to this method yet.
        </p>
      ) : (
        <div style={{ overflowX: 'auto' }} tabIndex={0} role="region"
             aria-label="Key events table, scrolls sideways on a narrow screen">
          <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 560 }}>
            <thead><tr>
              {['Key event', 'Level', 'Relation', 'Result', 'Relevance', 'Status']
                .map((h) => <th key={h} scope="col" style={th}>{h}</th>)}
            </tr></thead>
            <tbody>
              {data.links.map((l) => (
                <tr key={`${l.ke_id}:${l.relation}`}>
                  <td style={td}>KE {l.ke_id}{l.ke_title ? ` · ${l.ke_title}` : ''}</td>
                  <td style={td}>{l.ke_level || '—'}</td>
                  <td style={td}>{l.relation}</td>
                  <td style={td}>{l.polarity}</td>
                  <td style={td}>{l.relevance}</td>
                  <td style={td}>{l.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h3 style={{ fontSize: 15, margin: '18px 0 6px' }}>Provenance</h3>
      {m.quote && (
        <blockquote style={{ margin: '0 0 8px', padding: '4px 12px', borderLeft: `3px solid ${RULE}`,
                             fontSize: 13, lineHeight: 1.55 }}>
          {m.quote}
          <footer style={{ fontSize: 12, color: MUTED }}>
            {m.paragraph_id}
            {[m.source_doi && `doi:${m.source_doi}`, m.source_pmcid, m.source_pmid && `PMID ${m.source_pmid}`]
              .filter(Boolean).map((s) => ` · ${s}`).join('')}
          </footer>
        </blockquote>
      )}
      {data.references.length > 0 && (
        <ul style={{ fontSize: 13, paddingLeft: 18 }}>
          {data.references.map((r) => (
            <li key={`${r.source_id}:${r.role}`}>{r.role}{r.locator ? `: ${r.locator}` : ''}</li>
          ))}
        </ul>
      )}
      {data.missing_required.length > 0 && (
        <p style={{ fontSize: 12.5, color: MUTED }}>
          Not yet recorded: {data.missing_required.join(', ')}.
        </p>
      )}
      <ol style={{ fontSize: 12.5, color: MUTED, paddingLeft: 18 }}>
        {data.provenance.map((p) => (
          <li key={p.id}>{p.activity} by {p.agent || 'unnamed'}{p.generated_at ? `, ${p.generated_at}` : ''}</li>
        ))}
      </ol>
    </>
  )
}
