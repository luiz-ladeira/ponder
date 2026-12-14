/**
 * NU-11: one export menu, used by the workspace header, the AOP list rows and
 * the key-event card.
 *
 * Three menus had drifted apart: the KER panel's, the AOP assessment's and the
 * one in the workspace header. They offered different items, named the same
 * file differently, and disabled themselves in different ways — the AOP menu
 * replaced its whole body with one sentence, so a user without export rights
 * could not see what they were missing.
 *
 * This component fixes both halves of NU-11's acceptance clause:
 *
 *  - every item names the file it downloads, so nothing arrives as
 *    `sample.zip`;
 *  - a user without the right still SEES each item, disabled, with the reason
 *    on the item itself. A hidden item teaches nothing.
 */
import { useEffect, useRef, useState } from 'react'

export type ExportItem = {
  /** Stable id, used as the test handle and the React key. */
  id: string
  title: string
  note: string
  /** A URL to fetch, or a function that produces the file in the browser. */
  href?: string
  onSelect?: () => void | Promise<void>
  /** The downloaded file's name. Required for anything that downloads. */
  download?: string
  /** Opens in a new tab rather than downloading (HTML for printing). */
  blank?: boolean
  /** When set, the item is shown disabled and this is the reason. */
  disabledReason?: string
}

export const srOnly: React.CSSProperties = {
  position: 'absolute', width: 1, height: 1, padding: 0, margin: -1,
  overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap', border: 0,
}

export default function ExportMenu({
  items, label = 'Export', disabledReason, align = 'right',
}: {
  items: ExportItem[]
  label?: string
  /** A reason that applies to every item, e.g. missing export rights. */
  disabledReason?: string
  align?: 'left' | 'right'
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    const onClick = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onClick)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onClick)
    }
  }, [open])

  return (
    <div ref={box} style={{ position: 'relative', display: 'inline-block' }}>
      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        aria-expanded={open}
        aria-haspopup="menu"
        style={{
          fontSize: 12.5, padding: '6px 12px', borderRadius: 6,
          background: 'transparent', border: '1px solid #c9ccc6',
          color: '#3f464c', cursor: 'pointer',
        }}
      >{label} ▾</button>
      {open && (
        <div
          role="menu"
          aria-label={label}
          style={{
            position: 'absolute', top: '100%', [align]: 0, marginTop: 4, zIndex: 20,
            background: 'white', border: '1px solid #d7d9d3', borderRadius: 8,
            padding: 6, boxShadow: '0 6px 18px rgba(0,0,0,0.10)', minWidth: 280,
          }}
        >
          <p style={{
            margin: '4px 8px 8px', fontSize: 11, lineHeight: 1.5, color: '#6b7178',
          }}>
            Exports are proposals for a person to submit. Ponder does not write
            to AOP-Wiki.
          </p>
          {items.map(item => (
            <ExportMenuItem
              key={item.id}
              item={item}
              disabledReason={item.disabledReason ?? disabledReason}
              onDone={() => setOpen(false)}
            />
          ))}
        </div>
      )}
    </div>
  )
}

function ExportMenuItem({ item, disabledReason, onDone }: {
  item: ExportItem
  disabledReason?: string
  onDone: () => void
}) {
  const disabled = Boolean(disabledReason)
  const body = (
    <>
      <div style={{ fontSize: 12.5, fontWeight: 600 }}>{item.title}</div>
      <div style={{ fontSize: 11, color: '#6b7178', lineHeight: 1.5 }}>{item.note}</div>
      {item.download && !disabled && (
        <div style={{ fontSize: 10.5, color: '#8a8f94', marginTop: 2 }}>
          Downloads as <code>{item.download}</code>
        </div>
      )}
      {disabled && (
        <div
          data-testid={`export-disabled-${item.id}`}
          style={{ fontSize: 11, color: '#8d5b21', lineHeight: 1.5, marginTop: 2 }}
        >{disabledReason}</div>
      )}
    </>
  )
  const style: React.CSSProperties = {
    display: 'block', width: '100%', textAlign: 'left', textDecoration: 'none',
    borderRadius: 6, padding: '7px 9px', border: 'none', background: 'transparent',
    color: disabled ? '#8a8f94' : '#3f464c',
    cursor: disabled ? 'not-allowed' : 'pointer',
  }
  if (disabled) {
    return (
      <div role="menuitem" aria-disabled="true" data-testid={`export-${item.id}`}
           style={style}>{body}</div>
    )
  }
  if (item.onSelect) {
    return (
      <button role="menuitem" type="button" data-testid={`export-${item.id}`}
              style={style}
              onClick={async () => { await item.onSelect!(); onDone() }}>
        {body}
      </button>
    )
  }
  return (
    <a
      role="menuitem"
      data-testid={`export-${item.id}`}
      href={item.href}
      {...(item.download ? { download: item.download } : {})}
      {...(item.blank ? { target: '_blank', rel: 'noreferrer' } : {})}
      style={style}
      onClick={onDone}
    >
      {body}
      <span style={srOnly}>Downloads through your signed-in session</span>
    </a>
  )
}
