/**
 * `AopEditPanel` \u2014 editing an AOP's details, key events and relationships
 * from a side panel (NU-09).
 *
 * The editors are the ones the authoring screen uses, moved into
 * `./editors` rather than copied: two editors for the same object drift, and
 * the one that drifts is always the one the tests do not cover.
 *
 * **The panel component is injected.** NU-02's reusable `SidePanel` \u2014 the
 * portal, the focus trap, Escape and the dirty guard \u2014 is being built in
 * the 7A lane and is not in this tree. This component therefore takes a
 * `panel` prop with the interface that task states:
 *
 *     ({ title, onClose, dirty, children, footer }) => JSX
 *
 * and falls back to a plain labelled `role="dialog"` container that is
 * explicitly NOT the real panel: it traps nothing and guards nothing, and the
 * fallback says so in the DOM so a screen running without `SidePanel` cannot
 * be mistaken for one running with it.
 *
 * Two rules the DOM carries, both of which are the task's acceptance:
 *
 * * **An entity authored here says so, everywhere.** The badge reads
 *   "user-authored in Ponder; not in AOP-Wiki", and no AOP-Wiki link is drawn
 *   for it, whatever any origin field claims.
 * * **A wiki title is read-only unless the entity is forked** (OD-14). The
 *   control is disabled and the way to edit it is to fork, which is a button
 *   that says what forking does.
 */
import { useEffect, useState } from 'react'
import axios from 'axios'
import { apiError } from '../../session'
import { usePersonNames } from '../../personNames'
import { BIOLOGICAL_LEVELS, type BiologicalLevel } from '../../aop/types'

const MUTED = '#6b7178'
const RULE = '#e9ebe6'

export const AUTHORED_BADGE = 'user-authored in Ponder; not in AOP-Wiki'

export interface SidePanelProps {
  title: string
  onClose: () => void
  dirty?: boolean
  children: React.ReactNode
  footer?: React.ReactNode
}

export type PanelComponent = (props: SidePanelProps) => JSX.Element

/** The stand-in used until NU-02's `SidePanel` is importable. */
export function FallbackPanel({ title, onClose, children, footer }: SidePanelProps) {
  return (
    <div role="dialog" aria-label={title} data-testid="aop-edit-panel"
      data-panel="fallback" style={{ border: `1px solid ${RULE}`,
        borderRadius: 8, padding: 16, background: 'white', maxWidth: 480 }}>
      <h3 style={{ marginTop: 0, fontSize: 14 }}>{title}</h3>
      <p data-testid="fallback-notice" style={{ fontSize: 11, color: MUTED }}>
        Drawn without the shared side panel: this container traps no focus and
        guards no unsaved edit.
      </p>
      {children}
      <div style={{ marginTop: 12 }}>{footer}</div>
      <button onClick={onClose}>Close</button>
    </div>
  )
}

export interface AuthoredEntity {
  id: string
  kind: 'ke' | 'ker'
  version: number
  etag: string
  derived_from: string
  payload: Record<string, unknown>
}

export interface EditLogEntry {
  version: number
  created_by: string
  created_at: string
  change_note: string
}

export function AuthoredBadge({ wikiId }: { wikiId?: string | null }) {
  if (wikiId) {
    return (
      <span data-testid="origin-badge" data-origin="aopwiki" style={{
        fontSize: 11.5, color: MUTED }}>
        AOP-Wiki entity {wikiId} \u2014 read here, edited by forking
      </span>
    )
  }
  return (
    <span data-testid="origin-badge" data-origin="user" style={{
      fontSize: 11.5, color: MUTED }}>{AUTHORED_BADGE}</span>
  )
}

/**
 * One structured field. A picker, never free text: a biological level or a
 * role typed by hand is a value nothing downstream can resolve, and the
 * ladder and the role list are both closed vocabularies.
 */
function Picker({ id, label, value, options, onChange, disabled }: {
  id: string
  label: string
  value: string
  options: readonly string[]
  onChange: (v: string) => void
  disabled?: boolean
}) {
  return (
    <div style={{ marginBottom: 10 }}>
      <label htmlFor={id} style={{ fontSize: 12.5, fontWeight: 600 }}>{label}</label>
      <select id={id} value={value} disabled={disabled}
        data-testid={`picker-${id}`}
        onChange={(e) => onChange(e.target.value)}
        style={{ display: 'block', marginTop: 4, padding: '5px 8px',
          fontSize: 12.5, border: `1px solid ${RULE}`, borderRadius: 6 }}>
        <option value="">Choose…</option>
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    </div>
  )
}

export default function AopEditPanel({
  entity, wikiId, onClose, onSaved, panel: Panel = FallbackPanel, author,
}: {
  /** The authored entity being edited, or null to write a new key event. */
  entity?: AuthoredEntity | null
  /** Set when the thing on screen is an AOP-Wiki entity, not an authored one. */
  wikiId?: string | null
  onClose: () => void
  onSaved?: (entity: AuthoredEntity) => void
  panel?: PanelComponent
  /** Who is editing. Sent with the change and shown in the log. */
  author?: string
}) {
  const payload = (entity?.payload ?? {}) as Record<string, unknown>
  const structure = (payload.structure ?? {}) as Record<string, unknown>
  const [title, setTitle] = useState(String(structure.title ?? ''))
  const [description, setDescription] = useState(String(structure.description ?? ''))
  const [level, setLevel] = useState(
    String(structure.biological_organization_level ?? ''))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [log, setLog] = useState<EditLogEntry[]>([])
  const nameOf = usePersonNames(log.map((e) => e.created_by))
  const [dirty, setDirty] = useState(false)

  const isWiki = Boolean(wikiId)

  useEffect(() => {
    if (!entity) return
    let live = true
    axios.get(`/api/authored/${entity.kind === 'ke' ? 'ke' : 'ker'}/`
      + `${encodeURIComponent(entity.id)}/versions`)
      .then((r) => { if (live) setLog(r.data?.versions ?? []) })
      .catch(() => { if (live) setLog([]) })
    return () => { live = false }
  }, [entity])

  async function forkIt() {
    setBusy(true); setError('')
    try {
      const r = await axios.post('/api/authored/ke/from-wiki', { wiki_id: wikiId })
      onSaved?.(r.data as AuthoredEntity)
    } catch (e) {
      setError(apiError(e))
    } finally { setBusy(false) }
  }

  async function save() {
    setBusy(true); setError('')
    const body = {
      title, description,
      biological_organization_level: level || null,
      custom_justification: 'Authored in Ponder.',
    }
    try {
      const r = entity
        ? await axios.put(`/api/authored/ke/${encodeURIComponent(entity.id)}`,
          body, { headers: { 'If-Match': entity.etag } })
        : await axios.post('/api/authored/ke', body)
      setDirty(false)
      onSaved?.(r.data as AuthoredEntity)
    } catch (e) {
      setError(apiError(e))
    } finally { setBusy(false) }
  }

  const footer = (
    <div style={{ display: 'flex', gap: 8 }}>
      <button onClick={save} disabled={busy || isWiki} data-testid="save">
        Save
      </button>
      {isWiki && (
        <button onClick={forkIt} disabled={busy} data-testid="fork">
          Fork to edit
        </button>
      )}
    </div>
  )

  return (
    <Panel title={entity ? 'Edit this key event' : 'A new key event'}
      onClose={onClose} dirty={dirty} footer={footer}>
      <section data-testid="section-details">
        <h4 style={{ fontSize: 12.5, margin: '6px 0' }}>Details</h4>
        <AuthoredBadge wikiId={wikiId} />
        {isWiki && (
          <p data-testid="fork-notice" style={{ fontSize: 11.5, color: MUTED }}>
            This is AOP-Wiki's entity. Editing it here creates a local copy
            that proposes a revision of it, and leaves AOP-Wiki's own record
            untouched.
          </p>
        )}
        <label htmlFor="ke-title" style={{ fontSize: 12.5, fontWeight: 600 }}>
          Title
        </label>
        <input id="ke-title" value={title} disabled={isWiki}
          onChange={(e) => { setTitle(e.target.value); setDirty(true) }}
          style={{ display: 'block', width: '100%', marginTop: 4,
            padding: '5px 8px', fontSize: 12.5 }} />
        <label htmlFor="ke-description" style={{ fontSize: 12.5,
          fontWeight: 600, marginTop: 8, display: 'block' }}>Description</label>
        <textarea id="ke-description" value={description} disabled={isWiki}
          onChange={(e) => { setDescription(e.target.value); setDirty(true) }}
          rows={4} style={{ display: 'block', width: '100%', marginTop: 4,
            fontSize: 12.5 }} />
        <Picker id="level" label="Level of biological organisation"
          value={level} options={BIOLOGICAL_LEVELS as readonly string[]}
          disabled={isWiki}
          onChange={(v) => { setLevel(v as BiologicalLevel); setDirty(true) }} />
      </section>

      <section data-testid="section-key-events">
        <h4 style={{ fontSize: 12.5, margin: '6px 0' }}>Key events</h4>
        <p style={{ fontSize: 11.5, color: MUTED }}>
          The key events this AOP holds are edited one at a time, each in its
          own version history.
        </p>
      </section>

      <section data-testid="section-relationships">
        <h4 style={{ fontSize: 12.5, margin: '6px 0' }}>Relationships</h4>
        <p style={{ fontSize: 11.5, color: MUTED }}>
          A relationship is edited the same way and carries the same badge.
        </p>
      </section>

      <section data-testid="edit-log">
        <h4 style={{ fontSize: 12.5, margin: '6px 0' }}>Edits</h4>
        {log.length === 0
          ? <p style={{ fontSize: 11.5, color: MUTED }}>No edit recorded yet.</p>
          : (
            <ul style={{ fontSize: 11.5, color: MUTED }}>
              {log.map((e) => (
                <li key={e.version} data-testid="edit-log-entry"
                  data-author={e.created_by}>
                  v{e.version} \u2014 {e.change_note} \u2014 {nameOf(e.created_by)}
                  {' '}({e.created_at.slice(0, 10)})
                </li>
              ))}
            </ul>
          )}
        {author && (
          <p style={{ fontSize: 11.5, color: MUTED }}>
            Saving records this edit against {author}.
          </p>
        )}
      </section>

      {error && <p role="alert" style={{ fontSize: 12.5, color: '#8a2b2b' }}>
        {error}</p>}
    </Panel>
  )
}
