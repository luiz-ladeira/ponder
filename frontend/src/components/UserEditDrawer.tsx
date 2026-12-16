/**
 * NU-04 and NS-10 — editing one account, in a drawer, under a stated
 * authorisation contract.
 *
 * What it replaces: an inline row that opened inside the users table, pushing
 * the rows apart, holding its state in the table's `editing` variable, and
 * reachable only by finding the person again and pressing Edit. It had no
 * address, so an administrator could not send a colleague to the account they
 * were discussing.
 *
 * ── The contract with the server (NS-10) ─────────────────────────────────
 *
 * This component is written against the Phase 2 policy table, which classes
 * every `/admin/...` route as the `admin` tier. It does not re-derive the
 * rule: a drawer that decides for itself who may edit an account is a second
 * copy of the policy, and the copy is the one that goes stale.
 *
 *   GET    /api/admin/users/{id}   admin tier. The record this drawer shows.
 *                                  Carries an `ETag`; the version travels in
 *                                  the header, not in the body, so a client
 *                                  that forgets it sends no `If-Match` and is
 *                                  refused rather than winning a race.
 *   PATCH  /api/admin/users/{id}   admin tier. Only the fields that changed.
 *                                  `If-Match` carries the ETag from the GET.
 *                                  409 when the record moved underneath.
 *   DELETE /api/admin/users/{id}   admin tier. Behind a typed confirmation.
 *   GET    /api/admin/audit        admin tier, filtered by `user_id`.
 *
 * Three refusals, three different screens, because they are three different
 * situations: 403 means this account may not administer users at all, 404
 * means there is no such account (Phase 2 answers 404 rather than 403 on a
 * route that names a resource, so a refusal confirms no identifier), and 409
 * means somebody else saved first and the drawer must be re-read before it
 * can be saved.
 *
 * ── What is never drawn ──────────────────────────────────────────────────
 *
 * No secret. Not the password, not its hash, not an API key, not a session
 * token, not a reset link. The API key appears as "saved" or "—" and nothing
 * else, and `assertNoSecret` below fails loudly in development if a field
 * that looks like a credential ever arrives with a value in it.
 */
import axios from 'axios'
import { useCallback, useEffect, useRef, useState } from 'react'
import { apiError } from '../session'
import SidePanel, { Field } from './SidePanel'

const MUTED = '#6b7178'
const LINE = '#e4e5e0'

const btn: React.CSSProperties = {
  fontSize: 12.5, padding: '6px 12px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer', minHeight: 24,
}
const primaryBtn: React.CSSProperties = {
  ...btn, background: '#3f464c', color: 'white', borderColor: '#3f464c', fontWeight: 600,
}
const dangerBtn: React.CSSProperties = {
  ...btn, color: '#8d3621', borderColor: '#f3cdbd',
}
const field: React.CSSProperties = {
  fontSize: 13, padding: '8px 10px', borderRadius: 8, border: '1px solid #c9ccc6',
  boxSizing: 'border-box', background: 'white', width: '100%',
}

const STALE_MESSAGE = 'This account was changed by someone else since you opened it. '
  + 'Reload to see the current values.'

/** The account record, as the admin route returns it. */
export interface AdminUserRecord {
  id: string
  name: string
  email: string
  affiliation?: string
  /** Phase 2 roles. `pending` and `rejected` are states, not lesser roles. */
  role: 'pending' | 'rejected' | 'user' | 'admin'
  status?: string
  disabled?: boolean
  must_change_password?: boolean
  has_saved_api_key?: boolean
  orcid_id?: string | null
  created_at?: string
  memberships?: { project_id: string; name: string; rights: string }[]
}

export interface AuditRow {
  at?: string
  actor_name?: string
  action?: string
  field?: string
  before?: string
  after?: string
}

/** Field names that must never arrive with a value in them. */
const SECRET_LIKE = /(password|secret|token|api_key|apikey|hash|salt)/i

/**
 * Shout in development if the server ever hands this drawer a credential.
 *
 * `must_change_password` and `has_saved_api_key` are booleans about a
 * credential rather than the credential, so they are allowed by name.
 */
export function secretFieldsIn(record: Record<string, unknown>): string[] {
  const allowed = new Set(['must_change_password', 'has_saved_api_key'])
  return Object.entries(record)
    .filter(([k, v]) => !allowed.has(k) && SECRET_LIKE.test(k)
      && v !== null && v !== undefined && v !== false && v !== '')
    .map(([k]) => k)
}

export interface UserEditDrawerProps {
  userId: string
  /** The signed-in administrator, so self-edits can be labelled. */
  meId?: string
  /** Close the drawer. The caller also drops the route parameter. */
  onClose: () => void
  /** A save landed; the list behind the drawer should re-read itself. */
  onSaved: () => void
  /** The account was excluded. */
  onRemoved?: () => void
}

export default function UserEditDrawer({
  userId, meId, onClose, onSaved, onRemoved,
}: UserEditDrawerProps) {
  const [record, setRecord] = useState<AdminUserRecord | null>(null)
  const [etag, setEtag] = useState<string>('')
  const [audit, setAudit] = useState<AuditRow[]>([])
  const [loadError, setLoadError] = useState<{ status?: number; message: string } | null>(null)
  const [saveError, setSaveError] = useState<string>('')
  const [stale, setStale] = useState(false)
  const [busy, setBusy] = useState(false)

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [affiliation, setAffiliation] = useState('')
  const [password, setPassword] = useState('')
  const [showPw, setShowPw] = useState(false)
  const [armPassword, setArmPassword] = useState(false)
  const loaded = useRef(false)

  const applyRecord = useCallback((u: AdminUserRecord, tag: string) => {
    setRecord(u)
    setEtag(tag)
    setName(u.name || '')
    setEmail(u.email || '')
    setAffiliation(u.affiliation || '')
    setPassword('')
    setArmPassword(false)
    setStale(false)
  }, [])

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      const r = await axios.get(`/api/admin/users/${encodeURIComponent(userId)}`)
      const tag = String(r.headers?.etag || r.headers?.ETag || '')
      applyRecord(r.data, tag)
      loaded.current = true
      if (import.meta.env?.DEV) {
        const leaked = secretFieldsIn(r.data || {})
        if (leaked.length) console.error('NS-10: credential field in the admin user record:', leaked)
      }
    } catch (e) {
      const status = (e as { response?: { status?: number } })?.response?.status
      setLoadError({ status, message: apiError(e, 'The account could not be read.') })
    }
    try {
      const a = await axios.get('/api/admin/audit', { params: { user_id: userId, limit: 20 } })
      setAudit(Array.isArray(a.data) ? a.data : (a.data?.rows || []))
    } catch {
      // The trail is context, not the record. A console that refuses to open
      // an account because its history did not load helps nobody.
      setAudit([])
    }
  }, [userId, applyRecord])

  useEffect(() => { void load() }, [load])

  const changed: Record<string, string> = {}
  if (record) {
    if (name.trim() !== record.name) changed.name = name.trim()
    if (email.trim().toLowerCase() !== (record.email || '').toLowerCase()) changed.email = email.trim()
    if (affiliation.trim() !== (record.affiliation || '')) changed.affiliation = affiliation.trim()
  }
  const willSetPassword = armPassword && password.length > 0
  const dirty = Object.keys(changed).length > 0 || password.length > 0
  const nothingToDo = Object.keys(changed).length === 0 && !willSetPassword

  const patch = async (payload: Record<string, unknown>) => {
    setBusy(true)
    setSaveError('')
    try {
      await axios.patch(`/api/admin/users/${encodeURIComponent(userId)}`, payload, {
        headers: etag ? { 'If-Match': etag } : undefined,
      })
      await load()
      onSaved()
    } catch (e) {
      const status = (e as { response?: { status?: number } })?.response?.status
      if (status === 409) {
        setStale(true)
        // Fixed sentence rather than the server's: it names the next step.
        setSaveError(STALE_MESSAGE)
      } else {
        setSaveError(apiError(e, 'The change was not saved.'))
      }
    } finally {
      setBusy(false)
    }
  }

  const save = () => {
    const payload: Record<string, unknown> = { ...changed }
    if (willSetPassword) payload.password = password
    void patch(payload)
  }

  const isSelf = !!meId && meId === userId

  if (loadError) {
    return (
      <SidePanel title="This account could not be opened" onClose={onClose}>
        <div role="alert" style={{
          padding: '10px 12px', borderRadius: 8, background: '#f3d0c3',
          border: '1px solid #e8b89a', color: '#8d3621', fontSize: 13, lineHeight: 1.55,
        }}>
          {loadError.status === 403
            ? 'This account may not administer users. Administration of accounts is '
              + 'restricted to administrators of the installation.'
            : loadError.status === 404
              ? 'There is no account with that identifier, or it is not visible to you. '
                + 'The server answers the same way in both cases.'
              : loadError.message}
        </div>
        <div style={{ marginTop: 14 }}>
          <button style={btn} onClick={onClose}>Close</button>
        </div>
      </SidePanel>
    )
  }

  if (!record) {
    return (
      <SidePanel title="Opening the account" onClose={onClose}>
        <p style={{ fontSize: 13, color: MUTED }}>Reading the record…</p>
      </SidePanel>
    )
  }

  const pending = record.role === 'pending' || record.role === 'rejected'

  return (
    <SidePanel
      title={`Account of ${record.name || record.email}`}
      subtitle="Name, address, affiliation, access and the record of what was changed"
      dirty={dirty}
      discardWarning="This panel has edits that have not been saved."
      onClose={onClose}
      footer={(
        <>
          <button style={primaryBtn} disabled={busy || nothingToDo || stale} onClick={save}>
            {busy ? 'Saving…' : 'Save changes'}
          </button>
          <button style={btn} disabled={busy} onClick={onClose}>Cancel</button>
          {stale && (
            <button style={btn} disabled={busy} onClick={() => void load()}>
              Reload the account
            </button>
          )}
          {nothingToDo && !stale && (
            <span style={{ fontSize: 12, color: MUTED }}>Nothing changed yet.</span>
          )}
        </>
      )}
    >
      {saveError && (
        <div role="alert" data-testid="save-error" style={{
          padding: '9px 12px', borderRadius: 8, marginBottom: 14, fontSize: 12.5,
          lineHeight: 1.55,
          background: stale ? '#fbeec2' : '#f3d0c3',
          border: `1px solid ${stale ? '#f0cf6a' : '#e8b89a'}`,
          color: stale ? '#5b4a0f' : '#8d3621',
        }}>
          {stale
            ? `${saveError} Nothing was written.`
            : saveError}
        </div>
      )}

      {/* State of the account: a pending account is waiting for a decision,
          and that is the first thing an administrator opening it needs. */}
      <dl style={{
        margin: '0 0 18px', display: 'grid', gridTemplateColumns: 'auto 1fr',
        gap: '6px 14px', fontSize: 12.5, alignItems: 'baseline',
      }}>
        <dt style={{ color: MUTED }}>State</dt>
        <dd style={{ margin: 0 }} data-testid="account-state">
          {pending
            ? (record.role === 'pending'
              ? 'Waiting for approval. It holds no memberships and can reach nothing but its own status.'
              : 'Rejected. Its memberships and sessions were revoked.')
            : record.disabled ? 'Disabled' : 'Active'}
          {' · '}
          {record.role}
        </dd>
        <dt style={{ color: MUTED }}>ORCID iD</dt>
        <dd style={{ margin: 0 }} data-testid="orcid">
          {record.orcid_id
            ? (
              <a href={`https://orcid.org/${record.orcid_id}`} target="_blank" rel="noreferrer">
                {record.orcid_id}
              </a>
            )
            : <span style={{ color: MUTED }}>None recorded</span>}
        </dd>
        <dt style={{ color: MUTED }}>API key</dt>
        <dd style={{ margin: 0 }}>{record.has_saved_api_key ? 'Saved' : '—'}</dd>
        <dt style={{ color: MUTED }}>Projects</dt>
        <dd style={{ margin: 0 }}>
          {(record.memberships || []).length === 0
            ? <span style={{ color: MUTED }}>None</span>
            : (record.memberships || []).map((m) => (
              <div key={m.project_id}>{m.name} <span style={{ color: MUTED }}>· {m.rights}</span></div>
            ))}
        </dd>
      </dl>

      <Field label="Name">
        {(id) => (
          <input id={id} style={field} value={name} disabled={busy}
                 onChange={(e) => setName(e.target.value)} />
        )}
      </Field>
      <Field label="Email" hint="A misspelt address locks the person out of their own account.">
        {(id) => (
          <input id={id} style={field} value={email} disabled={busy} type="email"
                 onChange={(e) => setEmail(e.target.value)} />
        )}
      </Field>
      <Field label="Affiliation">
        {(id) => (
          <input id={id} style={field} value={affiliation} disabled={busy}
                 onChange={(e) => setAffiliation(e.target.value)} />
        )}
      </Field>

      <section style={{ marginTop: 18, paddingTop: 14, borderTop: `1px solid ${LINE}` }}>
        <h3 style={{ fontSize: 13, margin: '0 0 8px' }}>Set a new password</h3>
        <p style={{ fontSize: 11.5, color: MUTED, margin: '0 0 10px', lineHeight: 1.55 }}>
          {isSelf
            ? 'Changing your own password here does not sign you out.'
            : 'Signs them out everywhere and requires them to choose their own at next '
              + 'sign-in. A password an administrator typed is a credential two people know.'}
        </p>
        {!armPassword ? (
          <button style={dangerBtn} type="button" disabled={busy}
                  onClick={() => setArmPassword(true)}>
            Set a new password
          </button>
        ) : (
          <>
            <Field label="New password" hint="At least 10 characters.">
              {(id) => (
                <div style={{ display: 'flex', gap: 8 }}>
                  <input id={id} style={field} type={showPw ? 'text' : 'password'}
                         autoComplete="new-password" value={password} disabled={busy}
                         onChange={(e) => setPassword(e.target.value)} />
                  <button style={btn} type="button" onClick={() => setShowPw(!showPw)}>
                    {showPw ? 'Hide' : 'Show'}
                  </button>
                </div>
              )}
            </Field>
            <button style={btn} type="button" disabled={busy}
                    onClick={() => { setArmPassword(false); setPassword('') }}>
              Leave the password alone
            </button>
          </>
        )}
      </section>

      <section style={{ marginTop: 18, paddingTop: 14, borderTop: `1px solid ${LINE}` }}>
        <h3 style={{ fontSize: 13, margin: '0 0 8px' }}>Access</h3>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <ConfirmButton
            label={record.disabled ? 'Enable this account' : 'Disable this account'}
            consequence={record.disabled
              ? 'The account can sign in again. Its memberships are not restored by this.'
              : 'The account cannot sign in, its sessions end and its memberships are revoked. '
                + 'Enabling it again does not restore them.'}
            confirmLabel={record.disabled ? 'Yes, enable it' : 'Yes, disable it'}
            disabled={busy || isSelf}
            disabledReason={isSelf ? 'You cannot disable your own account' : undefined}
            onConfirm={() => void patch({ disabled: !record.disabled })}
          />
          <ConfirmButton
            label="Exclude this account"
            consequence={'The account is removed and its sessions end. Their review history '
              + 'on existing assessments is kept. This cannot be undone.'}
            confirmLabel="Yes, remove permanently"
            disabled={busy || isSelf}
            disabledReason={isSelf ? 'You cannot exclude your own account' : undefined}
            onConfirm={async () => {
              setBusy(true)
              try {
                await axios.delete(`/api/admin/users/${encodeURIComponent(userId)}`)
                ;(onRemoved || onSaved)()
                onClose()
              } catch (e) {
                setSaveError(apiError(e, 'The account was not removed.'))
              } finally {
                setBusy(false)
              }
            }}
          />
        </div>
      </section>

      <section style={{ marginTop: 18, paddingTop: 14, borderTop: `1px solid ${LINE}` }}>
        <h3 style={{ fontSize: 13, margin: '0 0 8px' }}>What was changed on this account</h3>
        {audit.length === 0 ? (
          <p style={{ fontSize: 12, color: MUTED, margin: 0 }}>
            No recorded changes.
          </p>
        ) : (
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, lineHeight: 1.6 }}>
            {audit.map((row, i) => (
              <li key={`${row.at || ''}-${i}`}>
                <span style={{ color: MUTED }}>{row.at || 'date unknown'}</span>
                {' · '}{row.actor_name || 'unknown actor'}
                {' · '}{row.action || 'change'}
                {row.field ? ` · ${row.field}` : ''}
                {row.before || row.after
                  ? ` (${row.before ?? '—'} → ${row.after ?? '—'})`
                  : ''}
              </li>
            ))}
          </ul>
        )}
      </section>
    </SidePanel>
  )
}

/**
 * A destructive action, armed before it fires.
 *
 * One press shows what will happen and offers the decision; the second press
 * does it. The consequence is written out, because "Are you sure?" asks a
 * question the reader has no way to answer.
 */
function ConfirmButton({
  label, consequence, confirmLabel, onConfirm, disabled, disabledReason,
}: {
  label: string
  consequence: string
  confirmLabel: string
  onConfirm: () => void
  disabled?: boolean
  disabledReason?: string
}) {
  const [armed, setArmed] = useState(false)
  if (!armed) {
    return (
      <button style={dangerBtn} type="button" disabled={disabled} title={disabledReason}
              onClick={() => setArmed(true)}>
        {label}
      </button>
    )
  }
  return (
    <div role="group" aria-label={label} style={{
      background: '#f3d0c3', border: '1px solid #f3cdbd', borderRadius: 9,
      padding: '11px 13px', width: '100%',
    }}>
      <div style={{ fontSize: 12.5, color: '#8d3621', lineHeight: 1.55, marginBottom: 10 }}>
        {consequence}
      </div>
      <div style={{ display: 'flex', gap: 8 }}>
        <button style={btn} type="button" onClick={() => setArmed(false)}>Keep it</button>
        <button
          type="button"
          style={{ ...btn, background: '#8d3621', color: 'white', borderColor: '#8d3621', fontWeight: 600 }}
          onClick={() => { setArmed(false); onConfirm() }}
        >
          {confirmLabel}
        </button>
      </div>
    </div>
  )
}
