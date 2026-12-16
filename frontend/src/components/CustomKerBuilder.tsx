import { useEffect, useState } from 'react'
import axios from 'axios'

export interface KeSpec {
  aop_wiki_id: string | null
  title: string
  short_name: string
  description: string
  origin: 'aop-wiki' | 'custom'
  custom_justification: string | null
}

export interface CustomKerSpec {
  upstream: KeSpec
  downstream: KeSpec
  relationship_title: string
  description: string
}

interface Candidate {
  guid: string
  aop_wiki_id: string | null
  title: string
  short_name: string
  biological_organization_level: string | null
  organ_term: string | null
  cell_term: string | null
  score: number
  match_reason: string
}

const EMPTY: KeSpec = {
  aop_wiki_id: null, title: '', short_name: '', description: '',
  origin: 'aop-wiki', custom_justification: null,
}

/**
 * One endpoint of a manually entered relationship, reconciled against AOP-Wiki.
 *
 * Typing a title searches the wiki's key events; adopting a candidate makes the
 * wiki's identifier the endpoint and discards the typed text. Declaring a custom
 * key event is possible but deliberate, and requires a reason: re-typing an event
 * that already exists creates a second entity whose relationship can never be
 * exported against the authored page, compared with the wiki's own assessment, or
 * matched by the evidence bank to the same event assessed earlier.
 */
function EndpointEditor({
  label, value, onChange,
}: {
  label: string
  value: KeSpec
  onChange: (next: KeSpec) => void
}) {
  const [query, setQuery] = useState('')
  const [candidates, setCandidates] = useState<Candidate[] | null>(null)
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Search as the title is typed, once it is long enough to mean something.
  useEffect(() => {
    const q = query.trim()
    if (q.length < 3 || value.aop_wiki_id) { setCandidates(null); return }
    let cancelled = false
    const t = setTimeout(() => {
      setSearching(true); setError(null)
      axios.get('/api/ke/search', { params: { q } })
        .then((r) => { if (!cancelled) setCandidates(r.data.results || []) })
        .catch((e) => { if (!cancelled) setError(e?.response?.data?.detail || 'Search failed.') })
        .finally(() => { if (!cancelled) setSearching(false) })
    }, 350)
    return () => { cancelled = true; clearTimeout(t) }
  }, [query, value.aop_wiki_id])

  const adopted = !!value.aop_wiki_id
  const custom = value.origin === 'custom'

  return (
    <div style={{ border: '1px solid #e4e5e0', borderRadius: 8, padding: '0.8rem 1rem', marginBottom: 10 }}>
      <div style={{ fontSize: 12, fontWeight: 700, color: '#3f464c', marginBottom: 6 }}>{label}</div>

      {adopted ? (
        <div style={{ background: '#f0f1ee', border: '1px solid #d7d9d3', borderRadius: 6, padding: '8px 10px' }}>
          <div style={{ fontSize: 13, fontWeight: 600, color: '#2b3136' }}>{value.title}</div>
          <div style={{ fontSize: 11.5, color: '#1f2328', marginTop: 2 }}>
            AOP-Wiki key event {value.aop_wiki_id}
            {value.short_name ? ` · ${value.short_name}` : ''}
          </div>
          <button
            onClick={() => { onChange({ ...EMPTY }); setQuery(''); setCandidates(null) }}
            style={{
              marginTop: 6, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#1f2328', cursor: 'pointer',
            }}
          >Choose a different key event</button>
        </div>
      ) : (
        <>
          <input
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              onChange({ ...value, title: e.target.value })
            }}
            placeholder="Key event title, e.g. Reduction, Plasma vitellogenin concentrations"
            style={{
              width: '100%', padding: '0.5rem 0.7rem', borderRadius: 6,
              border: '1px solid #c9ccc6', fontSize: 13, boxSizing: 'border-box',
            }}
          />
          {searching && <div style={{ fontSize: 11.5, color: '#6b7178', marginTop: 6 }}>Searching AOP-Wiki…</div>}
          {error && (
            <div style={{
              fontSize: 11.5, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
              borderRadius: 6, padding: '6px 9px', marginTop: 6, lineHeight: 1.5,
            }}>{error}</div>
          )}

          {candidates && candidates.length > 0 && (
            <div style={{ marginTop: 8 }}>
              {/* Short lead, aria-live so the count is announced as results arrive.
                  The reason for adopting (comparability with the wiki) lives in the
                  disclosure beside the custom-event checkbox, where the choice is made. */}
              <div aria-live="polite" style={{ fontSize: 12, color: '#4b5157', marginBottom: 4 }}>
                {candidates.length} possible match{candidates.length === 1 ? '' : 'es'} in AOP-Wiki.
                Adopt one if it is the same event.
              </div>
              <div role="list" style={{ maxHeight: 280, overflowY: 'auto', marginBottom: 6 }}>
              {candidates.map((c) => (
                <div key={c.guid} role="listitem" style={{
                  display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
                  gap: 10, borderTop: '1px solid #f6f7f4', padding: '6px 0',
                }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 12.5, color: '#2b3136' }}>{c.title}</div>
                    <div style={{ fontSize: 12, color: '#5a6168', marginTop: 1 }}>
                      {c.aop_wiki_id ? `KE ${c.aop_wiki_id}` : 'no numeric id in snapshot'}
                      {c.biological_organization_level ? ` · ${c.biological_organization_level}` : ''}
                      {c.organ_term ? ` · ${c.organ_term}` : ''}
                      {c.cell_term ? ` · ${c.cell_term}` : ''}
                    </div>
                    {c.match_reason && !/(textually similar|contains the text entered)/i.test(c.match_reason.trim()) && (
                      <div style={{ fontSize: 12, color: '#5a6168', fontStyle: 'italic', marginTop: 1 }}>
                        {c.match_reason}
                      </div>
                    )}
                  </div>
                  <span
                    title={c.aop_wiki_id
                      ? undefined
                      : 'This snapshot carries no numeric identifier for the event, so it cannot be adopted.'}
                    style={{ display: 'inline-flex', flexShrink: 0 }}
                  >
                  <button
                    disabled={!c.aop_wiki_id}
                    onClick={() => onChange({
                      aop_wiki_id: c.aop_wiki_id,
                      title: c.title,
                      short_name: c.short_name,
                      description: '',
                      origin: 'aop-wiki',
                      custom_justification: null,
                    })}
                    style={{
                      flexShrink: 0, fontSize: 12, padding: '4px 10px', borderRadius: 5,
                      minHeight: 28,
                      background: c.aop_wiki_id ? '#3f464c' : '#f6f7f4',
                      border: 'none', color: c.aop_wiki_id ? 'white' : '#6b7178',
                      cursor: c.aop_wiki_id ? 'pointer' : 'not-allowed',
                    }}
                  >Use this one</button>
                  </span>
                </div>
              ))}
              </div>
            </div>
          )}

          {candidates && candidates.length === 0 && (
            <div style={{ fontSize: 11.5, color: '#3f464c', marginTop: 6 }}>
              No existing AOP-Wiki key event matches this text.
            </div>
          )}

          <label style={{
            display: 'flex', alignItems: 'flex-start', gap: 6, marginTop: 10,
            fontSize: 12, color: '#3f464c', cursor: 'pointer',
          }}>
            <input
              type="checkbox"
              checked={custom}
              onChange={(e) => onChange({
                ...value,
                origin: e.target.checked ? 'custom' : 'aop-wiki',
                custom_justification: e.target.checked ? (value.custom_justification || '') : null,
              })}
            />
            <span>This key event is not in AOP-Wiki and I am defining it here.</span>
          </label>
          <details style={{ fontSize: 12, color: '#4b5157', marginTop: 4, marginLeft: 22 }}>
            <summary style={{ cursor: 'pointer' }}>Why adopt an existing key event?</summary>
            <p style={{ margin: '4px 0 0', lineHeight: 1.5 }}>
              Adopting a wiki key event keeps this relationship comparable with the wiki, exportable
              against the authored page, and matched by the evidence bank to the same event assessed
              earlier. A re-typed copy becomes a second entity that none of that applies to.
            </p>
          </details>

          {custom && (
            <div style={{ marginTop: 8 }}>
              <input
                value={value.short_name}
                onChange={(e) => onChange({ ...value, short_name: e.target.value })}
                placeholder="Short name (optional)"
                style={{
                  width: '100%', padding: '0.45rem 0.7rem', borderRadius: 6, marginBottom: 6,
                  border: '1px solid #c9ccc6', fontSize: 12.5, boxSizing: 'border-box',
                }}
              />
              <textarea
                value={value.custom_justification || ''}
                onChange={(e) => onChange({ ...value, custom_justification: e.target.value })}
                placeholder="Why no existing AOP-Wiki key event was used — this is recorded with the assessment."
                rows={2}
                style={{
                  width: '100%', padding: '0.45rem 0.7rem', borderRadius: 6,
                  border: '1px solid #c9ccc6', fontSize: 12.5, boxSizing: 'border-box',
                  fontFamily: 'inherit', resize: 'vertical',
                }}
              />
            </div>
          )}
        </>
      )}
    </div>
  )
}

/** What one endpoint still lacks, in the words of the control that fixes it. */
function missingFor(ke: KeSpec): string {
  if (ke.origin === 'custom') {
    return !ke.title.trim() ? 'enter a title' : 'give the reason for defining it here'
  }
  return ke.title.trim().length >= 3
    ? 'choose a match with \u201CUse this one\u201D, or tick \u201Cnot in AOP-Wiki\u201D'
    : 'type at least 3 letters of the title to search AOP-Wiki'
}

/**
 * Builds a relationship that AOP-Wiki does not hold, from two reconciled
 * endpoints. Either endpoint may be an AOP-Wiki key event or a custom one, so an
 * existing event can be related to a new one without duplicating it.
 */
export default function CustomKerBuilder({
  onRun, onUseExisting, running,
}: {
  onRun: (spec: CustomKerSpec) => void
  /** Switch to an authored relationship the wiki already holds. */
  onUseExisting?: (kerId: string) => void
  running: boolean
}) {
  const [upstream, setUpstream] = useState<KeSpec>({ ...EMPTY })
  const [downstream, setDownstream] = useState<KeSpec>({ ...EMPTY })
  const [existing, setExisting] = useState<
    { ker_id: string; reversed: boolean; aop_wiki_url: string } | null
  >(null)

  // Two AOP-Wiki key events may already be related in the wiki. If they are, that
  // authored relationship is the one to assess: only it can be compared with the
  // authored page, and only it carries the wiki's identifier.
  useEffect(() => {
    if (!upstream.aop_wiki_id || !downstream.aop_wiki_id) { setExisting(null); return }
    let cancelled = false
    axios.get('/api/ker/find', {
      params: { upstream: upstream.aop_wiki_id, downstream: downstream.aop_wiki_id },
    })
      .then((r) => { if (!cancelled) setExisting(r.data?.found ? r.data : null) })
      .catch(() => { if (!cancelled) setExisting(null) })
    return () => { cancelled = true }
  }, [upstream.aop_wiki_id, downstream.aop_wiki_id])

  const ready = (ke: KeSpec) =>
    (ke.origin === 'aop-wiki' && !!ke.aop_wiki_id)
    || (ke.origin === 'custom' && !!ke.title.trim() && !!(ke.custom_justification || '').trim())

  const bothReady = ready(upstream) && ready(downstream)
  const anyCustom = upstream.origin === 'custom' || downstream.origin === 'custom'

  return (
    <div>
      <EndpointEditor label="UPSTREAM KEY EVENT" value={upstream} onChange={setUpstream} />
      <EndpointEditor label="DOWNSTREAM KEY EVENT" value={downstream} onChange={setDownstream} />

      {existing && (
        <div style={{
          fontSize: 12, color: '#2b3136', background: '#f0f1ee', border: '1px solid #d7d9d3',
          borderRadius: 6, padding: '9px 12px', marginBottom: 10, lineHeight: 1.6,
        }}>
          <strong>AOP-Wiki already relates these two key events</strong>
          {existing.reversed
            ? ' — but in the opposite direction. A relationship is directional, so KER '
            : ' as KER '}
          <a href={existing.aop_wiki_url} target="_blank" rel="noreferrer" style={{ color: '#3f464c' }}>
            {existing.ker_id} ↗
          </a>
          {existing.reversed
            ? ' is not the relationship you have entered; assess it only if the direction you meant is the one the wiki holds.'
            : ' is the authored relationship. Assessing it, rather than a custom copy, is what keeps the result comparable with the authored page.'}
          {onUseExisting && (
            <div style={{ marginTop: 6 }}>
              <button
                onClick={() => onUseExisting(existing.ker_id)}
                style={{
                  fontSize: 12, padding: '3px 10px', borderRadius: 5, background: '#3f464c',
                  border: 'none', color: 'white', cursor: 'pointer',
                }}
              >Assess KER {existing.ker_id} instead</button>
            </div>
          )}
        </div>
      )}

      {anyCustom && bothReady && (
        <div style={{
          fontSize: 11.5, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
          borderRadius: 6, padding: '7px 10px', marginBottom: 10, lineHeight: 1.55,
        }}>
          This relationship will carry a custom key event, so it has no page on AOP-Wiki: the
          submission-proposal export and any comparison with a source page do not apply to it.
          The reason you gave is stored with the assessment.
        </div>
      )}

      <button
        aria-describedby={!bothReady ? 'custom-ker-missing' : undefined}
        onClick={() => onRun({
          upstream, downstream, relationship_title: '', description: '',
        })}
        disabled={!bothReady || running}
        style={{
          padding: '0.55rem 1rem', borderRadius: 6, fontSize: 13.5, fontWeight: 600,
          background: bothReady && !running ? '#1f2328' : '#f6f7f4',
          color: bothReady && !running ? 'white' : '#6b7178',
          border: 'none', cursor: bothReady && !running ? 'pointer' : 'not-allowed',
        }}
      >
        {running ? '…' : 'Build search strategy for this relationship'}
      </button>
      {!bothReady && (
        <p id="custom-ker-missing" style={{ fontSize: 12, color: '#4b5157', marginTop: 6, lineHeight: 1.5 }}>
          {[['Upstream', upstream], ['Downstream', downstream]]
            .filter(([, ke]) => !ready(ke as KeSpec))
            .map(([name, ke]) => `${name}: ${missingFor(ke as KeSpec)}`).join(' · ')}
        </p>
      )}
    </div>
  )
}
