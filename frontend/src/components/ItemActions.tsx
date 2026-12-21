/**
 * The row actions every console list shares: Edit, Open, PDF, TXT, Log.
 *
 * The KER tab set the pattern; the KE and AOP tabs use this same component, so a
 * change to a button is made once. PDF is the formatted report as a file, TXT the report as plain text, Log the run's own log.
 * When an item has no report (a key event that only appears inside a KER or an
 * AOP) the three report buttons stay on screen, disabled, and say why.
 */
export interface ItemActionsProps {
  /** Shown only when the caller may edit (an administrator). */
  onEdit?: () => void
  editTitle?: string
  open: { label?: string; title?: string; ariaLabel?: string; href?: string; onClick: () => void }
  pdf?: string
  txt?: { href: string; name: string }
  log?: { href: string; name: string }
  /** The PDF, TXT and Log together in one zip. */
  zip?: { href: string; name: string }
  /** When set, PDF, TXT and Log are disabled and this is the reason. */
  why?: string
  /** Overrides `why` for Log alone; '' keeps Log on while the reports are off. */
  logWhy?: string
}

export const BTN_LINK: React.CSSProperties = {
  fontSize: 12, padding: '4px 10px', borderRadius: 6, background: '#f6f7f4',
  color: '#4b5157', border: '1px solid #e4e5e0', textDecoration: 'none',
  whiteSpace: 'nowrap',
}
const EDIT_BTN: React.CSSProperties = {
  fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'white',
  color: '#3f464c', border: '1px solid #c9ccc6', cursor: 'pointer',
}
const OPEN_BTN: React.CSSProperties = {
  fontSize: 12, padding: '4px 10px', borderRadius: 6, background: '#1f2328',
  color: 'white', border: 'none', cursor: 'pointer', textDecoration: 'none',
  display: 'inline-block',
}

export default function ItemActions({ onEdit, editTitle, open, pdf, txt, log, zip, why, logWhy }: ItemActionsProps) {
  const link = (label: string, title: string, href: string | undefined, download?: string,
                reason = why) =>
    reason || !href ? (
      <span aria-disabled="true" title={reason || 'Not available'}
            style={{ ...BTN_LINK, opacity: 0.5, cursor: 'not-allowed' }}>{label}</span>
    ) : download ? (
      <a href={href} download={download} title={title} style={BTN_LINK}>{label}</a>
    ) : (
      <a href={href} target="_blank" rel="noreferrer" title={title} style={BTN_LINK}>{label}</a>
    )
  return (
    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
      {onEdit && (
        <button onClick={onEdit} title={editTitle || 'Change the project, or remove this assessment'}
                style={EDIT_BTN}>Edit</button>
      )}
      {open.href ? (
        <a href={open.href} aria-label={open.ariaLabel} title={open.title}
           onClick={(e) => { e.preventDefault(); open.onClick() }} style={OPEN_BTN}>
          {open.label || 'Open'}</a>
      ) : (
        <button onClick={open.onClick} aria-label={open.ariaLabel} title={open.title}
                style={OPEN_BTN}>{open.label || 'Open'}</button>
      )}
      {link('PDF', 'The formatted report as a PDF file', pdf)}
      {link('TXT', 'Report as plain text', txt?.href, txt?.name)}
      {link('Log', 'Session log: every step of the run, as plain text', log?.href, log?.name,
                logWhy ?? why)}
      {link('Zip', 'The PDF, the plain-text report and the log in one zip file', zip?.href, zip?.name)}
    </div>
  )
}
