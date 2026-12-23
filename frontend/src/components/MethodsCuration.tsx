/**
 * Phases 3 to 5 of the methods catalogue, inside a project's Methods section:
 * proposing methods from an assessment's papers, the reviewer's queue (accept,
 * edit, reject), the coverage of key events by level, and the export.
 *
 * A draft is never shown as a fact: it carries the word "Draft" and its quotes,
 * and it stays out of the lists and the exports until a named person accepts it.
 */
import axios from 'axios'
import { useCallback, useEffect, useId, useState } from 'react'
import { apiError } from '../session'
import { QUOTE } from './callout'
import { AuthorityBadge } from './MethodsPanel'
import {
  COVERAGE_LABEL, FIELD_LABEL, download, paragraphLabel,
  type Coverage, type Proposal,
} from './methodsData'

const MUTED = '#6b7178'
const RULE = '#e4e5e0'
const button: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
const input: React.CSSProperties = {
  fontSize: 13, padding: '5px 8px', borderRadius: 7, border: '1px solid #c9ccc6',
  boxSizing: 'border-box', width: '100%',
}

/** Fields a reviewer may supply when the required tier is incomplete. */
const SUPPLY: Record<string, string> = {
  title: 'Method name', study_type: 'Study type', endpoint: 'Endpoint',
  detection_technology: 'Detection technology',
}
const RELEVANCE = ['direct', 'indirect', 'unrated']

function errorText(e: unknown, fallback: string): string {
  const detail = (e as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (detail && typeof detail === 'object' && 'message' in detail) {
    return String((detail as { message: unknown }).message)
  }
  return apiError(e, fallback)
}

export function CoverageSummary({ data }: { data: Coverage | null }) {
  if (!data || data.totals.key_events === 0) return null
  const { totals } = data
  return (
    <div data-testid="coverage" style={{ margin: '8px 0 14px' }}>
      <p style={{ fontSize: 13, margin: '0 0 6px' }}>
        Of {totals.key_events} assessed key events, {totals.covered} have a method on record,{' '}
        {totals.proposed_only} have drafts only and {totals.gap} have none.
      </p>
      <table style={{ borderCollapse: 'collapse', fontSize: 12.5 }}>
        <caption style={{ textAlign: 'left', color: MUTED, paddingBottom: 3 }}>
          Coverage by level of biological organisation
        </caption>
        <thead><tr>
          {['Level', 'Key events', 'On record', 'Drafts only', 'None'].map((h) => (
            <th key={h} scope="col" style={{ textAlign: 'left', padding: '3px 12px 3px 0',
                                              borderBottom: `1px solid ${RULE}` }}>{h}</th>))}
        </tr></thead>
        <tbody>
          {data.levels.map((l) => (
            <tr key={l.level}>
              <th scope="row" style={{ textAlign: 'left', padding: '3px 12px 3px 0', fontWeight: 500 }}>{l.level}</th>
              <td>{l.key_events}</td><td>{l.covered}</td><td>{l.proposed_only}</td><td>{l.gap}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** The state of one key event, in words. */
export function CoverageLabel({ state }: { state: keyof typeof COVERAGE_LABEL }) {
  return <span data-testid="coverage-state" data-state={state}
               style={{ fontSize: 11.5, border: `1px solid ${RULE}`, borderRadius: 10, padding: '1px 7px',
                        background: state === 'gap' ? '#f8eabe' : '#fbfbfa' }}>{COVERAGE_LABEL[state]}</span>
}

export function ExportButtons({ projectId, canSeeDrafts }: { projectId: string; canSeeDrafts: boolean }) {
  const [drafts, setDrafts] = useState(false)
  const [error, setError] = useState('')
  const id = useId()
  const get = (format: 'csv' | 'json' | 'emod') => {
    axios.get(`/api/catalogue/projects/${encodeURIComponent(projectId)}/export`, {
      params: { format, include_drafts: drafts }, responseType: 'text', transformResponse: (d) => d,
    }).then((r) => {
      download(`ponder-methods-${projectId}.${format === 'csv' ? 'csv' : 'json'}`,
               typeof r.data === 'string' ? r.data : JSON.stringify(r.data, null, 2),
               format === 'csv' ? 'text/csv' : 'application/json')
      setError('')
    }).catch((e) => setError(apiError(e, 'The export failed.')))
  }
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', margin: '6px 0' }}>
      <button type="button" style={button} onClick={() => get('csv')}>Export CSV</button>
      <button type="button" style={button} onClick={() => get('json')}>Export JSON</button>
      <button type="button" style={button} onClick={() => get('emod')}>Export EMOD view</button>
      {canSeeDrafts && (
        <>
          <input id={id} type="checkbox" checked={drafts} onChange={(e) => setDrafts(e.target.checked)} />
          <label htmlFor={id} style={{ fontSize: 12.5 }}>Include drafts</label>
        </>
      )}
      <span style={{ fontSize: 12, color: MUTED }}>
        Quotes are cut to the release limit of each paper's licence.
      </span>
      {error && <span role="alert" style={{ color: '#8d3621', fontSize: 12.5 }}>{error}</span>}
    </div>
  )
}

/** "Propose methods" for each assessed relationship the caller may re-assess. */
export function ProposeMethods({ projectId, onDone }: { projectId: string; onDone: () => void }) {
  const [kers, setKers] = useState<{ id: string; title: string }[]>([])
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  useEffect(() => {
    axios.get(`/api/projects/${encodeURIComponent(projectId)}/summary`)
      .then((r) => setKers((r.data?.kers ?? []).filter(
        (k: { actions?: string[] }) => k.actions?.includes('reassess'))))
      .catch(() => setKers([]))
  }, [projectId])
  if (kers.length === 0) return null
  const run = (id: string) => {
    setBusy(id); setMessage('')
    axios.post(`/api/catalogue/evaluations/${encodeURIComponent(id)}/extract`)
      .then((r) => {
        const missing = (r.data?.unavailable ?? []).length
        setMessage(`${r.data?.proposed ?? 0} draft method(s) proposed.`
          + (missing ? ` ${missing} paper(s) are no longer in your session and were not read; open the assessment again to read them.` : ''))
        onDone()
      })
      .catch((e) => setMessage(apiError(e, 'No methods could be proposed.')))
      .finally(() => setBusy(''))
  }
  return (
    <details style={{ margin: '8px 0' }}>
      <summary style={{ fontSize: 13, cursor: 'pointer' }}>Propose methods from an assessment's papers</summary>
      <p style={{ fontSize: 12.5, color: MUTED, margin: '6px 0' }}>
        Reads the papers the assessment cited, as they are in your session, and drafts the
        methods they describe. Nothing is accepted until a reviewer decides.
      </p>
      <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
        {kers.map((k) => (
          <li key={k.id} style={{ marginBottom: 4 }}>
            {k.title || k.id}{' '}
            <button type="button" style={button} disabled={busy !== ''} onClick={() => run(k.id)}>
              {busy === k.id ? 'Reading…' : 'Propose methods'}
            </button>
          </li>
        ))}
      </ul>
      {message && <p role="status" style={{ fontSize: 12.5 }}>{message}</p>}
    </details>
  )
}

function ProposalCard({ proposal, projectId, onDecided }: {
  proposal: Proposal; projectId: string; onDecided: () => void
}) {
  const { method: m } = proposal
  const [relevance, setRelevance] = useState('direct')
  const [edits, setEdits] = useState<Record<string, string>>({})
  const [validation, setValidation] = useState(m.validation_state || '')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const supply = proposal.missing_required.filter((f) => f in SUPPLY)
  const base = `/api/catalogue/projects/${encodeURIComponent(projectId)}/methods/${encodeURIComponent(m.public_id)}/decision`

  const send = (decision: 'accept' | 'reject' | 'edit') => {
    const body: Record<string, unknown> = { decision, note, edits: { ...edits } }
    if (validation && validation !== (m.validation_state || '')) {
      (body.edits as Record<string, string>).validation_state = validation
    }
    if (decision === 'accept') body.relevance = relevance
    axios.post(base, body).then(() => onDecided())
      .catch((e) => setError(errorText(e, 'The decision could not be saved.')))
  }
  return (
    <li data-testid="proposal" style={{ border: `1px solid ${RULE}`, borderRadius: 8,
                                         padding: '10px 12px', margin: '0 0 10px', listStyle: 'none' }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <strong>{m.title}</strong> <code>{m.public_id}</code>
        <AuthorityBadge authority={m.authority} />
        <span style={{ fontSize: 12, color: MUTED }}>licence of the paper: {proposal.source_licence}</span>
      </div>
      {m.description && <p style={{ fontSize: 13, margin: '6px 0' }}>{m.description}</p>}
      <p style={{ fontSize: 12.5, margin: '4px 0' }}>
        Key events: {proposal.links.map((l) => `KE ${l.ke_id} (${l.relation})`).join(', ')}
      </p>
      <blockquote style={{ margin: '4px 0', ...QUOTE, fontSize: 13 }}>
        {m.quote}
        <footer style={{ fontSize: 12, color: MUTED }}>{paragraphLabel(m.paragraph_id)} · {m.source_pmcid}</footer>
      </blockquote>
      {Object.keys(proposal.field_quotes).length > 0 && (
        <ul style={{ fontSize: 12.5, paddingLeft: 18, margin: '4px 0' }}>
          {Object.entries(proposal.field_quotes).map(([field, q]) => (
            <li key={field}><strong>{FIELD_LABEL[field] || field}:</strong> {q.value}
              <span style={{ color: MUTED }}> (&quot;{q.quote}&quot;, {paragraphLabel(q.paragraph_id)})</span></li>
          ))}
        </ul>
      )}
      {proposal.missing_required.length > 0 && (
        <p style={{ fontSize: 12.5, color: '#8d3621', margin: '4px 0' }}>
          Not yet recorded: {proposal.missing_required.join(', ')}.
        </p>
      )}
      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', margin: '6px 0' }}>
        {supply.map((f) => (
          <label key={f} style={{ fontSize: 12, color: MUTED, flex: '1 1 160px' }}>{SUPPLY[f]}
            <input style={input} value={edits[f] ?? ''}
                   onChange={(e) => setEdits({ ...edits, [f]: e.target.value })} />
          </label>
        ))}
        <label style={{ fontSize: 12, color: MUTED, flex: '1 1 160px' }}>Validation state (you enter it)
          <input style={input} value={validation} onChange={(e) => setValidation(e.target.value)} />
        </label>
        <label style={{ fontSize: 12, color: MUTED, flex: '1 1 130px' }}>Relevance to the key event
          <select style={input} value={relevance} onChange={(e) => setRelevance(e.target.value)}>
            {RELEVANCE.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </label>
        <label style={{ fontSize: 12, color: MUTED, flex: '2 1 220px' }}>Note
          <input style={input} value={note} onChange={(e) => setNote(e.target.value)} />
        </label>
      </div>
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" style={button} onClick={() => send('accept')}>Accept</button>
        <button type="button" style={button} onClick={() => send('edit')}>Save edits</button>
        <button type="button" style={button} onClick={() => send('reject')}>Reject</button>
      </div>
      {error && <p role="alert" style={{ color: '#8d3621', fontSize: 12.5, margin: '6px 0 0' }}>{error}</p>}
    </li>
  )
}

/** The reviewer's queue. Renders nothing for a reader who may not decide (the server says 403). */
export function ProposalQueue({ projectId, version, onDecided, onAccess }: {
  projectId: string; version: number; onDecided: () => void
  /** Whether the caller may see the queue, so the page can offer the draft export. */
  onAccess: (allowed: boolean) => void
}) {
  const [items, setItems] = useState<Proposal[] | null>(null)
  const load = useCallback(() => {
    axios.get(`/api/catalogue/projects/${encodeURIComponent(projectId)}/drafts`)
      .then((r) => {
        const ok = Array.isArray(r.data?.proposals)
        setItems(ok ? r.data.proposals : null); onAccess(ok)
      })
      .catch(() => { setItems(null); onAccess(false) })
  }, [projectId, onAccess])
  useEffect(load, [load, version])
  if (items === null) return null
  return (
    <section aria-label="Proposed methods" style={{ margin: '10px 0' }}>
      <h4 style={{ fontSize: 13.5, margin: '0 0 6px' }}>Proposed methods waiting for a reviewer ({items.length})</h4>
      {items.length === 0
        ? <p style={{ fontSize: 12.5, color: MUTED, margin: 0 }}>None waiting.</p>
        : <ul style={{ margin: 0, padding: 0 }}>
            {items.map((p) => (
              <ProposalCard key={p.method.id} proposal={p} projectId={projectId}
                            onDecided={() => { load(); onDecided() }} />))}
          </ul>}
    </section>
  )
}
