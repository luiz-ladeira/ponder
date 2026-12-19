/**
 * Project settings: the new-project form (any approved user) and, for the
 * owner or a tool administrator, the same form to edit it and hand it over.
 *
 * "Start as" is a starting point, not a lock: both cards may be on, and the
 * other kind of work can always be added later. One card sets `start_mode`
 * to that kind; both or neither leaves it unsaid, because the column holds a
 * single value.
 */
import BackLabel from './BackLabel'
import axios from 'axios'
import { useEffect, useState } from 'react'
import { apiError } from '../session'
import { Card, Heading, MUTED, btn, primaryBtn } from './Console'
import EvidenceBankNotice from './EvidenceBankNotice'

const RULE = '#c9ccc6'
const input: React.CSSProperties = { display: 'block', width: '100%', boxSizing: 'border-box',
  fontSize: 13, padding: '8px 10px', borderRadius: 8, border: `1px solid ${RULE}`, margin: '4px 0 14px' }
const label: React.CSSProperties = { fontWeight: 600, fontSize: 12.5, color: MUTED }

const CARDS = [
  { key: 'ker', title: 'KER project',
    text: 'Assess single key event relationships against the literature.' },
  { key: 'aop', title: 'AOP project',
    text: 'Assemble and assess a whole adverse outcome pathway.' },
] as const

type Mode = 'ker' | 'aop'

/** The `start_mode` the two cards stand for, or undefined when unsaid. */
export function startModeOf(picked: Set<Mode>): Mode | undefined {
  return picked.size === 1 ? [...picked][0] : undefined
}

interface Member { user_id: string; name: string; rights: string }

export default function ProjectSettings({ projectId, isAdmin, onDone, onCancel }: {
  /** Set to edit that project; absent to create a new one. */
  projectId?: string
  isAdmin: boolean
  /** Called with the project id once saved (created, edited or handed over). */
  onDone: (projectId: string) => void
  onCancel: () => void
}) {
  const editing = !!projectId
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [picked, setPicked] = useState<Set<Mode>>(new Set())
  const [allowed, setAllowed] = useState(!editing)
  const [loaded, setLoaded] = useState(!editing)
  const [members, setMembers] = useState<Member[]>([])
  const [ownerId, setOwnerId] = useState('')
  const [newOwner, setNewOwner] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!projectId) return
    let live = true
    axios.get(`/api/projects/${encodeURIComponent(projectId)}/summary`).then((r) => {
      if (!live) return
      const p = r.data?.project ?? {}
      setName(p.name ?? ''); setDescription(p.description ?? '')
      setPicked(new Set(p.start_mode ? [p.start_mode as Mode] : []))
      setOwnerId(p.owner_id ?? '')
      setAllowed(!!r.data?.is_owner || isAdmin)
      setLoaded(true)
    }).catch((e) => { if (live) { setError(apiError(e)); setLoaded(true) } })
    axios.get(`/api/projects/${encodeURIComponent(projectId)}/members`)
      .then((r) => { if (live) setMembers(r.data?.members ?? []) })
      .catch(() => undefined)
    return () => { live = false }
  }, [projectId, isAdmin])

  const toggle = (k: Mode) => setPicked((s) => {
    const next = new Set(s)
    if (next.has(k)) next.delete(k); else next.add(k)
    return next
  })

  async function run(fn: () => Promise<string>) {
    setBusy(true); setError('')
    try { onDone(await fn()) } catch (e) { setError(apiError(e)) } finally { setBusy(false) }
  }

  const save = () => run(async () => {
    const body = { name: name.trim(), description: description.trim(),
                   ...(startModeOf(picked) ? { start_mode: startModeOf(picked) } : {}) }
    if (projectId) {
      await axios.patch(`/api/projects/${encodeURIComponent(projectId)}`, body)
      return projectId
    }
    const r = await axios.post('/api/projects', body)
    return String(r.data?.id)
  })

  const transfer = () => run(async () => {
    await axios.post(`/api/projects/${encodeURIComponent(projectId!)}/transfer-owner`,
      { user_id: newOwner })
    return projectId!
  })

  const crumb = (
    <button onClick={onCancel} style={{ ...btn, marginBottom: 14 }}>
      <BackLabel text={editing ? '← Project' : '← Projects'} /></button>
  )
  if (!loaded) {
    return <>{crumb}<Card><div role="status" style={{ fontSize: 13.5, color: MUTED }}>Loading…</div></Card></>
  }
  if (!allowed) {
    return (
      <>
        {crumb}
        <Card><p role="alert" style={{ margin: 0, fontSize: 13.5, color: '#8d3621' }}>
          {error || 'Only the project owner may change these settings.'}</p></Card>
      </>
    )
  }
  const candidates = members.filter((m) => m.rights === 'full' && m.user_id !== ownerId)

  return (
    <div style={{ maxWidth: 680 }}>
      {crumb}
      <Heading title={editing ? 'Project settings' : 'New project'}
        sub={editing ? 'Name, description and who owns the project.'
          : 'A project holds assessments and the people who may see them. You own it.'} />
      <div role="status" style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden',
        clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap' }}>{busy ? 'Saving…' : ''}</div>
      {error && <div role="alert" style={{ color: '#8d3621', background: '#f3d0c3',
        padding: '10px 13px', borderRadius: 8, marginBottom: 14, fontSize: 13 }}>{error}</div>}

      <Card>
        <label htmlFor="ps-name" style={label}>Name</label>
        <input id="ps-name" value={name} onChange={(e) => setName(e.target.value)} style={input} />
        <label htmlFor="ps-desc" style={label}>Description (optional)</label>
        <textarea id="ps-desc" value={description} rows={3}
          onChange={(e) => setDescription(e.target.value)} style={input} />

        <fieldset style={{ border: 'none', padding: 0, margin: '0 0 8px' }}>
          <legend style={label}>Start as</legend>
          <div style={{ display: 'flex', gap: 10, marginTop: 6, flexWrap: 'wrap' }}>
            {CARDS.map((c) => (
              <label key={c.key} style={{ flex: '1 1 220px', borderRadius: 10, padding: 12,
                cursor: 'pointer', fontSize: 13,
                border: `1px solid ${picked.has(c.key) ? '#3f464c' : RULE}` }}>
                <input type="checkbox" checked={picked.has(c.key)}
                  onChange={() => toggle(c.key)} /> <strong>{c.title}</strong>
                <div style={{ color: MUTED, marginTop: 4 }}>{c.text}</div>
              </label>
            ))}
          </div>
          <p style={{ fontSize: 12.5, color: MUTED }}>
            This is only a starting point. You can add the other kind of work to the
            project later.
          </p>
        </fieldset>

        <div style={{ display: 'flex', gap: 8 }}>
          <button style={{ ...primaryBtn, ...(busy || !name.trim() ? { opacity: 0.5 } : {}) }}
            onClick={save} disabled={busy || !name.trim()}>
            {editing ? 'Save changes' : 'Create project'}
          </button>
          <button style={btn} onClick={onCancel}>Cancel</button>
        </div>
        {!editing && <div style={{ marginTop: 14 }}><EvidenceBankNotice /></div>}
      </Card>

      {editing && (
        <Card title="Transfer ownership"
          note="The new owner must already be a full-access member of this project.">
          <label htmlFor="ps-owner" style={{ fontSize: 12.5 }}>New owner</label>{' '}
          <select id="ps-owner" value={newOwner} onChange={(e) => setNewOwner(e.target.value)}>
            <option value="">Choose a member…</option>
            {candidates.map((m) => <option key={m.user_id} value={m.user_id}>{m.name}</option>)}
          </select>{' '}
          <button style={{ ...btn, ...(busy || !newOwner ? { opacity: 0.5 } : {}) }}
            onClick={transfer} disabled={busy || !newOwner}>Transfer</button>
        </Card>
      )}
    </div>
  )
}
