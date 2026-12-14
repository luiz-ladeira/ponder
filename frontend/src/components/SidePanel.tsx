/**
 * NU-02 — the one side panel.
 *
 * Every screen that edits one record out of a list had invented its own way
 * of showing the form: an inline row that pushed the table apart, a centred
 * modal, a section that appeared below the fold. A drawer is the shape that
 * fits the task — the list stays on screen and keeps its scroll position, the
 * record being edited is beside it, and the thing has an address.
 *
 * What this component is responsible for, so no caller has to be:
 *
 *  - a portal, so the panel is never clipped by a scrolling ancestor;
 *  - `role="dialog"` with `aria-modal` and a name taken from its heading;
 *  - focus into the panel on open, a Tab cycle that stays inside it, focus
 *    back to the opener on close (UX-08, through `useDialog`);
 *  - Escape closes a clean panel and prompts on a dirty one;
 *  - 480 px wide, the full width below 640 px;
 *  - no slide when the reader asked for no motion;
 *  - a footer that stays visible while the body scrolls.
 *
 * The heading is written by the caller and is a statement of what the panel
 * shows, never a verdict about it.
 */
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { useDialog } from './useDialog'

const INK = '#1f2328'
const MUTED = '#6b7178'
const LINE = '#e4e5e0'

/** 480 px, or the whole viewport on a narrow screen. One CSS expression. */
export const SIDE_PANEL_WIDTH = 'min(480px, 100vw)'

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches } catch { return false }
}

export interface SidePanelProps {
  /** What the panel shows, as a statement. Becomes its accessible name. */
  title: string
  /** One line of context under the title. */
  subtitle?: string
  /** Asked to close: Escape on a clean panel, the close button, the backdrop. */
  onClose: () => void
  /** Unsaved edits. Escape and the backdrop prompt instead of closing. */
  dirty?: boolean
  /** What is lost, in the caller's own words. */
  discardWarning?: string
  /** Sticky at the bottom: the save and cancel controls belong here. */
  footer?: ReactNode
  /** Refuse backdrop dismissal entirely, as the admin edit dialog does. */
  dismissOnBackdrop?: boolean
  children: ReactNode
}

export default function SidePanel({
  title, subtitle, onClose, dirty = false, discardWarning,
  footer, dismissOnBackdrop = true, children,
}: SidePanelProps) {
  const headingId = useId()
  const [confirming, setConfirming] = useState(false)
  const keepEditingRef = useRef<HTMLButtonElement>(null)

  const requestClose = () => {
    if (dirty) setConfirming(true)
    else onClose()
  }

  const dialog = useDialog<HTMLDivElement>({ onDismiss: requestClose })

  // The prompt is inside the panel, so the Tab cycle already contains it. It
  // takes focus itself so Escape and Enter land on the decision, not on
  // whatever the reader was typing.
  useEffect(() => { if (confirming) keepEditingRef.current?.focus() }, [confirming])

  const motion = prefersReducedMotion() ? 'none' : 'transform 160ms ease-out'

  return createPortal(
    <div
      style={{
        position: 'fixed', inset: 0, zIndex: 2300, display: 'flex',
        justifyContent: 'flex-end', background: 'rgba(31,35,40,0.45)',
      }}
      onMouseDown={(e) => {
        if (!dismissOnBackdrop) return
        if (e.target === e.currentTarget) requestClose()
      }}
    >
      <div
        ref={dialog.ref}
        role="dialog"
        aria-modal="true"
        aria-labelledby={headingId}
        data-testid="side-panel"
        onKeyDown={dialog.onKeyDown}
        style={{
          width: SIDE_PANEL_WIDTH, maxWidth: '100vw', height: '100%',
          background: 'white', color: INK, display: 'flex', flexDirection: 'column',
          boxShadow: '-18px 0 48px rgba(31,35,40,0.28)', transition: motion,
        }}
      >
        <header style={{
          padding: '18px 20px 14px', borderBottom: `1px solid ${LINE}`,
          display: 'flex', alignItems: 'flex-start', gap: 12,
        }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <h2 id={headingId} style={{ fontSize: 16, margin: 0, lineHeight: 1.35 }}>{title}</h2>
            {subtitle && (
              <p style={{ fontSize: 12.5, color: MUTED, margin: '5px 0 0', lineHeight: 1.55 }}>
                {subtitle}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={requestClose}
            aria-label={`Close the panel: ${title}`}
            style={{
              // 2.5.8 Target Size: 24 CSS px is the floor, this is 32.
              width: 32, height: 32, borderRadius: 8, border: `1px solid ${LINE}`,
              background: 'white', color: '#3f464c', cursor: 'pointer', fontSize: 15,
              lineHeight: 1, flex: '0 0 auto',
            }}
          >
            <span aria-hidden="true">×</span>
          </button>
        </header>

        <div style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: '16px 20px' }}>
          {children}
        </div>

        {confirming && (
          <div
            role="alertdialog"
            aria-label="Unsaved changes"
            style={{
              margin: '0 16px 12px', padding: '12px 14px', borderRadius: 10,
              background: '#fbeec2', border: '1px solid #f0cf6a', color: '#5b4a0f',
            }}
          >
            <p style={{ margin: '0 0 10px', fontSize: 12.5, lineHeight: 1.55 }}>
              {discardWarning || 'This panel has changes that have not been saved.'}
            </p>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                type="button"
                ref={keepEditingRef}
                onClick={() => setConfirming(false)}
                style={{
                  fontSize: 12.5, padding: '6px 12px', borderRadius: 7,
                  border: '1px solid #c9ccc6', background: 'white', color: '#3f464c',
                  cursor: 'pointer', minHeight: 24,
                }}
              >
                Keep editing
              </button>
              <button
                type="button"
                onClick={() => { setConfirming(false); onClose() }}
                style={{
                  fontSize: 12.5, padding: '6px 12px', borderRadius: 7,
                  border: '1px solid #8d3621', background: '#8d3621', color: 'white',
                  cursor: 'pointer', fontWeight: 600, minHeight: 24,
                }}
              >
                Discard changes
              </button>
            </div>
          </div>
        )}

        {footer && (
          <footer style={{
            position: 'sticky', bottom: 0, background: 'white',
            borderTop: `1px solid ${LINE}`, padding: '12px 20px',
            display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap',
          }}>
            {footer}
          </footer>
        )}
      </div>
    </div>,
    document.body,
  )
}

/**
 * A labelled control.
 *
 * `htmlFor` and the control's `id` are generated together here, because the
 * audit's count was 74 of 75 form controls with no accessible name: every
 * place that pairs them by hand is a place one of them is missing.
 */
export function Field({ label, hint, children }: {
  label: string
  hint?: string
  children: (id: string) => ReactNode
}) {
  const id = useId()
  const hintId = `${id}-hint`
  return (
    <div style={{ marginBottom: 14 }}>
      <label htmlFor={id} style={{
        display: 'block', fontSize: 12, fontWeight: 600, color: '#3f464c',
        marginBottom: 5,
      }}>{label}</label>
      {children(id)}
      {hint && (
        <div id={hintId} style={{ fontSize: 11.5, color: MUTED, marginTop: 5, lineHeight: 1.5 }}>
          {hint}
        </div>
      )}
    </div>
  )
}
