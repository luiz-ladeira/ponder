import { useState } from 'react'
import NavIcon, { type NavIconName } from './NavIcon'
import ResizeHandle from './ResizeHandle'

export const DEFAULT_NAV_WIDTH = 248
export const MIN_NAV_WIDTH = 184
export const MAX_NAV_WIDTH = 520

/** Keep a dragged width inside the readable range. */
export function clampNavWidth(px: number): number {
  return Math.max(MIN_NAV_WIDTH, Math.min(MAX_NAV_WIDTH, Math.round(px)))
}

export interface NavSection { key: string; label: string; icon: NavIconName }
export type TocEntry = { group: string } | { key: string; label: string; indent?: boolean }

/**
 * The application's left panel.
 *
 * The KER workspace's own panel: the assessment sections of the open evaluation,
 * with the KER page expanding into the AOP-Wiki table of contents, and the two
 * ways to start work. The console's tabs (KERs, Evidence, Settings and the rest)
 * are reached from the Menu button, not from here.
 */
export default function SideNav({
  header, sections, sectionsEnabled = true, activeSection, onSection, toc, onToc,
  onNewKer, onOpenAop, width, onWidthChange,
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
  /** Start a fresh relationship. */
  onNewKer: () => void
  /** Open the AOP workspace: the same relationships, in their pathway. */
  onOpenAop?: () => void
  /** Panel width in px (caller-owned so it can be persisted). */
  width: number
  onWidthChange: (px: number) => void
}) {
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

  return (
    <nav style={{
      width, flexShrink: 0, borderRight: '1px solid #e4e5e0', background: '#fcfcfb',
      height: '100%', display: 'flex', flexDirection: 'column',
      padding: '1rem 0.75rem', position: 'relative',
      boxSizing: 'border-box',   // not clipped: the resize handle straddles the right edge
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
                if (sec.key === 'topics' && activeSection === 'topics') {
                  setTocOpen((o) => !o)
                  return
                }
                if (sec.key === 'topics') setTocOpen(true)
                onSection(sec.key)
              }}
              disabled={!sectionsEnabled}
              style={{
                ...itemStyle(sectionsEnabled && activeSection === sec.key),
                cursor: sectionsEnabled ? 'pointer' : 'default',
                color: sectionsEnabled
                  ? (activeSection === sec.key ? '#1f2328' : '#3f464c')
                  : '#9aa0a6',
              }}
            >
              <NavIcon name={sec.icon} />
              <span style={{ flex: 1, minWidth: 0 }}>{sec.label}</span>
              {sec.key === 'topics' && toc.length > 0 && (
                <span style={{ fontSize: 10, color: '#9aa0a6' }}>
                  {tocOpen && activeSection === 'topics' ? '▾' : '▸'}
                </span>
              )}
            </button>
            </span>
            {sec.key === 'topics' && sectionsEnabled && activeSection === 'topics' && tocOpen && toc.length > 0 && (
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
          New KER assessment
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
      </div>

      <ResizeHandle width={width} min={MIN_NAV_WIDTH} max={MAX_NAV_WIDTH} initial={DEFAULT_NAV_WIDTH}
                    label="Resize the workspace menu" onChange={onWidthChange} />
    </nav>
  )
}
