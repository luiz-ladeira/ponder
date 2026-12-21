/**
 * The right-hand panel that edits one key event's annotations.
 *
 * Annotations only: the level, the organ term, the cell term and ontology
 * terms. There is no field for a title, a description or any other text, so
 * this panel cannot change what the key event says. The server writes the edit
 * to the key event's own entry as well as to this AOP, so the KE workspace and
 * every other AOP that uses the event show it too.
 */
import { useEffect, useRef, useState } from 'react'
import { apiError } from '../../session'
import { saveKeAnnotations } from '../../aop/api'
import { BIOLOGICAL_LEVELS, type AopKeyEvent } from '../../aop/types'

interface TermRow { ontology: string; curie: string }

const field: React.CSSProperties = {
  display: 'block', width: '100%', boxSizing: 'border-box', fontSize: 12.5, padding: '4px 6px',
  border: '1px solid #c9ccc6', borderRadius: 5, background: 'white', color: '#1f2328',
}
const label: React.CSSProperties = {
  display: 'block', fontSize: 12, color: '#3f464c', fontWeight: 600, marginTop: 10, marginBottom: 3,
}

export default function KeAnnotationPanel({ aopEvalId, ke, onSaved, onClose }: {
  aopEvalId: string
  ke: AopKeyEvent
  /** The server accepted the edit; the caller reads the record again. */
  onSaved: () => void | Promise<void>
  onClose: () => void
}) {
  const [level, setLevel] = useState<string>(ke.level ?? '')
  const [organ, setOrgan] = useState(ke.organ_term ?? '')
  const [cell, setCell] = useState(ke.cell_term ?? '')
  const [terms, setTerms] = useState<TermRow[]>([])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const name = ke.short_name || ke.title
  const panel = useRef<HTMLElement>(null)

  // Focus moves into the panel on open and returns to the opener (the Edit button) on close.
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    panel.current?.querySelector<HTMLElement>('select, input, button')?.focus()
    return () => { if (opener?.isConnected) opener.focus() }
  }, [])

  const setTerm = (i: number, part: Partial<TermRow>) =>
    setTerms((rows) => rows.map((r, k) => (k === i ? { ...r, ...part } : r)))

  const save = async () => {
    // Only what changed is sent: an omitted field is left alone by the server.
    const body: Record<string, unknown> = {}
    if (level !== (ke.level ?? '')) body.level = level
    if (organ !== (ke.organ_term ?? '')) body.organ_term = organ
    if (cell !== (ke.cell_term ?? '')) body.cell_term = cell
    const wanted = terms.filter((t) => t.ontology.trim() && t.curie.trim())
    if (wanted.length > 0) {
      body.terms = wanted.map((t) => ({ ontology: t.ontology.trim(), curie: t.curie.trim() }))
    }
    if (Object.keys(body).length === 0) { onClose(); return }
    setSaving(true)
    setError(null)
    try {
      await saveKeAnnotations(aopEvalId, ke.id, body)
      await onSaved()
      onClose()
    } catch (e) {
      setError(apiError(e, 'The annotations could not be saved.'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <aside
      ref={panel}
      onKeyDown={(e) => { if (e.key === 'Escape') onClose() }}
      aria-label={`Edit annotations for ${name}`}
      data-testid="ke-annotation-panel"
      style={{
        width: 300, flexShrink: 0, boxSizing: 'border-box', padding: '12px 14px',
        border: '1px solid #e4e5e0', borderRadius: 9, background: '#fcfcfb',
        alignSelf: 'flex-start', position: 'sticky', top: 12,
      }}
    >
      <h3 style={{ fontSize: 14, margin: '0 0 2px' }}>Edit annotations</h3>
      <p style={{ fontSize: 12, color: '#6b7178', margin: 0, lineHeight: 1.5 }}>{name}</p>
      <p style={{ fontSize: 11.5, color: '#6b7178', margin: '6px 0 0', lineHeight: 1.5 }}>
        Annotations only. The key event&apos;s text is not edited here, and a change applies to
        the key event&apos;s own page too.
      </p>

      <label style={label} htmlFor="ke-ann-level">Biological level</label>
      <select id="ke-ann-level" value={level} onChange={(e) => setLevel(e.target.value)} style={field}>
        {!ke.level && <option value="">No level</option>}
        {BIOLOGICAL_LEVELS.map((l) => <option key={l} value={l}>{l}</option>)}
      </select>

      <label style={label} htmlFor="ke-ann-organ">Organ term</label>
      <input id="ke-ann-organ" value={organ} onChange={(e) => setOrgan(e.target.value)} style={field} />

      <label style={label} htmlFor="ke-ann-cell">Cell term</label>
      <input id="ke-ann-cell" value={cell} onChange={(e) => setCell(e.target.value)} style={field} />

      <fieldset style={{ border: 0, padding: 0, margin: '10px 0 0' }}>
        <legend style={{ ...label, marginTop: 0 }}>Ontology terms</legend>
        <p style={{ fontSize: 11.5, color: '#6b7178', margin: '0 0 6px', lineHeight: 1.5 }}>
          Terms listed here become the complete set for this key event. Leave the list empty to
          keep the current terms.
        </p>
        {terms.map((t, i) => (
          <div key={i} style={{ display: 'flex', gap: 6, marginBottom: 6 }}>
            <input
              aria-label={`Ontology ${i + 1}`} placeholder="GO" value={t.ontology}
              onChange={(e) => setTerm(i, { ontology: e.target.value })}
              style={{ ...field, width: 70 }}
            />
            <input
              aria-label={`Term identifier ${i + 1}`} placeholder="GO:0006915" value={t.curie}
              onChange={(e) => setTerm(i, { curie: e.target.value })} style={field}
            />
            <button
              type="button" aria-label={`Remove term ${i + 1}`}
              onClick={() => setTerms((rows) => rows.filter((_, k) => k !== i))}
              style={{ fontSize: 12, border: '1px solid #c9ccc6', background: 'white', borderRadius: 5 }}
            >×</button>
          </div>
        ))}
        <button
          type="button"
          onClick={() => setTerms((rows) => [...rows, { ontology: '', curie: '' }])}
          style={{ fontSize: 12, border: '1px solid #c9ccc6', background: 'white', borderRadius: 5, padding: '3px 9px' }}
        >Add a term</button>
      </fieldset>

      {error && (
        <div role="alert" style={{
          marginTop: 10, padding: '7px 10px', background: '#f3d0c3', border: '1px solid #e8b89a',
          borderRadius: 8, color: '#8d3621', fontSize: 12.5, lineHeight: 1.5,
        }}>{error}</div>
      )}

      <div style={{ display: 'flex', gap: 8, marginTop: 14 }}>
        <button
          type="button" onClick={() => void save()} disabled={saving}
          style={{
            fontSize: 12.5, padding: '4px 14px', borderRadius: 5, background: '#3f464c',
            color: 'white', border: '1px solid #3f464c', cursor: saving ? 'default' : 'pointer',
          }}
        >{saving ? 'Saving…' : 'Save'}</button>
        <button
          type="button" onClick={onClose}
          style={{ fontSize: 12.5, padding: '4px 14px', borderRadius: 5, background: 'white',
            color: '#3f464c', border: '1px solid #c9ccc6', cursor: 'pointer' }}
        >Close</button>
      </div>
    </aside>
  )
}
