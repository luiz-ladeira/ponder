/**
 * Annotate one item of a project: free-text notes, ontology terms and a rating
 * override. All three feed reassessment, so each is stored by the server
 * against the item's Ponder id and the project; this drawer only reads and
 * writes them. Note text is user text and is always rendered as plain text.
 */
import axios from 'axios'
import { useCallback, useEffect, useState } from 'react'
import { apiError } from '../session'
import SidePanel from './SidePanel'

export type ItemKind = 'aop' | 'ker' | 'ke'
type Tab = 'notes' | 'terms' | 'override'

interface Note { id: string; text: string; author_id: string }
interface Term { curie: string; label: string; ontology: string }
interface Suggestion { curie: string; label: string }

const RATINGS = ['High', 'Moderate', 'Low', 'Not Specified']

export default function AnnotationDrawer({ projectId, kind, ponderId, evalId, title,
  canOverride, onClose, onChanged }: {
  projectId: string
  kind: ItemKind
  ponderId: string
  /** The KER assessment id or AOP evaluation id; the override is stored on it. */
  evalId: string
  title: string
  canOverride: boolean
  onClose: () => void
  onChanged: () => void
}) {
  const base = `/api/projects/${encodeURIComponent(projectId)}/items/${kind}/${encodeURIComponent(ponderId)}`
  const [tab, setTab] = useState<Tab>('notes')
  const [error, setError] = useState('')
  const [notes, setNotes] = useState<Note[]>([])
  const [text, setText] = useState('')
  const [terms, setTerms] = useState<Term[]>([])
  const [ontologies, setOntologies] = useState<{ id: string; loaded: boolean }[]>([])
  const [ontology, setOntology] = useState('')
  const [q, setQ] = useState('')
  const [hits, setHits] = useState<Suggestion[]>([])
  const [rating, setRating] = useState('Moderate')
  const [rationale, setRationale] = useState('')
  const [saved, setSaved] = useState('')

  const fail = (e: unknown) => setError(apiError(e))
  const loadNotes = useCallback(() => axios.get(`${base}/notes`)
    .then((r) => setNotes(r.data?.notes ?? [])).catch(fail), [base])
  const loadTerms = useCallback(() => axios.get(`${base}/terms`)
    .then((r) => setTerms(r.data?.terms ?? [])).catch(fail), [base])

  useEffect(() => {
    void loadNotes(); void loadTerms()
    axios.get('/api/annotate/ontologies').then((r) => {
      const list = r.data?.ontologies ?? []
      setOntologies(list)
      setOntology((cur) => cur || list.find((o: { loaded: boolean }) => o.loaded)?.id || list[0]?.id || '')
    }).catch(fail)
  }, [loadNotes, loadTerms])

  // Autocomplete: the server ranks; two characters are enough to ask.
  useEffect(() => {
    if (!ontology || q.trim().length < 2) { setHits([]); return }
    let live = true
    axios.get('/api/annotate/suggest', { params: { ontology, q: q.trim() } })
      .then((r) => { if (live) setHits(r.data?.suggestions ?? []) })
      .catch(() => { if (live) setHits([]) })
    return () => { live = false }
  }, [ontology, q])

  async function act(fn: () => Promise<unknown>, msg = '') {
    setError(''); setSaved('')
    try { await fn(); setSaved(msg); onChanged() } catch (e) { fail(e) }
  }

  const tabBtn = (t: Tab, label: string) => (
    <button role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
      style={{ fontWeight: tab === t ? 700 : 400, marginRight: 8 }}>{label}</button>
  )

  return (
    <SidePanel title="Annotate" subtitle={title} onClose={onClose}>
      <div role="tablist" style={{ marginBottom: 12 }}>
        {tabBtn('notes', 'Notes')}{tabBtn('terms', 'Ontology terms')}{tabBtn('override', 'Rating override')}
      </div>
      {error && <div role="alert" style={{ color: '#8d3621', fontSize: 13 }}>{error}</div>}
      {saved && <div role="status" style={{ color: '#3a6b3a', fontSize: 13 }}>{saved}</div>}

      {tab === 'notes' && (
        <div>
          {notes.length === 0 && <p style={{ fontSize: 13 }}>No notes yet.</p>}
          {notes.map((n) => (
            <div key={n.id} data-testid="note" style={{ borderBottom: '1px solid #e9ebe6',
              padding: '6px 0', fontSize: 13, whiteSpace: 'pre-wrap' }}>
              {n.text}
              <div>
                <button onClick={() => act(async () => {
                  await axios.delete(`${base}/notes/${encodeURIComponent(n.id)}`); await loadNotes()
                })}>Delete</button>
              </div>
            </div>
          ))}
          <label htmlFor="note-text" style={{ fontSize: 12.5, fontWeight: 600 }}>New note</label>
          <textarea id="note-text" rows={3} value={text} onChange={(e) => setText(e.target.value)}
            style={{ display: 'block', width: '100%' }} />
          <button disabled={!text.trim()} onClick={() => act(async () => {
            await axios.post(`${base}/notes`, { text: text.trim() }); setText(''); await loadNotes()
          }, 'Note added.')}>Add note</button>
        </div>
      )}

      {tab === 'terms' && (
        <div>
          {terms.map((t) => (
            <div key={t.curie} data-testid="term" style={{ fontSize: 13, padding: '3px 0' }}>
              <code>{t.curie}</code> {t.label}{' '}
              <button aria-label={`Remove ${t.curie}`} onClick={() => act(async () => {
                await axios.delete(`${base}/terms/${encodeURIComponent(t.curie)}`); await loadTerms()
              })}>×</button>
            </div>
          ))}
          <label htmlFor="term-ontology" style={{ fontSize: 12.5, fontWeight: 600 }}>Ontology</label>
          <select id="term-ontology" value={ontology} onChange={(e) => setOntology(e.target.value)}
            style={{ display: 'block', marginBottom: 8 }}>
            {ontologies.map((o) => (
              <option key={o.id} value={o.id}>{o.id}{o.loaded ? '' : ' (not loaded)'}</option>
            ))}
          </select>
          <label htmlFor="term-q" style={{ fontSize: 12.5, fontWeight: 600 }}>Find a term</label>
          <input id="term-q" value={q} onChange={(e) => setQ(e.target.value)} autoComplete="off"
            style={{ display: 'block', width: '100%' }} />
          <ul style={{ listStyle: 'none', padding: 0 }}>
            {hits.map((h) => (
              <li key={h.curie}>
                <button onClick={() => act(async () => {
                  await axios.post(`${base}/terms`, { ontology, curie: h.curie })
                  setQ(''); setHits([]); await loadTerms()
                }, 'Term added.')}>{h.label} <code>{h.curie}</code></button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {tab === 'override' && (kind !== 'ke' && canOverride ? (
        <div>
          <p style={{ fontSize: 12.5 }}>
            Replaces the overall rating until released. It survives reassessment, and the
            rationale is shown with it.
          </p>
          <label htmlFor="ov-rating" style={{ fontSize: 12.5, fontWeight: 600 }}>Overall rating</label>
          <select id="ov-rating" value={rating} onChange={(e) => setRating(e.target.value)}
            style={{ display: 'block', marginBottom: 8 }}>
            {RATINGS.map((r) => <option key={r}>{r}</option>)}
          </select>
          <label htmlFor="ov-why" style={{ fontSize: 12.5, fontWeight: 600 }}>Rationale</label>
          <textarea id="ov-why" rows={3} value={rationale} onChange={(e) => setRationale(e.target.value)}
            style={{ display: 'block', width: '100%' }} />
          <button disabled={!rationale.trim()} onClick={() => act(async () => {
            // A KER override is stored on its assessment; an AOP's on the AOP
            // (its one rated topic, essentiality). A KE has no rating.
            await (kind === 'aop'
              ? axios.post(`/api/aop/${encodeURIComponent(evalId)}/override`,
                { rating, rationale: rationale.trim() })
              : axios.post(`/api/evaluation/${encodeURIComponent(evalId)}/override`,
                { consideration_key: 'overall', rating, rationale: rationale.trim() }))
            setRationale('')
          }, 'Override saved.')}>Save override</button>
        </div>
      ) : (
        <p style={{ fontSize: 13 }}>
          {kind === 'ke'
            ? 'A key event has no rating. Override the KER or AOP assessment it feeds.'
            : 'Overriding a rating needs assessment rights in this project.'}
        </p>
      ))}
    </SidePanel>
  )
}
