/**
 * The console's left panel: one button per tab.
 *
 * Its own component so a page that shows the console's panel somewhere else
 * (the project pages today) draws the same list, in the same order.
 */
import { Fragment } from 'react'

export type Tab = 'projects' | 'methods' | 'ker' | 'ke' | 'aop' | 'statements' | 'account' | 'settings' | 'performance' | 'users' | 'rights'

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
  { id: 'users', label: 'Users', admin: true, after: true, hint: 'Every account' },
  { id: 'rights', label: 'Rights', admin: true,
    hint: 'What each rights level may do, across the whole installation' },
  { id: 'performance', label: 'Platform health', admin: true, after: true,
    hint: 'Whether the server and sources answer, running assessments, time and cost' },
]

/** A tab only an administrator may open. */
export const isAdminTab = (s: string | undefined) => TABS.some((t) => t.id === s && t.admin)
export const isTab = (s: string | undefined): s is Tab => TABS.some((t) => t.id === s)

export default function ConsoleNav({ current, isAdmin, narrow, onSelect }: {
  /** The tab shown now; null on a page that is not a console tab. */
  current: Tab | null
  isAdmin: boolean
  /** Below the breakpoint the panel is a wrapping strip above the content. */
  narrow: boolean
  onSelect: (tab: Tab) => void
}) {
  return (
    <nav aria-label="Console sections" style={narrow ? {
      background: 'white', borderBottom: '1px solid #e4e5e0', padding: '8px 10px',
      display: 'flex', flexDirection: 'row', flexWrap: 'wrap', gap: 4, flexShrink: 0,
    } : {
      width: 212, flexShrink: 0, background: 'white',
      borderRight: '1px solid #e4e5e0', padding: '16px 10px',
      display: 'flex', flexDirection: 'column', gap: 2,
    }}>
      {TABS.filter((t) => isAdmin || !t.admin).map((t) => (
        <Fragment key={t.id}>
          {t.after && <hr aria-hidden style={{ border: 0, borderTop: '1px solid #e4e5e0',
                                                margin: narrow ? '0 4px' : '8px 4px',
                                                width: narrow ? 1 : undefined }} />}
          <button title={t.hint} onClick={() => onSelect(t.id)}
            aria-current={current === t.id ? 'page' : undefined} style={{
            textAlign: 'left', fontSize: 13.5, padding: '9px 12px', borderRadius: 8,
            border: 'none', cursor: 'pointer', fontWeight: current === t.id ? 650 : 500,
            background: current === t.id ? '#f0f1ee' : 'transparent',
            color: current === t.id ? PRIMARY : '#3f464c',
          }}>{t.label}</button>
        </Fragment>
      ))}
    </nav>
  )
}
