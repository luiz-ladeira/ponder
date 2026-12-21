/**
 * Project settings: the new-project form (any approved user) and, for the
 * owner or a tool administrator, the same form to edit it and hand it over.
 *
 * The new-project form also sets who can see the project and who its first
 * members are. Members come from the people the creator already shares a
 * project with (`GET /api/people/known`); anyone else is added by an
 * administrator.
 */
import BackLabel from './BackLabel'
import axios from 'axios'
import { useEffect, useState } from 'react'
import { apiError } from '../session'
import { Card, Heading, MUTED, RIGHTS, btn, primaryBtn } from './Console'
import { type ProjectVisibility } from './ProjectAopControls'
import VisibilityChoice from './VisibilityChoice'

const RULE = '#c9ccc6'
const input: React.CSSProperties = { display: 'block', width: '100%', boxSizing: 'border-box',
  fontSize: 13, padding: '8px 10px', borderRadius: 8, border: `1px solid ${RULE}`, margin: '4px 0 14px' }
const label: React.CSSProperties = { fontWeight: 600, fontSize: 12.5, color: MUTED }
const MAX_MEMBERS = 20
const MEMBER_RIGHTS = RIGHTS.filter((r) => r.value !== 'full')

interface Member { user_id: string; name: string; rights: string }
interface Person { id: string; name: string; affiliation?: string }
interface NewMember { user_id: string; rights: string }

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
  const [visibility, setVisibility] = useState<ProjectVisibility>('private')
  const [people, setPeople] = useState<Person[]>([])
  const [peopleLoaded, setPeopleLoaded] = useState(editing)
  const [picked, setPicked] = useState<NewMember[]>([])
  const [allowed, setAllowed] = useState(!editing)
  const [loaded, setLoaded] = useState(!editing)
  const [members, setMembers] = useState<Member[]>([])
  const [ownerId, setOwnerId] = useState('')
  const [newOwner, setNewOwner] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (projectId) return
    let live = true
    axios.get('/api/people/known')
      .then((r) => { if (live) setPeople(r.data?.people ?? []) })
      .catch(() => undefined)
      .finally(() => { if (live) setPeopleLoaded(true) })
    return () => { live = false }
  }, [projectId])

  useEffect(() => {
    if (!projectId) return
    let live = true
    axios.get(`/api/projects/${encodeURIComponent(projectId)}/summary`).then((r) => {
      if (!live) return
      const p = r.data?.project ?? {}
      setName(p.name ?? ''); setDescription(p.description ?? '')
      setOwnerId(p.owner_id ?? '')
      setAllowed(!!r.data?.is_owner || isAdmin)
      setLoaded(true)
    }).catch((e) => { if (live) { setError(apiError(e)); setLoaded(true) } })
    axios.get(`/api/projects/${encodeURIComponent(projectId)}/members`)
      .then((r) => { if (live) setMembers(r.data?.members ?? []) })
      .catch(() => undefined)
    return () => { live = false }
  }, [projectId, isAdmin])

  async function run(fn: () => Promise<string>) {
    setBusy(true); setError('')
    try { onDone(await fn()) } catch (e) { setError(apiError(e)) } finally { setBusy(false) }
  }

  const save = () => run(async () => {
    const body = { name: name.trim(), description: description.trim() }
    if (projectId) {
      await axios.patch(`/api/projects/${encodeURIComponent(projectId)}`, body)
      return projectId
    }
    const r = await axios.post('/api/projects', {
      ...body, visibility,
      ...(picked.length ? { members: picked } : {}),
    })
    return String(r.data?.id)
  })

  const transfer = () => run(async () => {
    await axios.post(`/api/projects/${encodeURIComponent(projectId!)}/transfer-owner`,
      { user_id: newOwner })
    return projectId!
  })

  const unused = people.filter((p) => !picked.some((m) => m.user_id === p.id))
  const addMember = () => setPicked([...picked, { user_id: unused[0].id, rights: 'curator' }])
  const changeMember = (i: number, change: Partial<NewMember>) =>
    setPicked(picked.map((m, j) => (j === i ? { ...m, ...change } : m)))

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

        {!editing && (
          <>
            <VisibilityChoice idPrefix="ps" value={visibility} onChange={setVisibility} />
            <div style={{ ...label, margin: '16px 0 2px' }}>Members</div>
            <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 8px' }}>
              You are added as owner. Add others now or change members later.
            </p>
            {peopleLoaded && people.length === 0 ? (
              <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 14px' }}>
                You do not share a project with anyone yet. An administrator can add people
                to the project, or others can ask for access from the project page.
              </p>
            ) : (
              <>
                {picked.map((m, i) => (
                  <div key={m.user_id} style={{ display: 'flex', gap: 8, margin: '0 0 8px',
                    flexWrap: 'wrap' }}>
                    <select aria-label={`Member ${i + 1}`} value={m.user_id}
                      onChange={(e) => changeMember(i, { user_id: e.target.value })}>
                      {people.filter((p) => p.id === m.user_id
                        || !picked.some((o) => o.user_id === p.id)).map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}{p.affiliation ? `, ${p.affiliation}` : ''}
                        </option>
                      ))}
                    </select>
                    <select aria-label={`Rights of member ${i + 1}`} value={m.rights}
                      onChange={(e) => changeMember(i, { rights: e.target.value })}>
                      {MEMBER_RIGHTS.map((r) => (
                        <option key={r.value} value={r.value}>{r.label} ({r.hint.toLowerCase()})</option>
                      ))}
                    </select>
                    <button style={btn}
                      onClick={() => setPicked(picked.filter((_, j) => j !== i))}>Remove</button>
                  </div>
                ))}
                <button style={{ ...btn, margin: '0 0 14px' }} onClick={addMember}
                  disabled={!unused.length || picked.length >= MAX_MEMBERS}>Add member</button>
              </>
            )}
          </>
        )}

        <div style={{ display: 'flex', gap: 8 }}>
          <button style={{ ...primaryBtn, ...(busy || !name.trim() ? { opacity: 0.5 } : {}) }}
            onClick={save} disabled={busy || !name.trim()}>
            {editing ? 'Save changes' : 'Create project'}
          </button>
          <button style={btn} onClick={onCancel}>Cancel</button>
        </div>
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
