/**
 * Privacy and delete for one KER assessment, key event assessment or AOP, drawn
 * on that item's own page.
 *
 * Private means only members of the item's projects can see it. Shared follows
 * the project's own setting. The server decides who may change either: a project
 * owner, the person who made the item, or an administrator. Everyone else sees
 * the state and no buttons. Delete removes this item only; the sentence on the
 * confirmation says what stays.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'
import { apiError } from '../session'

export type ItemKind = 'evaluation' | 'ke_eval' | 'aop_eval'

/** What each kind deletes and what it leaves, in the words of the confirmation. */
export const DELETE_TEXT: Record<ItemKind, { noun: string; leaves: string }> = {
  evaluation: {
    noun: 'KER assessment',
    leaves: 'Key events and AOPs stay. An AOP that listed this relationship keeps it, shown as not yet assessed. '
      + 'The statements it found stay in the Evidence bank.',
  },
  ke_eval: {
    noun: 'key event assessment',
    leaves: 'KER assessments and AOPs stay, even those that contain this key event.',
  },
  aop_eval: {
    noun: 'AOP',
    leaves: 'Its KER assessments and key events stay and can be used again.',
  },
}

const VISIBILITY_PATH: Record<ItemKind, (id: string) => string> = {
  evaluation: (id) => `/api/evaluation/${encodeURIComponent(id)}/visibility`,
  ke_eval: (id) => `/api/ke-eval/${encodeURIComponent(id)}/visibility`,
  aop_eval: (id) => `/api/aop/${encodeURIComponent(id)}/visibility`,
}

const btn: React.CSSProperties = {
  fontSize: 12, padding: '4px 10px', borderRadius: 6, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}

export default function ItemControls({ kind, id, onDeleted }: {
  kind: ItemKind
  id: string
  /** Called after the server confirms the delete. */
  onDeleted: () => void
}) {
  const [state, setState] = useState<{ can_manage: boolean; visibility: string } | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const text = DELETE_TEXT[kind]

  useEffect(() => {
    let live = true
    setState(null)
    axios.get(`/api/items/${kind}/${encodeURIComponent(id)}`)
      .then((r) => { if (live) setState(r.data) })
      .catch(() => { if (live) setState(null) })
    return () => { live = false }
  }, [kind, id])

  if (!state) return null
  const isPrivate = state.visibility === 'private'

  async function togglePrivacy() {
    setBusy(true); setError('')
    try {
      const next = isPrivate ? 'inherit' : 'private'
      await axios.patch(VISIBILITY_PATH[kind](id), { visibility: next })
      setState((s) => (s ? { ...s, visibility: next } : s))
    } catch (e) { setError(apiError(e, 'The change was refused.')) } finally { setBusy(false) }
  }

  async function remove() {
    setBusy(true); setError('')
    try {
      await axios.delete(`/api/items/${kind}/${encodeURIComponent(id)}`)
      onDeleted()
    } catch (e) { setError(apiError(e, 'The delete was refused.')); setBusy(false) }
  }

  return (
    <div data-testid="item-controls" style={{
      display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap',
      padding: '6px 1.5rem', borderBottom: '1px solid #e4e5e0', background: '#fcfcfb',
      fontSize: 12, color: '#4b5157',
    }}>
      <span data-testid="item-privacy">
        {isPrivate ? 'Private: only members of its projects can see this.'
          : 'Shared: follows its project’s setting.'}
      </span>
      {state.can_manage && (
        <>
          <button type="button" style={btn} disabled={busy} onClick={() => void togglePrivacy()}>
            {isPrivate ? 'Make shared' : 'Make private'}
          </button>
          {!confirming && (
            <button type="button" style={{ ...btn, color: '#8a2b2b', borderColor: '#d9b4b4' }}
                    onClick={() => setConfirming(true)}>Delete this {text.noun}</button>
          )}
        </>
      )}
      {confirming && (
        <span role="alertdialog" aria-label={`Confirm delete of this ${text.noun}`}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <span>Deletes this {text.noun} only. {text.leaves}</span>
          <button type="button" disabled={busy} onClick={() => void remove()}
                  style={{ ...btn, background: '#8a2b2b', color: 'white', borderColor: '#8a2b2b' }}>
            Delete</button>
          <button type="button" disabled={busy} style={btn} onClick={() => setConfirming(false)}>
            Cancel</button>
        </span>
      )}
      {error && <span role="alert" style={{ color: '#8a2b2b' }}>{error}</span>}
    </div>
  )
}
