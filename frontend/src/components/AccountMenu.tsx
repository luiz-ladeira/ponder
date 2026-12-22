/**
 * The signed-in user's own corner: which project they are in, what they may
 * do in it, and the way out.
 *
 * The rights line is shown rather than implied. A curator who finds the
 * re-assess button missing should be able to see why in one glance instead of
 * concluding the app is broken.
 *
 * The API key and the password are not edited here: they have one home each,
 * the Settings and Account tabs of the console, and the buttons below go there.
 */
import SignOutButton from './SignOutButton'
import { useId, useState } from 'react'
import type { SessionState } from '../session'
import { navigate } from '../useHashRoute'
import { useDialog } from './useDialog'

const RIGHTS_LABEL: Record<string, string> = {
  full: 'Full access — run, re-run, override, export',
  curator: 'Curator — accept and reject evidence; no re-assessment, no exports',
  read_only: 'Read only — read and export; nothing can be changed',
}

const btn: React.CSSProperties = {
  fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent',
  border: '1px solid #3f464c', color: '#9aa0a6', cursor: 'pointer',
}
const field: React.CSSProperties = {
  width: '100%', fontSize: 13, padding: '7px 9px', borderRadius: 7,
  border: '1px solid #c9ccc6', boxSizing: 'border-box',
}

export default function AccountMenu({ session }: {
  session: SessionState
}) {
  const [open, setOpen] = useState(false)
  // The project picked in the list. Choosing is not opening: the arrow keys walk
  // the list, and only the Open button leaves the page.
  const [picked, setPicked] = useState('')
  const projectId = useId()
  // UX-08: the menu is a small modal popover. Escape closes it, focus moves in
  // and is trapped, and focus returns to the trigger. Closing it also unmounts
  // the full-screen backdrop below, which is what used to keep swallowing
  // clicks when the menu could not be dismissed from the keyboard. These hooks
  // sit above the early returns so their order never changes.
  const dialog = useDialog<HTMLDivElement>({ onDismiss: () => setOpen(false), active: open })

  const { user, projects, activeProject, rights, authEnabled } = session

  if (!authEnabled) {
    return (
      <span title="PONDER_AUTH=off — every request runs as a local administrator"
            style={{ ...btn, borderColor: '#3f464c', color: '#d7d9d3', cursor: 'default' }}>
        local mode · no sign-in
      </span>
    )
  }
  if (!user) return null

  const goTo = (tab: 'settings' | 'account') => { setOpen(false); navigate('console', [tab]) }
  const selected = picked || activeProject?.id || ''

  return (
    <div style={{ position: 'relative' }}>
      <button onClick={() => { setPicked(''); setOpen(!open) }} style={btn}
              aria-haspopup="dialog" aria-expanded={open}
              aria-label={`Account: ${user.name}${user.role === 'admin' ? ' · admin' : ''}`}
              title={rights ? RIGHTS_LABEL[rights] : 'No project selected'}>
        {user.name}{user.role === 'admin' ? ' · admin' : ''} ▾
      </button>

      {open && (
        <>
          <div onClick={() => setOpen(false)} aria-hidden="true"
               style={{ position: 'fixed', inset: 0, zIndex: 1400 }} />
          <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} tabIndex={-1}
               role="dialog" aria-modal="true" aria-label={`Account: ${user.name}`}
               style={{
            position: 'absolute', right: 0, top: '110%', zIndex: 1401, width: 320,
            background: 'white', color: '#1f2328', borderRadius: 11,
            border: '1px solid #e4e5e0', boxShadow: '0 16px 48px rgba(31,35,40,0.25)',
            padding: '14px 16px', textAlign: 'left', outline: 'none',
          }}>
            <div style={{ fontSize: 13.5, fontWeight: 600 }}>{user.name}</div>
            <div style={{ fontSize: 12, color: '#6b7178' }}>{user.email}</div>
            {user.affiliation && (
              <div style={{ fontSize: 12, color: '#6b7178' }}>{user.affiliation}</div>
            )}

            <div style={{ borderTop: '1px solid #f6f7f4', margin: '11px 0 9px' }} />

            <label htmlFor={projectId} style={{ fontSize: 11.5, fontWeight: 700, color: '#6b7178',
                            textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              Project
            </label>
            {projects.length === 0 ? (
              <div style={{ fontSize: 12.5, color: '#2b3136', background: '#f8eabe',
                            borderRadius: 7, padding: '7px 9px', marginTop: 5, lineHeight: 1.5 }}>
                You are not a member of any project yet. Start one from Projects,
                or ask its owner to add you.
              </div>
            ) : (
              <>
                <div style={{ display: 'flex', gap: 6, marginTop: 5 }}>
                  <select id={projectId} value={selected} style={field}
                          onChange={(e) => setPicked(e.target.value)}>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>{p.name}</option>
                    ))}
                  </select>
                  <button style={{ ...smallBtn, flexShrink: 0 }} disabled={!selected}
                          onClick={() => {
                            setOpen(false)
                            session.setProject(selected)
                            navigate('project', [selected])
                          }}>Open</button>
                </div>
                <div style={{ fontSize: 11.5, color: '#4b5157', marginTop: 5, lineHeight: 1.5 }}>
                  {rights ? RIGHTS_LABEL[rights] : ''}
                </div>
              </>
            )}

            <div style={{ borderTop: '1px solid #f6f7f4', margin: '11px 0 9px' }} />

            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              <button style={smallBtn} onClick={() => goTo('settings')}>
                {user.has_saved_api_key ? 'Change API key' : 'Set API key'}
              </button>
              <button style={smallBtn} onClick={() => goTo('account')}>
                Change password
              </button>
            </div>

            <div style={{ borderTop: '1px solid #f6f7f4', margin: '11px 0 9px' }} />
            <SignOutButton signOut={session.signOut}
              style={{ ...smallBtn, color: '#8d3621', borderColor: '#f3cdbd' }} />
          </div>
        </>
      )}
    </div>
  )
}

const smallBtn: React.CSSProperties = {
  fontSize: 12, padding: '5px 10px', borderRadius: 6,
  border: '1px solid #c9ccc6', background: 'white', color: '#3f464c', cursor: 'pointer',
}
