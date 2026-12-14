/**
 * Build an AOP here, rather than reading one from AOP-Wiki.
 *
 * The second of the two routes into the workspace, and deliberately a
 * separate screen: loading AOP 17 and composing a pathway nobody has
 * published are different pieces of work, and a mode toggle inside one form
 * makes the second look like a variation of the first.
 *
 * Three rules are enforced here rather than trusted, because each of them is
 * the difference between a pathway that can be checked and one that cannot:
 *
 *  - Every manually entered key event is reconciled against AOP-Wiki before
 *    it can be used. The mechanism is the one CustomKerBuilder already uses —
 *    `/api/ke/search` on typing, each candidate with its own adopt action —
 *    and the reason is the same: re-typing an event that already exists
 *    creates a second entity whose relationships can never be exported
 *    against the authored page, compared with the wiki's own assessment, or
 *    matched by the evidence bank to the same event assessed earlier.
 *    Adopting is a click and nothing else adopts; declining keeps what the
 *    author wrote AND records that a match was offered, because "no match
 *    exists" and "a match was offered and refused" are different claims.
 *  - Adjacency is chosen, never defaulted. The AOP-Wiki XSD makes it
 *    mandatory with no default, and defaulting it to `adjacent` would assert
 *    a topology nobody stated.
 *  - A relationship with a key event authored here has no AOP-Wiki
 *    counterpart. That is said on this screen, before anything is spent, and
 *    not discovered at export time.
 */
import { useState } from 'react'
import { apiError } from '../../session'
import { authorAop, putAopStructure } from '../../aop/api'
import {
  WIKI_INELIGIBLE_NOTICE, kerIsWikiEligible,
  type AopEvaluationRecord, type AuthoredKerLink, type AuthoredKeyEvent,
} from '../../aop/types'
import { OriginMark } from './pills'

import {
  Alert, KeyEventSection, RelationshipSection, card, field,
  keyEventBlockers, legend, primary,
} from './editors'

// Re-exported so the authoring screen stays the import site the tests
// and the rest of the app already use; the code now lives in `editors`.
export { keyEventBlockers }
export type { KeyEventDraft } from './editors'

export default function AopAuthor({ onOpen, onCancel, canAssess }: {
  /** The authored AOP evaluation, ready to open in the workspace. */
  onOpen: (aopEvalId: string) => void
  onCancel: () => void
  canAssess: boolean
}) {
  const [title, setTitle] = useState('')
  const [shortName, setShortName] = useState('')
  const [abstract, setAbstract] = useState('')
  const [background, setBackground] = useState('')
  const [record, setRecord] = useState<AopEvaluationRecord | null>(null)
  const [keyEvents, setKeyEvents] = useState<AuthoredKeyEvent[]>([])
  const [kerLinks, setKerLinks] = useState<AuthoredKerLink[]>([])
  const [creating, setCreating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const create = async () => {
    if (!title.trim()) return
    setCreating(true); setError(null)
    try {
      const r = await authorAop({
        title: title.trim(),
        short_name: shortName.trim() || undefined,
        abstract: abstract.trim() || undefined,
        background: background.trim() || undefined,
      })
      setRecord(r)
    } catch (e) {
      setError(apiError(e, 'The AOP could not be created.'))
    } finally {
      setCreating(false)
    }
  }

  /**
   * Write the structure whole.
   *
   * A relationship names two key events, so a part-applied structure is one
   * that can point at an endpoint which is not there. The screen's state is
   * only replaced by what comes back, so a refused write does not leave the
   * page showing something the server does not hold.
   */
  const save = async (kes: AuthoredKeyEvent[], links: AuthoredKerLink[]) => {
    if (!record) return
    setSaving(true); setError(null)
    try {
      const updated = await putAopStructure(record.id, {
        key_events: kes, ker_links: links,
      })
      setRecord(updated)
      setKeyEvents(kes)
      setKerLinks(links)
    } catch (e) {
      setError(apiError(e, 'The structure could not be saved.'))
    } finally {
      setSaving(false)
    }
  }

  if (!record) {
    return (
      <div style={{ maxWidth: 760, margin: '3rem auto', padding: '0 1rem' }}>
        <h2 style={{ marginBottom: 6, fontSize: '1.5rem' }}>Build a new Adverse Outcome Pathway</h2>
        <p style={{ fontSize: 13, color: '#6b7178', lineHeight: 1.65, marginBottom: 18 }}>
          A pathway composed here, not read from AOP-Wiki. Its key events are still reconciled
          against the wiki one at a time, so an event that already exists is adopted rather than
          duplicated, and each relationship is assessed by the same engine against the same
          rubrics as any other.
        </p>

        {error && <Alert>{error}</Alert>}

        <div style={card}>
          <div style={legend}>The AOP</div>
          <label style={{ display: 'block', marginBottom: 10 }}>
            <span style={{ fontSize: 12, color: '#3f464c' }}>Title</span>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Inhibition of X leads to Y"
              style={{ ...field, marginTop: 3 }}
            />
          </label>
          <label style={{ display: 'block', marginBottom: 10 }}>
            <span style={{ fontSize: 12, color: '#3f464c' }}>Short name (optional)</span>
            <input
              value={shortName}
              onChange={(e) => setShortName(e.target.value)}
              style={{ ...field, marginTop: 3 }}
            />
          </label>
          <label style={{ display: 'block', marginBottom: 10 }}>
            <span style={{ fontSize: 12, color: '#3f464c' }}>Abstract (optional)</span>
            <textarea
              value={abstract}
              onChange={(e) => setAbstract(e.target.value)}
              rows={3}
              style={{ ...field, marginTop: 3, fontFamily: 'inherit', resize: 'vertical' }}
            />
          </label>
          <label style={{ display: 'block', marginBottom: 12 }}>
            <span style={{ fontSize: 12, color: '#3f464c' }}>Background (optional)</span>
            <textarea
              value={background}
              onChange={(e) => setBackground(e.target.value)}
              rows={3}
              style={{ ...field, marginTop: 3, fontFamily: 'inherit', resize: 'vertical' }}
            />
          </label>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              onClick={() => void create()}
              disabled={!title.trim() || creating}
              style={primary(!!title.trim() && !creating)}
            >{creating ? 'Creating…' : 'Create and add key events'}</button>
            <button
              onClick={onCancel}
              style={{
                padding: '0.5rem 1rem', borderRadius: 6, background: '#f6f7f4',
                border: '1px solid #c9ccc6', cursor: 'pointer', fontSize: 13.5,
              }}
            >Back</button>
          </div>
        </div>
      </div>
    )
  }

  const ineligible = kerLinks.filter((l) => !kerIsWikiEligible(l, keyEvents))

  return (
    <div style={{ maxWidth: 860, margin: '2rem auto', padding: '0 1rem 3rem' }}>
      <h2 style={{ marginBottom: 2, fontSize: '1.35rem' }}>{record.title}</h2>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
        <span style={{
          fontSize: 11.5, fontFamily: 'ui-monospace, monospace', color: '#6b7178',
        }}>{record.aop_id}</span>
        <OriginMark origin="user" />
      </div>

      {error && <Alert>{error}</Alert>}
      {saving && <p style={{ fontSize: 12, color: '#6b7178' }}>saving structure…</p>}

      <KeyEventSection
        keyEvents={keyEvents}
        onAdd={(ke) => void save([...keyEvents, ke], kerLinks)}
        onRemove={(id) => void save(
          keyEvents.filter((k) => k.id !== id),
          kerLinks.filter((l) => l.upstream_ke_id !== id && l.downstream_ke_id !== id),
        )}
      />

      <RelationshipSection
        keyEvents={keyEvents}
        kerLinks={kerLinks}
        onAdd={(l) => void save(keyEvents, [...kerLinks, l])}
        onRemove={(i) => void save(keyEvents, kerLinks.filter((_, j) => j !== i))}
      />

      {ineligible.length > 0 && (
        <div data-testid="wiki-ineligible-notice" style={{
          fontSize: 12, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
          borderRadius: 6, padding: '9px 12px', marginBottom: 16, lineHeight: 1.6,
        }}>
          <strong>{ineligible.length} of {kerLinks.length} relationship
          {kerLinks.length === 1 ? '' : 's'} cannot round-trip to AOP-Wiki.</strong>{' '}
          {WIKI_INELIGIBLE_NOTICE}
        </div>
      )}

      <button
        onClick={() => onOpen(record.id)}
        disabled={keyEvents.length === 0 || kerLinks.length === 0}
        title={canAssess ? undefined : 'Assessing a relationship needs assessment rights'}
        style={primary(keyEvents.length > 0 && kerLinks.length > 0)}
      >Open this AOP in the workspace</button>
      {(keyEvents.length === 0 || kerLinks.length === 0) && (
        <p style={{ fontSize: 11.5, color: '#6b7178', marginTop: 6 }}>
          An AOP needs at least one key event and one relationship before there is anything to
          place on the ladder or to assess.
        </p>
      )}
    </div>
  )
}
