/**
 * The console's left panel, folded away: one "Menu" button and a drawer.
 *
 * The KER, KE and AOP pages hide the panel so the page gets the width. The button
 * opens it over the page, with the same tabs as the console, and choosing one
 * hands the tab to `onSelect` (the page then goes to the console) and closes it.
 */
import { useEffect, useId, useRef, useState } from 'react'
import ConsoleNav, { type Tab } from './ConsoleNav'

export default function ConsoleMenu({ isAdmin, current = null, onSelect, style }: {
  isAdmin: boolean
  /** The console tab the page belongs to, marked as the current one. */
  current?: Tab | null
  onSelect: (tab: Tab) => void
  /** The button's look, so it matches the bar it sits in. */
  style?: React.CSSProperties
}) {
  const [open, setOpen] = useState(false)
  const button = useRef<HTMLButtonElement>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const panelId = useId()

  // A native modal dialog: the page behind is inert, Tab stays inside, Escape closes.
  useEffect(() => {
    const d = dialog.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])

  return (
    <>
      <button ref={button} onClick={() => setOpen((o) => !o)}
        aria-expanded={open} aria-controls={panelId}
        title="Projects, KERs, KEs, AOPs and the other console sections"
        style={style}>
        <span aria-hidden="true">☰</span> Menu
      </button>
      <dialog id={panelId} ref={dialog} aria-label="Console menu"
        onClose={() => { setOpen(false); button.current?.focus() }}
        // A click on the backdrop lands on the dialog itself.
        onClick={(e) => { if (e.target === e.currentTarget) setOpen(false) }}
        style={{ position: 'fixed', inset: 0, margin: 0, padding: 0, border: 'none',
                 width: 'fit-content', height: '100vh', maxHeight: '100vh', overflowY: 'auto',
                 background: 'white', boxShadow: '2px 0 12px rgba(0,0,0,0.25)',
                 display: open ? 'flex' : undefined }}>
        {open && (
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <ConsoleNav current={current} isAdmin={isAdmin} narrow={false}
              onSelect={(tab) => { setOpen(false); onSelect(tab) }} />
            <button onClick={() => setOpen(false)} style={{ margin: 12 }}>Close</button>
          </div>
        )}
      </dialog>
    </>
  )
}
