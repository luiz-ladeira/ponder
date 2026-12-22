/**
 * The console's Methods tab: methods for quantifying key events.
 *
 * Read-only. A member reads the methods under the key events their projects
 * assessed; a platform administrator reads the whole catalogue. Methods2AOP
 * rows are part of that catalogue, each credited to its source and to
 * Methods2AOP (no separate reference list; removed 2026-12-17).
 *
 * The server has cut every quote for this reader, so what is shown and what is
 * exported are the same text. #/console/methods/<public_id> opens a method.
 */
import BackLabel from './BackLabel'
import PageHeading from './PageHeading'
import axios from 'axios'
import { STUDY_TYPES, studyTypeLabel } from './studyTypes'
import { useEffect, useId, useRef, useState } from 'react'
import { apiError } from '../session'
import { ORIGIN_KEY, readStored } from '../origin'
import { parseHash } from '../useHashRoute'
import CustomMethodForm, { OriginBadges } from './CustomMethodForm'
import { useNarrow } from './DatabasePanel'
import {
  AUTHORITY_LABEL, DETAIL_FIELDS, DOMAIN_MATCH_OPTIONS, EXTRACTED_FIELDS, FIELD_LABEL,
  PERFORMANCE_BASIS_OPTIONS, SOURCE_KIND_OPTIONS, VALIDATION_OPTIONS, absenceText, download,
  endpointRelationship, isDraft,
  toCsv, toJson,
  type Attribution, type Facets, type MethodRow,
} from './methodsData'
import { BASIS_LABEL, SCALE_LABEL, unitOf, useUnits, type UnitKey } from './unitsData'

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

export default function MethodsPanel({ methodId, isAdmin = false, onOpen, onClose }: {
  /** The method open in the detail view, from the hash; empty for the lists. */
  methodId: string
  /** A platform administrator reads the whole catalogue; anybody else, the
   *  methods of the key events their projects assessed. */
  isAdmin?: boolean
  onOpen: (publicId: string) => void
  onClose: () => void
}) {
  // The way out of a method is the page the app last showed (a console tab or a
  // project page, kept by App). With none (a pasted link in a new tab) or when it is
  // the list itself, the list is the way out. The browser history is never used,
  // so Back cannot leave the app. The way out is a link, so it can be opened apart.
  const from = readStored(ORIGIN_KEY)
  const target = from && from !== window.location.hash && !from.startsWith('#/console/methods') ? from : ''
  // From a KE the way back is named after that KE.
  const { route, params } = parseHash(from)
  const label = route === 'ke' && params[0] ? `← KE ${params[0]}` : '← All methods'
  if (methodId) return <MethodDetail methodId={methodId} label={label} target={target} onClose={onClose} />
  return <MethodLists onOpen={onOpen} isAdmin={isAdmin} />
}

function MethodLists({ onOpen, isAdmin }: { onOpen: (publicId: string) => void; isAdmin: boolean }) {
  const narrow = useNarrow()
  const [filters, setFilters] = useState<Filters>(NO_FILTERS)
  const [query, setQuery] = useState<Filters>(NO_FILTERS)
  const [rows, setRows] = useState<MethodRow[]>([])
  const [facets, setFacets] = useState<Facets>({ levels: [], method_kinds: [], study_types: [] })
  const [loaded, setLoaded] = useState(false)
  const [error, setError] = useState('')
  const [adding, setAdding] = useState(false)
  const [version, setVersion] = useState(0)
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
  }, [query, version])

  const set = <K extends keyof Filters>(key: K, value: Filters[K]) =>
    setFilters((f) => ({ ...f, [key]: value }))
  const filtered = Object.values(query).some(Boolean)

  return (
    <>
      <PageHeading title="Methods" sub={<>
        {isAdmin
          ? 'How key events are measured: the whole catalogue, including the methods adapted from Methods2AOP.'
          : 'How the key events of your projects are measured. A key event is listed after a project you belong to has assessed it.'}
        {' '}Each row names its source. This catalogue describes methods. It never rates
        a relationship.
      </>} />
      {error && <div role="alert" style={{ color: '#8d3621', margin: '8px 0' }}>{error}</div>}

      <section aria-labelledby="methods-explorer">
        <h3 id="methods-explorer" style={{ fontSize: 15, margin: '0 0 8px' }}>
          {isAdmin ? 'All methods' : 'Methods under your assessed key events'}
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
                {[...STUDY_TYPES.map((t) => t.value),
                  ...facets.study_types.filter((v) => !STUDY_TYPES.some((t) => t.value === v))]
                  .map((v) => <option key={v} value={v}>{studyTypeLabel(v)}</option>)}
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
          <button type="button" style={button} onClick={() => setAdding((a) => !a)}
                  aria-expanded={adding}>
            Add a method
          </button>
          <button type="button" style={button} disabled={rows.length === 0}
                  onClick={() => download('ponder-methods.csv', toCsv(rows), 'text/csv')}>
            Export CSV
          </button>
          <button type="button" style={button} disabled={rows.length === 0}
                  onClick={() => download('ponder-methods.json', toJson(rows), 'application/json')}>
            Export JSON
          </button>
        </div>

        {adding && (
          <CustomMethodForm onCancel={() => setAdding(false)}
                            onSaved={() => { setAdding(false); setVersion((v) => v + 1) }} />
        )}

        {loaded && rows.length === 0 ? (
          <p data-testid="methods-empty" style={{ fontSize: 13, color: MUTED, lineHeight: 1.55 }}>
            {filtered
              ? 'No method matches these filters.'
              : 'No method is listed yet. A key event appears here once a project you '
                + 'belong to has assessed it, and methods are added as papers are read.'}
          </p>
        ) : (
          <div style={{ overflowX: 'auto' }} tabIndex={0} role="region"
               aria-label="Methods table, scrolls sideways on a narrow screen">
            <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 720 }}>
              <thead><tr>
                {['Id', 'Method', 'Study type', 'Detection', 'Endpoint', 'Key events',
                  'Study Test Guideline', 'Authority'].map((h) => <th key={h} scope="col" style={th}>{h}</th>)}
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
                      <div style={{ marginTop: 3 }}><OriginBadges method={r} /></div>
                    </td>
                    <td style={td}>{studyTypeLabel(r.study_type) || '—'}</td>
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
    </>
  )
}

interface Detail {
  method: MethodRow
  missing_required: string[]
  test_systems: Record<string, string>[]
  references: { source_id: string; role: string; locator: string; title?: string; doi?: string; url?: string }[]
  links: MethodRow['links']
  provenance: { id: string; activity: string; agent: string; generated_at: string; note: string }[]
  /** The author, or the owner of a project the method is shared into. */
  can_change?: boolean
}

/** A stored unit in words: its label and UO id, or a marker when it is free text or missing. */
function UnitNote({ row, unitKey, quiet = false }: { row: MethodRow; unitKey: UnitKey; quiet?: boolean }) {
  const list = useUnits()
  const code = row[unitKey] || ''
  const uo = row[`${unitKey}_uo` as const] || ''
  const faint: React.CSSProperties = { color: MUTED, fontSize: 12 }
  if (!code) return quiet ? null : <span style={faint}>unit not recorded</span>
  if (row[`${unitKey}_free` as const]) {
    return <><span>{code}</span> <span style={faint}>free-text unit</span></>
  }
  return (
    <>
      <span>{unitOf(list, code)?.label ?? code}</span>
      {' '}
      <span style={faint}>
        ({code}{uo && <>, <a href={`http://purl.obolibrary.org/obo/${uo.replace(':', '_')}`}
                             target="_blank" rel="noreferrer">{uo}</a></>})
      </span>
    </>
  )
}

function MethodDetail({ methodId, label, target, onClose }: {
  methodId: string; label: string; target: string; onClose: () => void
}) {
  const [data, setData] = useState<Detail | null>(null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    setData(null); setError('')
    axios.get(`/api/catalogue/methods/${encodeURIComponent(methodId)}`)
      .then((r) => setData(r.data))
      .catch((e) => setError(apiError(e, 'This method could not be opened.')))
  }, [methodId, version])

  const remove = (id: string) =>
    axios.delete(`/api/catalogue/custom-methods/${encodeURIComponent(id)}`)
      .then(onClose)
      .catch((e) => setError(apiError(e, 'The method could not be removed.')))

  const back = target
    ? <a href={target} style={{ ...button, display: 'inline-block', textDecoration: 'none' }}><BackLabel text={label} /></a>
    : <button type="button" style={button} onClick={onClose}><BackLabel text={label} /></button>
  if (!data) {
    return <>{back}<p role={error ? 'alert' : undefined}>{error || 'Loading…'}</p></>
  }
  const { method: m } = data
  const withUnit = (value: string | null | undefined, unitKey: UnitKey): React.ReactNode =>
    value ? <>{value} <UnitNote row={m} unitKey={unitKey} /></> : null
  // An empty extracted field says why it is empty; a hand-entered or seeded row says nothing.
  const gap = absenceText(m)
  const stated = (field: string, shown: React.ReactNode): React.ReactNode =>
    shown || (EXTRACTED_FIELDS.has(field) && gap ? <span style={{ color: MUTED }}>{gap}</span> : null)
  // Never a computed range: when both limits are known they are shown next to each other.
  const quantification: [string, React.ReactNode][] = m.limit_of_quantification && m.uloq
    ? [['Lower and upper limit of quantification', (
        <span data-testid="quantification-limits">
          Lower: {withUnit(m.limit_of_quantification, 'loq_unit')}{' · '}
          Upper: {withUnit(m.uloq, 'uloq_unit')}
        </span>)]]
    : [['Limit of quantification', stated('limit_of_quantification', withUnit(m.limit_of_quantification, 'loq_unit'))],
       ['Upper limit of quantification', stated('uloq', withUnit(m.uloq, 'uloq_unit'))]]
  const facts: [string, React.ReactNode][] = [
    ['Study type', studyTypeLabel(m.study_type)], ['Method type', m.method_kind],
    ['Detection technology', m.detection_technology], ['Instrument', m.instrument],
    ['Endpoint', m.endpoint_free_text || m.endpoint], ['Test system', m.test_system],
    ['Measurement principle', m.measurement_principle], ['Analyte', m.analyte],
    ['Sample matrix', m.sample_matrix],
    ['Limit of detection', stated('limit_of_detection', withUnit(m.limit_of_detection, 'lod_unit'))],
    ...quantification,
    ['Dynamic range', stated('dynamic_range', withUnit(m.dynamic_range, 'dynamic_range_unit'))],
    ['Readout unit', m.readout_unit ? <UnitNote row={m} unitKey="readout_unit" quiet /> : null],
    ['Readout scale', m.readout_scale ? SCALE_LABEL[m.readout_scale] ?? m.readout_scale : null],
    ['Readout basis', m.readout_basis
      ? `${BASIS_LABEL[m.readout_basis] ?? m.readout_basis}${m.readout_basis_note ? `: ${m.readout_basis_note}` : ''}`
      : m.readout_basis_note || null],
    ['Controls the method requires', stated('controls', m.controls)],
    ...([['lod_basis', 'Basis of the limit of detection'], ['loq_basis', 'Basis of the limit of quantification'],
         ['uloq_basis', 'Basis of the upper limit of quantification']] as const).map(
      ([k, label]): [string, React.ReactNode] =>
        [label, PERFORMANCE_BASIS_OPTIONS.find(([v]) => v === m[k])?.[1] ?? m[k]]),
    ...DETAIL_FIELDS.map(([k, label]): [string, React.ReactNode] =>
      [label, stated(k, String(m[k] ?? ''))]),
    ['Domain match', DOMAIN_MATCH_OPTIONS.find(([v]) => v === m.domain_match)?.[1] ?? m.domain_match],
    ['Validation state', VALIDATION_OPTIONS.find(([v]) => v === m.validation_state)?.[1]
      ?? m.validation_state],
    ['Source kind', SOURCE_KIND_OPTIONS.find(([v]) => v === m.source_kind)?.[1] ?? m.source_kind],
    ['Basis', m.source_basis], ['Link', m.source_url],
    ['Study Test Guideline', m.test_guideline], ['Source licence', m.source_licence],
  ]
  return (
    <>
      {back}
      <h2 style={{ margin: '14px 0 4px', fontSize: 20 }}>{m.title}</h2>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <code>{m.public_id}</code>
        <AuthorityBadge authority={m.authority} />
        <OriginBadges method={m} />
      </div>
      {data.can_change && (
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', margin: '10px 0' }}>
          <button type="button" style={button} onClick={() => setEditing((e) => !e)}>Edit or share</button>
          {!confirming && (
            <button type="button" style={button} onClick={() => setConfirming(true)}>Delete</button>
          )}
          {confirming && (
            <span role="group" aria-label="Confirm delete" style={{ fontSize: 13 }}>
              {m.visibility === 'private'
                ? 'Delete this method?'
                : 'This method is shared. Removing it blanks its content and leaves a marker so links to it do not break.'}
              {' '}
              <button type="button" style={button} onClick={() => remove(m.id)}>Confirm</button>
              {' '}
              <button type="button" style={button} onClick={() => setConfirming(false)}>Keep it</button>
            </span>
          )}
        </div>
      )}
      {error && <p role="alert" style={{ color: '#8d3621', fontSize: 13 }}>{error}</p>}
      {editing && (
        <CustomMethodForm existing={m} ownKeIds={data.links.map((l) => l.ke_id)}
                          sopText={data.references.find((r) => r.role === 'sop')?.title ?? ''}
                          onCancel={() => setEditing(false)}
                          onSaved={() => { setEditing(false); setVersion((v) => v + 1) }} />
      )}
      {m.attribution && <AttributionLines attribution={m.attribution} />}
      {m.description && <p style={{ fontSize: 13.5, lineHeight: 1.6 }}>{m.description}</p>}

      <dl style={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '4px 14px',
                   fontSize: 13, margin: '12px 0' }}>
        {facts.filter(([, v]) => v).map(([k, v]) => (
          <div key={k} style={{ display: 'contents' }}><dt style={{ color: MUTED }}>{k}</dt><dd style={{ margin: 0 }}>{v}</dd></div>
        ))}
      </dl>

      {m.field_quotes && Object.keys(m.field_quotes).length > 0 && (
        <>
          <h3 style={{ fontSize: 15, margin: '18px 0 6px' }}>Where each detail was read</h3>
          <ul data-testid="field-quotes" style={{ fontSize: 13, paddingLeft: 18, lineHeight: 1.55 }}>
            {Object.entries(m.field_quotes).map(([field, q]) => (
              <li key={field}>
                <strong>{FIELD_LABEL[field] || field}:</strong> {q.value}
                <blockquote style={{ margin: '2px 0 6px', padding: '2px 10px',
                                     borderLeft: `3px solid ${RULE}`, color: MUTED }}>
                  {q.quote} <span style={{ fontSize: 12 }}>({q.paragraph_id})</span>
                </blockquote>
              </li>
            ))}
          </ul>
        </>
      )}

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
              {['Key event', 'Level', 'Relation', 'Result', 'Endpoint relationship', 'Status']
                .map((h) => <th key={h} scope="col" style={th}>{h}</th>)}
            </tr></thead>
            <tbody>
              {data.links.map((l) => (
                <tr key={`${l.ke_id}:${l.relation}`}>
                  <td style={td}>KE {l.ke_id}{l.ke_title ? ` · ${l.ke_title}` : ''}</td>
                  <td style={td}>{l.ke_level || '—'}</td>
                  <td style={td}>{l.relation}</td>
                  <td style={td}>{l.polarity}</td>
                  <td style={td}>{endpointRelationship(l)}</td>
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
            <li key={`${r.source_id}:${r.role}`}>
              {r.role === 'sop' ? 'Protocol' : r.role}
              {[r.title, r.doi && `doi:${r.doi}`, r.url, r.locator].filter(Boolean).map((s) => ` · ${s}`).join('')}
            </li>
          ))}
        </ul>
      )}
      {m.extractor_confidence && (
        <p style={{ fontSize: 12.5, color: MUTED }}>
          Extractor confidence: {m.extractor_confidence}. This says how clearly the paper
          states the method, not how good the method is.
        </p>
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
