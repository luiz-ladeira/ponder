/**
 * The edit dialog used by the two database screens in the console.
 *
 * Deliberately modal, and deliberately hard to leave by accident: no
 * backdrop click. It closes on Save or on Cancel, because the things edited
 * here — which project an assessment belongs to, whether a statement may be
 * reused — are not the kind of change to lose to a stray click outside the
 * box. Removal lives in the same dialog, below a divider, behind its own
 * two-step confirmation.
 *
 * Keyboard (UX-08, through `useDialog`): focus moves in on open, Tab cycles
 * inside, focus returns to the opener. Escape is the keyboard's Cancel, so it
 * cancels only when the caller has said nothing changed (`dirty === false`)
 * and is ignored while saving or when there may be unsaved edits; Cancel is
 * then the explicit way out, which keeps the no-stray-loss rule above.
 */
import { useState } from 'react'
import { useDialog } from './useDialog'

const INK = '#1f2328'
const MUTED = '#6b7178'
const PRIMARY = '#3f464c'

const btn: React.CSSProperties = {
  fontSize: 13, padding: '7px 14px', borderRadius: 8, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
const primaryBtn: React.CSSProperties = {
  ...btn, background: PRIMARY, color: 'white', borderColor: PRIMARY, fontWeight: 600,
}

export default function AdminEditModal({
  title, subtitle, children, onSave, onCancel, saving, dirty,
  removeLabel, removeConsequence, removeAck, onRemove, error,
}: {
  title: string
  subtitle?: string
  children: React.ReactNode
  onSave: () => void
  onCancel: () => void
  saving?: boolean
  /** Save is offered only when something actually changed. */
  dirty?: boolean
  removeLabel?: string
  removeConsequence?: string
  /** When set, the remove button stays off until this checkbox statement is ticked. */
  removeAck?: string
  onRemove?: () => void
  error?: string
}) {
  const [armed, setArmed] = useState(false)
  const [acked, setAcked] = useState(false)
  const dialog = useDialog<HTMLDivElement>({
    onDismiss: () => { if (dirty === false && !saving) onCancel() },
  })
  return (
    <div
      ref={dialog.ref}
      onKeyDown={dialog.onKeyDown}
      tabIndex={-1}
      role="dialog"
      aria-modal="true"
      aria-label={title}
      style={{
        position: 'fixed', inset: 0, zIndex: 2200, background: 'rgba(31,35,40,0.55)',
        display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '2rem',
        outline: 'none',
      }}
    >
      <div style={{
        background: 'white', borderRadius: 14, width: 'min(620px, 100%)',
        maxHeight: '86vh', overflowY: 'auto', color: INK,
        boxShadow: '0 24px 70px rgba(0,0,0,0.35)', padding: '22px 24px 20px',
      }}>
        <h2 style={{ fontSize: 17, margin: '0 0 4px' }}>{title}</h2>
        {subtitle && (
          <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 16px', lineHeight: 1.6 }}>
            {subtitle}
          </p>
        )}

        {error && (
          <div style={{
            background: '#f3d0c3', border: '1px solid #f3cdbd', color: '#8d3621',
            borderRadius: 8, padding: '9px 12px', fontSize: 13, margin: '0 0 14px',
            lineHeight: 1.5,
          }}>{error}</div>
        )}

        {children}

        {onRemove && (
          <div style={{ marginTop: 20, paddingTop: 15, borderTop: '1px solid #f6f7f4' }}>
            <div style={{
              fontSize: 11, fontWeight: 700, color: '#8d3621', letterSpacing: '0.05em',
              textTransform: 'uppercase', marginBottom: 7,
            }}>Remove</div>
            {!armed ? (
              <button style={{ ...btn, color: '#8d3621', borderColor: '#f3cdbd' }}
                      disabled={saving} onClick={() => setArmed(true)}>
                {removeLabel || 'Exclude'}
              </button>
            ) : (
              <div style={{
                background: '#f3d0c3', border: '1px solid #f3cdbd', borderRadius: 9,
                padding: '11px 13px',
              }}>
                <div style={{ fontSize: 12.5, color: '#8d3621', lineHeight: 1.55,
                              marginBottom: 10, whiteSpace: 'pre-line' }}>
                  {removeConsequence || 'This cannot be undone.'}
                </div>
                {removeAck && (
                  <label style={{ display: 'flex', gap: 8, alignItems: 'flex-start',
                                  fontSize: 12.5, color: '#8d3621', marginBottom: 10 }}>
                    <input type="checkbox" checked={acked}
                           onChange={(e) => setAcked(e.target.checked)} />
                    <span>{removeAck}</span>
                  </label>
                )}
                <div style={{ display: 'flex', gap: 8 }}>
                  <button style={btn} disabled={saving}
                          onClick={() => { setArmed(false); setAcked(false) }}>Keep it</button>
                  <button style={{ ...btn, background: '#8d3621', color: 'white',
                                   borderColor: '#8d3621', fontWeight: 600 }}
                          disabled={saving || (!!removeAck && !acked)} onClick={onRemove}>
                    Yes, remove permanently
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        <div style={{
          display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 22,
          paddingTop: 15, borderTop: '1px solid #f6f7f4',
        }}>
          <button style={btn} disabled={saving} onClick={onCancel}>Cancel</button>
          <button style={primaryBtn} disabled={saving || dirty === false}
                  title={dirty === false ? 'Nothing has changed' : undefined}
                  onClick={onSave}>
            {saving ? 'Saving…' : 'Save'}
          </button>
        </div>
      </div>
    </div>
  )
}

/**
 * A checklist. An assessment can be available in several projects at once,
 * so these are genuine multi-select checkboxes: ticking a second one does
 * not clear the first.
 *
 * Unticking the last one is refused in the dialog rather than here — the
 * control should not silently resist a click; the Save does, with a reason.
 */
export function ProjectChecklist({ options, value, onToggle, note }: {
  options: { id: string; label: string; hint?: string }[]
  value: string[]
  onToggle: (id: string) => void
  note?: string
}) {
  return (
    <div>
      <div style={{
        border: '1px solid #e4e5e0', borderRadius: 9, maxHeight: 240,
        overflowY: 'auto',
      }}>
        {options.map((o) => {
          const on = value.includes(o.id)
          return (
            <label key={o.id} style={{
              display: 'flex', gap: 10, alignItems: 'flex-start', cursor: 'pointer',
              padding: '9px 12px', borderBottom: '1px solid #fcfcfb',
              background: on ? '#f0f1ee' : 'white',
            }}>
              <input type="checkbox" checked={on} style={{ marginTop: 2 }}
                     onChange={() => onToggle(o.id)} />
              <span>
                <span style={{ fontSize: 13.5, color: INK }}>{o.label}</span>
                {o.hint && (
                  <span style={{ fontSize: 11.5, color: MUTED, display: 'block' }}>
                    {o.hint}
                  </span>
                )}
              </span>
            </label>
          )
        })}
      </div>
      {note && (
        <div style={{ fontSize: 11.5, color: MUTED, marginTop: 7, lineHeight: 1.5 }}>
          {note}
        </div>
      )}
    </div>
  )
}

/** Single-choice variant, kept for anywhere that genuinely allows one. */
export function SingleChoiceChecklist({ options, value, onChange, note }: {
  options: { id: string; label: string; hint?: string }[]
  value: string
  onChange: (id: string) => void
  note?: string
}) {
  return (
    <div>
      <div style={{
        border: '1px solid #e4e5e0', borderRadius: 9, maxHeight: 220,
        overflowY: 'auto',
      }}>
        {options.map((o) => (
          <label key={o.id} style={{
            display: 'flex', gap: 10, alignItems: 'flex-start', cursor: 'pointer',
            padding: '9px 12px', borderBottom: '1px solid #fcfcfb',
            background: value === o.id ? '#f0f1ee' : 'white',
          }}>
            <input type="checkbox" checked={value === o.id} style={{ marginTop: 2 }}
                   onChange={() => onChange(o.id)} />
            <span>
              <span style={{ fontSize: 13.5, color: INK }}>{o.label}</span>
              {o.hint && (
                <span style={{ fontSize: 11.5, color: MUTED, display: 'block' }}>
                  {o.hint}
                </span>
              )}
            </span>
          </label>
        ))}
      </div>
      {note && (
        <div style={{ fontSize: 11.5, color: MUTED, marginTop: 7, lineHeight: 1.5 }}>
          {note}
        </div>
      )}
    </div>
  )
}
