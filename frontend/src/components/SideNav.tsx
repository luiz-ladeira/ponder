import { useState } from 'react'
import NavIcon, { type NavIconName } from './NavIcon'

export const DEFAULT_NAV_WIDTH = 248
export const MIN_NAV_WIDTH = 184
export const MAX_NAV_WIDTH = 520

/** Keep a dragged width inside the readable range. */
export function clampNavWidth(px: number): number {
  return Math.max(MIN_NAV_WIDTH, Math.min(MAX_NAV_WIDTH, Math.round(px)))
}

export type AppDestination = 'database' | 'statements' | 'prompts' | 'settings'

export interface NavSection { key: string; label: string; icon: NavIconName }
export type TocEntry = { group: string } | { key: string; label: string; indent?: boolean }

/**
 * The application's left panel.
 *
 * Top: the assessment sections of the open evaluation, with the KER page
 * expanding into the AOP-Wiki table of contents. Bottom: the places that are not
 * part of an assessment — the stored evaluations, the evidence bank and settings.
 * Those are full pages, not dialogs, so they get nav entries rather than buttons
 * in the header.
 */
export default function SideNav({
  header, sections, sectionsEnabled = true, activeSection, onSection, toc, onToc,
  destination, onDestination, onNewKer, onOpenAop, width, onWidthChange,
  showSettings = true,
}: {
  /** The open evaluation, named at the top of the panel. */
  header?: { title: string; subtitle?: string; wikiUrl?: string | null } | null
  sections: NavSection[]
  /** False before a run exists: the sections are listed but not yet reachable. */
  sectionsEnabled?: boolean
  activeSection: string
  onSection: (key: string) => void
  toc: TocEntry[]
  onToc: (key: string) => void
  destination: AppDestination | null
  onDestination: (d: AppDestination) => void
  /** Start a fresh relationship. Sits above the stored-data destinations. */
  onNewKer: () => void
  /** Open the AOP workspace: the same relationships, in their pathway. */
  onOpenAop?: () => void
  /**
   * Whether to offer the installation Settings screen.
   *
   * It writes the shared API keys, the caps and the AOP-Wiki snapshot, so the
   * endpoint behind it is administrator-only. Listing it for everyone meant a
   * user could fill the form and be refused on save; their own model and
   * preset live in the console's Account tab instead.
   */
  showSettings?: boolean
  /** Panel width in px (caller-owned so it can be persisted). */
  width: number
  onWidthChange: (px: number) => void
}) {
  // Drag-to-resize. Pointer capture on the handle means the drag survives the
  // pointer leaving the 5 px strip, and no document-level listeners are left behind.
  const startDrag = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault()
    const handle = e.currentTarget
    const x0 = e.clientX
    const w0 = width
    handle.setPointerCapture(e.pointerId)
    const move = (ev: PointerEvent) => onWidthChange(clampNavWidth(w0 + ev.clientX - x0))
    const up = (ev: PointerEvent) => {
      handle.releasePointerCapture(ev.pointerId)
      handle.removeEventListener('pointermove', move)
      handle.removeEventListener('pointerup', up)
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', up)
  }
  // The KER page carries the page's own table of contents. Clicking it while it
  // is already open folds it away again rather than doing nothing.
  const [tocOpen, setTocOpen] = useState(true)

  const itemStyle = (active: boolean): React.CSSProperties => ({
    width: '100%', textAlign: 'left', display: 'flex', alignItems: 'center', gap: 9,
    fontSize: 13, padding: '7px 10px', borderRadius: 7, cursor: 'pointer', marginBottom: 2,
    boxSizing: 'border-box', minWidth: 0, overflowWrap: 'anywhere',
    background: active ? '#f0f1ee' : 'transparent',
    border: `1px solid ${active ? '#d7d9d3' : 'transparent'}`,
    color: active ? '#1f2328' : '#3f464c', fontWeight: active ? 600 : 400,
  })

  const bottom: { key: AppDestination; label: string; icon: NavIconName }[] = [
    { key: 'database',   label: 'PonderDB',       icon: 'database' },
    { key: 'statements', label: 'Evidence bank',  icon: 'bank' },
    { key: 'prompts',    label: 'Prompt manager', icon: 'prompt' },
    ...(showSettings
      ? [{ key: 'settings' as const, label: 'Settings', icon: 'settings' as NavIconName }]
      : []),
  ]

  return (
    <nav style={{
      width, flexShrink: 0, borderRight: '1px solid #e4e5e0', background: '#fcfcfb',
      height: '100%', display: 'flex', flexDirection: 'column',
      padding: '1rem 0.75rem', position: 'relative',
      boxSizing: 'border-box', overflowX: 'hidden',
    }}>
      {header && (
        <div style={{
          flexShrink: 0, padding: '2px 10px 9px', marginBottom: 6,
          borderBottom: '1px solid #e4e5e0',
        }}>
          <div style={{ fontSize: 13, fontWeight: 700, color: '#1f2328' }}>{header.title}</div>
          {header.subtitle && (
            <div style={{
              fontSize: 11, color: '#6b7178', marginTop: 2, lineHeight: 1.4,
              overflow: 'hidden', textOverflow: 'ellipsis', display: '-webkit-box',
              WebkitLineClamp: 3, WebkitBoxOrient: 'vertical',
            }} title={header.subtitle}>{header.subtitle}</div>
          )}
          {/* Only for a relationship that exists in AOP-Wiki — a custom one has
              no page to open, so no link is offered. */}
          {header.wikiUrl && (
            <a
              href={header.wikiUrl}
              target="_blank"
              rel="noreferrer"
              style={{
                display: 'inline-block', marginTop: 6, fontSize: 11, color: '#3f464c',
                textDecoration: 'none', border: '1px solid #d7d9d3', borderRadius: 6,
                padding: '2px 8px', background: '#f0f1ee',
              }}
            >Open in AOP-Wiki ↗</a>
          )}
        </div>
      )}

      <div style={{ flex: 1, overflowY: 'auto', minHeight: 0 }}>
        {sections.map((sec) => (
          <div key={sec.key}>
            <span
              title={sectionsEnabled ? undefined : 'Available once an evaluation is open'}
              style={{ display: 'block' }}
            >
            <button
              onClick={() => {
                if (sec.key === 'topics' && activeSection === 'topics' && !destination) {
                  setTocOpen((o) => !o)
                  return
                }
                if (sec.key === 'topics') setTocOpen(true)
                onSection(sec.key)
              }}
              disabled={!sectionsEnabled}
              style={{
                ...itemStyle(sectionsEnabled && !destination && activeSection === sec.key),
                cursor: sectionsEnabled ? 'pointer' : 'default',
                color: sectionsEnabled
                  ? (!destination && activeSection === sec.key ? '#1f2328' : '#3f464c')
                  : '#9aa0a6',
              }}
            >
              <NavIcon name={sec.icon} />
              <span style={{ flex: 1, minWidth: 0 }}>{sec.label}</span>
              {sec.key === 'topics' && toc.length > 0 && (
                <span style={{ fontSize: 10, color: '#9aa0a6' }}>
                  {tocOpen && activeSection === 'topics' && !destination ? '▾' : '▸'}
                </span>
              )}
            </button>
            </span>
            {sec.key === 'topics' && sectionsEnabled && !destination && activeSection === 'topics' && tocOpen && toc.length > 0 && (
              <div style={{ margin: '2px 0 6px 8px', borderLeft: '1px solid #e4e5e0', paddingLeft: 8 }}>
                {toc.map((entry, i) => 'group' in entry ? (
                  <div key={`g${i}`} style={{ fontSize: 11, color: '#6b7178', fontWeight: 600, padding: '7px 6px 3px' }}>
                    {entry.group}
                  </div>
                ) : (
                  <button key={entry.key} onClick={() => onToc(entry.key)} style={{
                    width: '100%', textAlign: 'left', fontSize: 12, lineHeight: 1.4,
                    padding: `4px 6px 4px ${entry.indent ? 16 : 6}px`, borderRadius: 5,
                    background: 'transparent', border: 'none', cursor: 'pointer', color: '#4b5157',
                    boxSizing: 'border-box', minWidth: 0, overflowWrap: 'anywhere',
                  }}>{entry.label}</button>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      <div style={{ borderTop: '1px solid #e4e5e0', paddingTop: 8, marginTop: 8, flexShrink: 0 }}>
        <button
          onClick={onNewKer}
          style={{
            width: '100%', textAlign: 'left', display: 'flex', alignItems: 'center', gap: 9,
            fontSize: 13, fontWeight: 600, padding: '7px 10px', borderRadius: 7,
            marginBottom: 6, cursor: 'pointer', boxSizing: 'border-box',
            background: '#eceee9', border: '1px solid #d7d9d3', color: '#3f464c',
          }}
        >
          <span style={{ fontSize: 14, lineHeight: 1 }}>＋</span>
          Evaluate a new KER
        </button>
        {onOpenAop && (
          <button
            onClick={onOpenAop}
            title="Put assessed relationships into their pathway, place them on biological levels, and derive the AOP-level account"
            style={{
              width: '100%', textAlign: 'left', display: 'flex', alignItems: 'center', gap: 9,
              fontSize: 13, fontWeight: 600, padding: '7px 10px', borderRadius: 7,
              marginBottom: 6, cursor: 'pointer', boxSizing: 'border-box',
              background: 'transparent', border: '1px solid #d7d9d3', color: '#3f464c',
            }}
          >
            <span style={{ fontSize: 14, lineHeight: 1 }}>⛓</span>
            Assemble an AOP
          </button>
        )}
        {bottom.map((b) => (
          <button key={b.key} onClick={() => onDestination(b.key)} style={itemStyle(destination === b.key)}>
            <NavIcon name={b.icon} />
            {b.label}
          </button>
        ))}
      </div>

      <div
        onPointerDown={startDrag}
        onDoubleClick={() => onWidthChange(DEFAULT_NAV_WIDTH)}
        title="Drag to resize · double-click to reset"
        style={{
          position: 'absolute', top: 0, right: -3, width: 6, height: '100%',
          cursor: 'col-resize', touchAction: 'none', zIndex: 5,
        }}
      />
    </nav>
  )
}
