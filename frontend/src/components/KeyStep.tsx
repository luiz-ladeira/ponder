/**
 * The key step, shown to anyone who starts an assessment without a key. There
 * is no installation key, so every user, the administrator too, saves their
 * own, via the same route as the account menu: for this session only, or kept
 * for next time. With sign-in off it is held in this browser session.
 */
import axios from 'axios'
import { useState } from 'react'
import { apiError, setLocalKey, type SessionState } from '../session'

export default function KeyStep({ session, onSaved, embedded = false }: {
  session: SessionState
  onSaved: () => void
  /** Inside a console tab: the tab has its own heading, so no title and no centring. */
  embedded?: boolean
}) {
  const [apiKey, setApiKey] = useState('')
  const [remember, setRemember] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function save() {
    setBusy(true); setError('')
    try {
      // Without sign-in there is no account to keep it in: this browser session holds it.
      if (!session.authEnabled) setLocalKey(apiKey.trim())
      else await axios.post('/api/auth/api-key', { api_key: apiKey.trim(), remember })
      await session.refresh()
      onSaved()
    } catch (e) { setError(apiError(e)) } finally { setBusy(false) }
  }

  return (
    <div style={embedded ? { maxWidth: 480 } : { maxWidth: 480, margin: '4rem auto', padding: '0 1rem' }}>
      {!embedded && <h1 style={{ fontSize: '1.4rem', marginBottom: 6 }}>Add your API key to start</h1>}
      <p style={{ fontSize: 14, color: '#6b7178', lineHeight: 1.5 }}>
        An assessment calls the language model, and this installation has no shared key.
        Your key is stored encrypted and used only for your own runs.
        Reading projects, evidence and the catalogue never needs one.
      </p>
      <label htmlFor="key-step-input" style={{ display: 'block', fontSize: 13, fontWeight: 600, margin: '14px 0 6px' }}>
        Anthropic API key
        <a href="https://platform.claude.com/settings/keys" target="_blank" rel="noreferrer"
           style={{ fontSize: 11, marginLeft: 8, fontWeight: 400 }}>Get key</a>
      </label>
      <input id="key-step-input" type="password" autoComplete="off" placeholder="sk-ant-…"
             value={apiKey} onChange={(e) => setApiKey(e.target.value)}
             onKeyDown={(e) => e.key === 'Enter' && apiKey.trim() && !busy && save()}
             style={{ width: '100%', padding: '0.6rem 0.9rem', borderRadius: 8, border: '1.5px solid #c9ccc6', fontSize: 14, boxSizing: 'border-box' }} />
      <label style={{ display: 'flex', gap: 6, fontSize: 12.5, color: '#4b5157', marginTop: 10 }}>
        <input type="checkbox" checked={remember} disabled={!session.authEnabled} onChange={(e) => setRemember(e.target.checked)} />
        Keep it for next time. Unticked, it lasts this session only.
      </label>
      {error && <div role="alert" style={{ marginTop: 12, padding: '8px 12px', background: '#f3d0c3', borderRadius: 6, color: '#8d3621', fontSize: 13 }}>{error}</div>}
      <button onClick={save} disabled={busy || !apiKey.trim()}
              style={{ marginTop: 16, width: '100%', padding: '0.65rem', borderRadius: 8, background: '#1f2328', color: 'white', border: 'none', fontSize: 14, fontWeight: 600, cursor: 'pointer' }}>
        {busy ? 'Saving…' : 'Save and continue'}
      </button>
    </div>
  )
}
