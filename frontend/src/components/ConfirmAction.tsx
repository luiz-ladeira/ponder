/**
 * Deletion and other hard-to-undo actions in two deliberate steps.
 *
 * The first click only arms the action: the button is replaced by a panel that
 * names the item and says what will happen. The second click does it. Focus
 * lands on Cancel, and Escape cancels, so the safe answer is the one the
 * keyboard reaches first. A browser `confirm()` cannot say which row it refers
 * to and cannot be styled or tested, so nothing in the application uses one.
 */
import { useEffect, useRef, useState, type CSSProperties } from 'react'

const btn: CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}

/** The armed half: what will happen, Cancel, confirm. Never wider than its container. */
export function ConfirmPanel({ question, consequence, confirmLabel, cancelLabel = 'Cancel', confirmDisabled,
  busy, block, onCancel, onConfirm }: {
  question: string
  consequence?: string
  confirmLabel: string
  cancelLabel?: string
  /** Keeps the confirm button off, e.g. until an acknowledgement is ticked. */
  confirmDisabled?: boolean
  busy?: boolean
  /** A full-width row, rather than a note that sits where the button was. */
  block?: boolean
  onCancel: () => void
  onConfirm: () => void
}) {
  const cancel = useRef<HTMLButtonElement>(null)
  useEffect(() => { cancel.current?.focus() }, [])
  return (
    <div role="alertdialog" aria-label={question}
      onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); onCancel() } }}
      style={{
        display: block ? 'flex' : 'inline-flex', alignItems: 'center', gap: 8, flexWrap: 'wrap',
        background: '#f3d0c3', border: '1px solid #f3cdbd', borderRadius: 8,
        padding: '6px 10px', boxSizing: 'border-box', maxWidth: '100%',
        width: block ? undefined : 300, whiteSpace: 'normal', verticalAlign: 'top',
      }}>
      <span style={{ fontSize: 12.5, color: '#8d3621', maxWidth: block ? 560 : 420,
                     lineHeight: 1.45, flex: '1 1 220px', minWidth: 0 }}>
        {question}{consequence ? ` ${consequence}` : ''}
      </span>
      <span style={{ display: 'inline-flex', gap: 8 }}>
        <button ref={cancel} type="button" style={btn} disabled={busy} onClick={onCancel}>{cancelLabel}</button>
        <button type="button" disabled={busy || confirmDisabled} onClick={onConfirm}
          style={{ ...btn, background: '#8d3621', color: 'white', borderColor: '#8d3621', fontWeight: 600 }}>
          {confirmLabel}
        </button>
      </span>
    </div>
  )
}

export default function ConfirmAction({ label, ariaLabel, question, consequence,
  confirmLabel = 'Yes, remove', busy = false, block, triggerStyle, onConfirm }: {
  label: string
  /** The button's accessible name, when the visible word is not enough on its own. */
  ariaLabel?: string
  /** Names the item: "Remove key event 12 from this AOP?". */
  question: string
  consequence?: string
  confirmLabel?: string
  busy?: boolean
  block?: boolean
  /** Replaces the red trigger, for an action that is costly rather than destructive. */
  triggerStyle?: CSSProperties
  onConfirm: () => void
}) {
  const [armed, setArmed] = useState(false)
  if (!armed) {
    return (
      <button type="button" aria-label={ariaLabel} disabled={busy} onClick={() => setArmed(true)}
        style={triggerStyle ?? { ...btn, color: '#8d3621', borderColor: '#f3cdbd' }}>{label}</button>
    )
  }
  return (
    <ConfirmPanel question={question} consequence={consequence} confirmLabel={confirmLabel}
      busy={busy} block={block}
      onCancel={() => setArmed(false)}
      onConfirm={() => { setArmed(false); onConfirm() }} />
  )
}
