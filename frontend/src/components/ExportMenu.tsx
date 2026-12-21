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
import axios from 'axios'
import { useEffect, useRef, useState } from 'react'
import OperationProgress, { type Outcome } from './OperationProgress'

/** The files the server builds on request. They take a while, so the menu shows that it is working. */
const PREPARED = new Set(['pdf', 'zip'])

/** The server's own words for a refused download, read from the body even when it arrived as a blob. */
async function refusal(e: unknown): Promise<string> {
  const data = (e as { response?: { data?: unknown } })?.response?.data
  try {
    const body = data instanceof Blob ? JSON.parse(await data.text()) : data
    const detail = (body as { detail?: unknown })?.detail
    if (typeof detail === 'string' && detail) return detail
  } catch { /* the body was not JSON */ }
  return 'The file could not be prepared. Try again in a moment.'
}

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
  /** When set, the item is shown disabled and this is the reason. */
  disabledReason?: string
}

export const srOnly: React.CSSProperties = {
  position: 'absolute', width: 1, height: 1, padding: 0, margin: -1,
  overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap', border: 0,
}

/**
 * The menu every workspace and list row shares: PDF, text, session log, the
 * workspace bundle and, where the item has one, the gated AOP-Wiki XML.
 * `base` is the item's own route, e.g. `/api/evaluation/<id>`; `stem` names
 * the files.
 */
export function standardExportItems({ base, stem, txtHref, logHref, aopwiki }: {
  base: string
  stem: string
  txtHref: string
  /** Absent for an item that keeps no session log. */
  logHref?: string
  /** The gated AOP-Wiki XML item, already built by the caller. */
  aopwiki?: ExportItem
}): ExportItem[] {
  return [
    { id: 'pdf', href: `${base}/report.pdf`, download: `${stem}.pdf`,
      title: 'PDF (.pdf)', note: 'The formatted report as a file.' },
    { id: 'txt', href: txtHref, download: `${stem}.txt`,
      title: 'Text (.txt)', note: 'Every section in reading order, with the references.' },
    ...(logHref ? [{ id: 'log', href: logHref, download: `${stem}-session-log.txt`,
      title: 'Session log (.txt)', note: 'Every step of the run, as plain text.' }] : []),
    { id: 'zip', href: `${base}/export.zip`, download: `${stem}-bundle.zip`,
      title: 'Workspace bundle (.zip)', note: 'txt, PDF, log and README' },
    ...(aopwiki ? [aopwiki] : []),
  ]
}

export default function ExportMenu({
  items, label = 'Export', disabledReason, align = 'right', reportHref,
}: {
  items: ExportItem[]
  label?: string
  /** When set, a "View full report" link opens it in a new tab beside the Export button. */
  reportHref?: string
  /** A reason that applies to every item, e.g. missing export rights. */
  disabledReason?: string
  align?: 'left' | 'right'
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const [job, setJob] = useState<{ item: ExportItem; startedAt: number; outcome: Outcome; failure?: string } | null>(null)

  async function prepare(item: ExportItem) {
    const startedAt = Date.now()
    setJob({ item, startedAt, outcome: 'running' })
    try {
      const r = await axios.get(item.href!, { responseType: 'blob' })
      const url = URL.createObjectURL(r.data)
      const a = document.createElement('a')
      a.href = url
      a.download = item.download ?? ''
      a.click()
      URL.revokeObjectURL(url)
      setJob({ item, startedAt, outcome: 'done' })
    } catch (e) {
      setJob({ item, startedAt, outcome: 'failed', failure: await refusal(e) })
    }
  }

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

  const trigger: React.CSSProperties = {
    fontSize: 12.5, padding: '6px 12px', borderRadius: 6, textDecoration: 'none',
    background: 'transparent', border: '1px solid #c9ccc6', color: '#3f464c', cursor: 'pointer',
  }
  return (
    <div ref={box} style={{ position: 'relative', display: 'inline-flex', gap: 6 }}>
      {reportHref && (
        <a href={reportHref} target="_blank" rel="noreferrer" style={trigger}>
          View full report<span style={srOnly}> (opens in a new tab)</span></a>
      )}
      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        aria-expanded={open}
        aria-haspopup="menu"
        style={trigger}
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
          {items.map(item => (
            <ExportMenuItem
              key={item.id}
              item={item}
              disabledReason={item.disabledReason ?? disabledReason}
              onDone={() => setOpen(false)}
              prepare={PREPARED.has(item.id) && item.href && item.download ? () => void prepare(item) : undefined}
            />
          ))}
        </div>
      )}
      {job && (
        <div data-testid="export-progress" style={{
          position: 'absolute', top: '100%', [align]: 0, marginTop: 4, zIndex: 19, width: 320,
          background: 'white', border: '1px solid #d7d9d3', borderRadius: 8, padding: 12,
          boxShadow: '0 6px 18px rgba(0,0,0,0.10)' }}>
          <OperationProgress
            label={job.outcome === 'done' ? `${job.item.title} is ready`
              : job.outcome === 'failed' ? `${job.item.title} could not be prepared` : `Preparing ${job.item.title}`}
            stage="Building the file" percent={null} startedAt={job.startedAt}
            outcome={job.outcome} failure={job.failure} />
          {job.outcome !== 'running' && (
            <button type="button" onClick={() => setJob(null)}
              style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, border: '1px solid #c9ccc6', background: 'white', cursor: 'pointer' }}>
              Dismiss</button>
          )}
        </div>
      )}
    </div>
  )
}

function ExportMenuItem({ item, disabledReason, onDone, prepare }: {
  item: ExportItem
  disabledReason?: string
  onDone: () => void
  /** Present for a file the server builds: the click fetches it and shows progress. */
  prepare?: () => void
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
      style={style}
      onClick={(e) => {
        if (prepare) { e.preventDefault(); prepare() }
        onDone()
      }}
    >
      {body}
      <span style={srOnly}>Downloads through your signed-in session</span>
    </a>
  )
}
