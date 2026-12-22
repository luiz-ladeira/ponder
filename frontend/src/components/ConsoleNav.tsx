/**
 * The console's left panel: one button per tab.
 *
 * Its own component so a page that shows the console's panel somewhere else
 * (the project pages today) draws the same list, in the same order.
 */
import { Fragment, useState } from 'react'
import { hashFor } from '../useHashRoute'
import ResizeHandle from './ResizeHandle'

const WIDTH_KEY = 'ponder.consoleNavWidth'
const DEFAULT_WIDTH = 212
const MIN_WIDTH = 180
const MAX_WIDTH = 420
const clampWidth = (px: number) => Math.max(MIN_WIDTH, Math.min(MAX_WIDTH, Math.round(px)))

// A browser that refuses storage (private mode, a policy) just forgets the width.
function storedWidth(): number {
  try {
    const n = Number(localStorage.getItem(WIDTH_KEY))
    return n > 0 ? clampWidth(n) : DEFAULT_WIDTH
  } catch { return DEFAULT_WIDTH }
}

export type Tab = 'projects' | 'methods' | 'ker' | 'ke' | 'aop' | 'statements' | 'account' | 'settings' | 'prompts' | 'performance' | 'users' | 'rights'

const PRIMARY = '#3f464c'

// The order the owner set (2026-12-17). KERs, KEs and AOPs are abbreviations, so
// each carries its full name as the hover text. `after` marks a tab that starts
// a new group, which is drawn with a light line above it. Users, Rights and Platform health (last,
// on its own) are the platform administrator's alone; every other tab is open to a member and
// shows what that member's projects hold.
const TABS: { id: Tab; label: string; admin: boolean; hint: string; after?: boolean }[] = [
  { id: 'projects', label: 'Projects', admin: false,
    hint: 'Your projects, who shares them, and what is in them' },
  { id: 'ker', label: 'KERs', admin: false, hint: 'Key Event Relationships' },
  { id: 'ke', label: 'KEs', admin: false, hint: 'Key Events' },
  { id: 'aop', label: 'AOPs', admin: false, hint: 'Adverse Outcome Pathways' },
  { id: 'statements', label: 'Evidence', admin: false,
    hint: 'The statements behind your assessments' },
  { id: 'methods', label: 'Methods', admin: false,
    hint: 'How key events are measured' },
  { id: 'account', label: 'Account', admin: false, after: true,
    hint: 'Your details, password and model' },
  { id: 'settings', label: 'Settings', admin: false,
    hint: 'The API key your runs are charged to and, for an administrator, the installation setup' },
  { id: 'prompts', label: 'Prompt manager', admin: false,
    hint: 'The instructions behind every model call, to read and copy' },
  { id: 'users', label: 'Users', admin: true, after: true, hint: 'Every account' },
  { id: 'rights', label: 'Rights', admin: true,
    hint: 'What each rights level may do, across the whole installation' },
  { id: 'performance', label: 'Platform health', admin: true, after: true,
    hint: 'Whether the server and sources answer, running assessments, time and cost' },
]

/** A plain left click: the app handles it. A modified click is the browser's (new tab, new window). */
export const isPlainClick = (e: React.MouseEvent) =>
  e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey

/** A tab only an administrator may open. */
export const isAdminTab = (s: string | undefined) => TABS.some((t) => t.id === s && t.admin)
export const isTab = (s: string | undefined): s is Tab => TABS.some((t) => t.id === s)

export default function ConsoleNav({ current, isAdmin, narrow, resizable = false, onSelect }: {
  /** The tab shown now; null on a page that is not a console tab. */
  current: Tab | null
  isAdmin: boolean
  /** Below the breakpoint the panel is a wrapping strip above the content. */
  narrow: boolean
  /** Offer the drag handle (the console's own panel; not the strip, not the menu dialog). */
  resizable?: boolean
  onSelect: (tab: Tab) => void
}) {
  const [width, setWidth] = useState(storedWidth)
  const changeWidth = (px: number) => {
    setWidth(px)
    try { localStorage.setItem(WIDTH_KEY, String(px)) } catch { /* not remembered */ }
  }
  return (
    <nav aria-label="Console sections" style={narrow ? {
      background: 'white', borderBottom: '1px solid #e4e5e0', padding: '8px 10px',
      display: 'flex', flexDirection: 'row', flexWrap: 'wrap', gap: 4, flexShrink: 0,
    } : {
      width: resizable ? width : DEFAULT_WIDTH, flexShrink: 0, background: 'white', position: 'relative',
      borderRight: '1px solid #e4e5e0', padding: '16px 10px',
      display: 'flex', flexDirection: 'column', gap: 2,
    }}>
      {TABS.filter((t) => isAdmin || !t.admin).map((t) => (
        <Fragment key={t.id}>
          {t.after && <hr aria-hidden style={{ border: 0, borderTop: '1px solid #e4e5e0',
                                                margin: narrow ? '0 4px' : '8px 4px',
                                                width: narrow ? 1 : undefined }} />}
          <a href={hashFor('console', [t.id])} title={t.hint}
            onClick={(e) => { if (isPlainClick(e)) { e.preventDefault(); onSelect(t.id) } }}
            aria-current={current === t.id ? 'page' : undefined} style={{
            textAlign: 'left', fontSize: 13.5, padding: '9px 12px', borderRadius: 8,
            textDecoration: 'none', cursor: 'pointer', fontWeight: current === t.id ? 650 : 500,
            background: current === t.id ? '#f0f1ee' : 'transparent',
            color: current === t.id ? PRIMARY : '#3f464c',
          }}>{t.label}</a>
        </Fragment>
      ))}
      {resizable && !narrow && (
        <ResizeHandle width={width} min={MIN_WIDTH} max={MAX_WIDTH} initial={DEFAULT_WIDTH}
                      label="Resize the console menu" onChange={changeWidth} />
      )}
    </nav>
  )
}
