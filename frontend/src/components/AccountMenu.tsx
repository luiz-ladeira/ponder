/**
 * The signed-in user's own corner: which project they are in, what they may
 * do in it, their key, their password, and the way out.
 *
 * The rights line is shown rather than implied. A curator who finds the
 * re-assess button missing should be able to see why in one glance instead of
 * concluding the app is broken.
 */
import axios from 'axios'
import { useId, useState } from 'react'
import { apiError, type SessionState } from '../session'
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

export default function AccountMenu({ session, onAdmin }: {
  session: SessionState
  onAdmin: () => void
}) {
  const [open, setOpen] = useState(false)
  const [panel, setPanel] = useState<'none' | 'key' | 'password'>('none')
  const [apiKey, setApiKey] = useState('')
  const [remember, setRemember] = useState(false)
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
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

  async function saveKey() {
    setBusy(true); setMsg('')
    try {
      const r = await axios.post('/api/auth/api-key', { api_key: apiKey, remember })
      setMsg(apiKey
        ? (r.data?.stored ? 'Key saved for future sessions.' : 'Key set for this session.')
        : 'Key cleared.')
      setApiKey('')
      await session.refresh()
    } catch (e) { setMsg(apiError(e)) } finally { setBusy(false) }
  }

  async function savePassword() {
    setBusy(true); setMsg('')
    try {
      await axios.post('/api/auth/password', { current_password: current, new_password: next })
      setMsg('Password changed.'); setCurrent(''); setNext('')
    } catch (e) { setMsg(apiError(e)) } finally { setBusy(false) }
  }

  return (
    <div style={{ position: 'relative' }}>
      <button onClick={() => setOpen(!open)} style={btn}
              aria-haspopup="dialog" aria-expanded={open}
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
                <select id={projectId} value={activeProject?.id || ''} style={{ ...field, marginTop: 5 }}
                        onChange={(e) => { session.setProject(e.target.value); navigate('project', [e.target.value]) }}>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
                <div style={{ fontSize: 11.5, color: '#4b5157', marginTop: 5, lineHeight: 1.5 }}>
                  {rights ? RIGHTS_LABEL[rights] : ''}
                </div>
              </>
            )}

            <div style={{ borderTop: '1px solid #f6f7f4', margin: '11px 0 9px' }} />

            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              <button style={smallBtn} onClick={() => { setPanel(panel === 'key' ? 'none' : 'key'); setMsg('') }}>
                {user.has_saved_api_key ? 'Change API key' : 'Set API key'}
              </button>
              <button style={smallBtn} onClick={() => { setPanel(panel === 'password' ? 'none' : 'password'); setMsg('') }}>
                Change password
              </button>
              {user.role === 'admin' && (
                <button style={smallBtn} onClick={() => { setOpen(false); onAdmin() }}>
                  Administration
                </button>
              )}
            </div>

            {panel === 'key' && (
              <div style={{ marginTop: 10 }}>
                <input style={field} type="password" placeholder="sk-ant-… (empty to clear)" aria-label="API key (empty to clear)"
                       value={apiKey} autoComplete="off"
                       onChange={(e) => setApiKey(e.target.value)} />
                <label style={{ display: 'flex', gap: 6, alignItems: 'flex-start',
                                fontSize: 11.5, color: '#4b5157', marginTop: 7, lineHeight: 1.5 }}>
                  <input type="checkbox" checked={remember} style={{ marginTop: 2 }}
                         onChange={(e) => setRemember(e.target.checked)} />
                  <span>Keep it for next time. Unticked, it lasts this session only.</span>
                </label>
                <button style={{ ...smallBtn, marginTop: 8 }} disabled={busy} onClick={saveKey}>
                  {busy ? 'Saving…' : 'Save key'}
                </button>
              </div>
            )}

            {panel === 'password' && (
              <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 7 }}>
                <input style={field} type="password" placeholder="Current password" aria-label="Current password" autoComplete="current-password"
                       value={current} onChange={(e) => setCurrent(e.target.value)} />
                <input style={field} type="password" placeholder="New password (10+ characters)" aria-label="New password (10 or more characters)" autoComplete="new-password"
                       value={next} onChange={(e) => setNext(e.target.value)} />
                <button style={smallBtn} disabled={busy} onClick={savePassword}>
                  {busy ? 'Saving…' : 'Change password'}
                </button>
              </div>
            )}

            {msg && (
              <div role="status" style={{ fontSize: 12, color: '#3f464c', marginTop: 9 }}>{msg}</div>
            )}

            <div style={{ borderTop: '1px solid #f6f7f4', margin: '11px 0 9px' }} />
            <button style={{ ...smallBtn, color: '#8d3621', borderColor: '#f3cdbd' }}
                    onClick={() => { setOpen(false); void session.signOut() }}>
              Sign out
            </button>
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
