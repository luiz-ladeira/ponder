/**
 * The console: where you land after signing in, and where you leave from.
 *
 * It is a separate shell from the assessment app, with its own left bar. The
 * app's navigation is about one KER — its sections, its evidence, its
 * topics — and none of that exists until a project and an assessment have
 * been chosen. Showing it here would be navigation that goes nowhere.
 *
 * One component serves both roles. An administrator sees four more tabs than
 * a user; they are the same tabs they would see anyway, over the same data,
 * so a second near-identical screen would only be two places to fix a bug.
 */
import axios from 'axios'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { APP_NAME } from '../appInfo'
import { apiError, type Project, type Rights, type SessionState, type User } from '../session'
import { navigate, useHashRoute } from '../useHashRoute'
import Footer from './Footer'
import AopAssessmentsPanel from './AopAssessmentsPanel'
import DatabasePanel from './DatabasePanel'
import StatementsDatabasePanel from './StatementsDatabasePanel'
import UserEditDrawer from './UserEditDrawer'
import EvidenceBankNotice from './EvidenceBankNotice'

const INK = '#1f2328'
const MUTED = '#6b7178'
const PRIMARY = '#3f464c'

export interface EvalRow {
  id: string
  ker_id: string
  version: number
  project_id: string | null
  created_at?: string
  public_id?: string
  upstream_title?: string
  downstream_title?: string
  overall_woe?: string
}

type Tab = 'projects' | 'account' | 'users' | 'rights' | 'assessments' | 'aops' | 'statements'

const TABS: { id: Tab; label: string; admin: boolean; hint: string }[] = [
  { id: 'projects', label: 'Projects', admin: false,
    hint: 'Your projects, who shares them, and what is in them' },
  { id: 'account', label: 'Account', admin: false,
    hint: 'Your details, password and API key' },
  { id: 'users', label: 'Users', admin: true, hint: 'Every account' },
  { id: 'rights', label: 'Rights', admin: true,
    hint: 'What each rights level may do, across the whole installation' },
  // Named for what it holds. It listed KER assessments and was called
  // "Assessments", which left an assembled AOP with no place in the console
  // and no way to say that it had one (NU-06).
  { id: 'assessments', label: 'KER assessments', admin: true,
    hint: 'Every stored relationship assessment and which project it sits in' },
  { id: 'aops', label: 'AOP assessments', admin: true,
    hint: 'Every assembled AOP, how far it is, and whether it can be exported' },
  { id: 'statements', label: 'Statements', admin: true,
    hint: 'The statement bank across all assessments' },
]

const RIGHTS: { value: Rights; label: string; hint: string }[] = [
  { value: 'full', label: 'Full access', hint: 'Run, re-run, override, export' },
  { value: 'curator', label: 'Curator', hint: 'Accept and reject evidence only' },
  { value: 'read_only', label: 'Read only', hint: 'Read and export, change nothing' },
]

const cell: React.CSSProperties = {
  padding: '9px 11px', borderBottom: '1px solid #f6f7f4', fontSize: 13,
  color: '#3f464c', verticalAlign: 'top',
}
const th: React.CSSProperties = {
  padding: '8px 11px', borderBottom: '2px solid #d7d9d3', textAlign: 'left',
  background: '#3f464c', fontSize: 11, fontWeight: 700, color: '#ffffff', textTransform: 'uppercase',
  letterSpacing: '0.05em',
}
const btn: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
const primaryBtn: React.CSSProperties = {
  ...btn, background: PRIMARY, color: 'white', borderColor: PRIMARY, fontWeight: 600,
}
const field: React.CSSProperties = {
  fontSize: 13, padding: '8px 10px', borderRadius: 8, border: '1px solid #c9ccc6',
  boxSizing: 'border-box', background: 'white',
}
/** Visible to a screen reader, not on screen. One definition, used by every
 *  control in this console whose purpose is clear from its placeholder but
 *  not to anybody who cannot see the placeholder. */
const srOnlyLabel: React.CSSProperties = {
  position: 'absolute', width: 1, height: 1, padding: 0, margin: -1,
  overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap', border: 0,
}

export default function Console({ session, onOpenProject, onOpenEvaluation }: {
  session: SessionState
  /** Enter the assessment app with this project active. */
  onOpenProject: (projectId: string) => void
  onOpenEvaluation: (evalId: string) => void
}) {
  const isAdmin = session.user?.role === 'admin' || !session.authEnabled
  const [tab, setTab] = useState<Tab>('projects')
  // NU-04. The console's deep links live in the hash: `#/console/users/<id>`
  // opens that account's drawer. The drawer is therefore a place and not a
  // state variable — it can be linked to, reloaded into, and left with Back.
  const [, , routeParams] = useHashRoute()
  const editingUserId = routeParams[0] === 'users' ? (routeParams[1] || '') : ''
  // True when this console pushed the drawer's entry, so closing can pop it
  // rather than push a second one. A drawer that was deep-linked into has no
  // entry of ours behind it, and Back there belongs to the browser.
  const pushedDrawer = useRef(false)
  const openUser = (id: string) => {
    pushedDrawer.current = true
    navigate('console', ['users', id])
  }
  const closeUser = () => {
    if (pushedDrawer.current) {
      pushedDrawer.current = false
      window.history.back()
    } else {
      navigate('console')
    }
  }
  // A link straight into an account opens the tab that account belongs to.
  useEffect(() => { if (editingUserId) setTab('users') }, [editingUserId])
  const [users, setUsers] = useState<User[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [evaluations, setEvaluations] = useState<EvalRow[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      if (isAdmin) {
        const r = await axios.get('/api/admin/overview')
        setUsers(r.data.users || [])
        setProjects(r.data.projects || [])
        setEvaluations(r.data.evaluations || [])
      } else {
        const [ps, es] = await Promise.all([
          axios.get('/api/projects'), axios.get('/api/evaluations'),
        ])
        const list: Project[] = ps.data?.projects || []
        // Members come from a per-project call: a user may read the roster of
        // a project they are on, but there is no listing of everyone.
        const withMembers = await Promise.all(list.map(async (p) => {
          try {
            const m = await axios.get(`/api/projects/${p.id}/members`)
            return { ...p, members: m.data.members }
          } catch { return p }
        }))
        setProjects(withMembers)
        setEvaluations(es.data || [])
      }
      setError('')
    } catch (e) { setError(apiError(e, 'Could not load the console.')) }
  }, [isAdmin])

  useEffect(() => { void load() }, [load])

  async function act(fn: () => Promise<unknown>) {
    setBusy(true); setError('')
    try { await fn(); await load(); await session.refresh() }
    catch (e) { setError(apiError(e)) }
    finally { setBusy(false) }
  }

  const visible = TABS.filter((t) => isAdmin || !t.admin)
  const byProject = useMemo(() => {
    const m: Record<string, EvalRow[]> = {}
    for (const e of evaluations) {
      const k = e.project_id || '—'
      ;(m[k] ||= []).push(e)
    }
    return m
  }, [evaluations])

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column',
                  background: '#fcfcfb' }}>
      <header style={{
        background: INK, color: 'white', padding: '0 22px', height: 52,
        display: 'flex', alignItems: 'center', gap: 12, flexShrink: 0,
      }}>
        <strong style={{ fontSize: 16, letterSpacing: '-0.01em' }}>{APP_NAME}</strong>
        <span style={{ fontSize: 12.5, color: '#9aa0a6' }}>Console</span>
        <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 12 }}>
          <span style={{ fontSize: 12.5, color: '#c9ccc6' }}>
            {session.user ? `${session.user.name}${isAdmin ? ' · administrator' : ''}`
                          : 'local mode · no sign-in'}
          </span>
          {session.user && (
            <button onClick={() => void session.signOut()} style={{
              ...btn, background: 'transparent', color: '#9aa0a6',
              borderColor: '#3f464c',
            }}>Sign out</button>
          )}
        </div>
      </header>

      <div style={{ flex: 1, display: 'flex', minHeight: 0 }}>
        {/* ── the console's own left bar ──────────────────────────────── */}
        <nav style={{
          width: 212, flexShrink: 0, background: 'white',
          borderRight: '1px solid #e4e5e0', padding: '16px 10px',
          display: 'flex', flexDirection: 'column', gap: 2,
        }}>
          {visible.map((t) => (
            <button key={t.id} onClick={() => setTab(t.id)} title={t.hint} style={{
              textAlign: 'left', fontSize: 13.5, padding: '9px 12px', borderRadius: 8,
              border: 'none', cursor: 'pointer', fontWeight: tab === t.id ? 650 : 500,
              background: tab === t.id ? '#f0f1ee' : 'transparent',
              color: tab === t.id ? PRIMARY : '#3f464c',
            }}>{t.label}</button>
          ))}
          {isAdmin && (
            <div style={{
              marginTop: 'auto', fontSize: 11.5, color: MUTED, lineHeight: 1.5,
              padding: '10px 12px', borderTop: '1px solid #f6f7f4',
            }}>
              API keys are never shown anywhere in this console — only whether
              one is saved.
            </div>
          )}
        </nav>

        {/* ── the panel ───────────────────────────────────────────────── */}
        <main style={{ flex: 1, minWidth: 0, overflowY: 'auto', padding: '24px 28px 40px' }}>
          {/* Full width. There is no evidence panel on the right in the
              console, so capping the content leaves a dead margin and squeezes
              the tables for no reason. */}
          <div style={{ width: '100%' }}>
            {error && (
              <div style={{
                background: '#f3d0c3', border: '1px solid #f3cdbd', color: '#8d3621',
                borderRadius: 8, padding: '10px 13px', fontSize: 13, marginBottom: 16,
                lineHeight: 1.55,
              }}>{error}</div>
            )}

            {tab === 'projects' && (
              <ProjectsTab projects={projects} byProject={byProject} users={users}
                           isAdmin={isAdmin} busy={busy} act={act}
                           mayAdminister={(p) =>
                             isAdmin || (!!p.rights
                               && (session.matrix?.administer || ['full']).includes(p.rights))}
                           onOpenProject={onOpenProject}
                           onOpenEvaluation={onOpenEvaluation} />
            )}
            {tab === 'account' && <AccountTab session={session} />}
            {tab === 'users' && (
              <UsersTab users={users} meId={session.user?.id} busy={busy} act={act}
                        editingUserId={editingUserId} onEdit={openUser} />
            )}
            {tab === 'rights' && <RightsTab onSaved={() => session.refresh()} />}
            {tab === 'assessments' && (
              <DatabasePanel embedded admin projects={projects}
                             onClose={() => setTab('projects')}
                             onOpen={onOpenEvaluation} />
            )}
            {tab === 'aops' && <AopAssessmentsPanel />}
            {tab === 'statements' && (
              <StatementsDatabasePanel embedded onClose={() => setTab('projects')}
                                       onOpenEvaluation={onOpenEvaluation} />
            )}
          </div>
        </main>
      </div>

      <Footer />

      {/* NU-04. Mounted at the console root rather than inside the table, so
          the list keeps its scroll position and the drawer is not clipped by
          it. Only an administrator reaches the users tab at all; the drawer
          asks the server anyway and renders its refusal, because a control
          the interface decides not to show is not an authorisation rule. */}
      {editingUserId && (
        <UserEditDrawer
          userId={editingUserId}
          meId={session.user?.id}
          onClose={closeUser}
          onSaved={() => { void load(); void session.refresh() }}
          onRemoved={() => { void load() }}
        />
      )}
    </div>
  )
}

/* ── projects ─────────────────────────────────────────────────────────── */

function ProjectsTab({ projects, byProject, users, isAdmin, busy, act,
                       mayAdminister, onOpenProject, onOpenEvaluation }: {
  projects: Project[]
  byProject: Record<string, EvalRow[]>
  users: User[]
  isAdmin: boolean
  busy: boolean
  act: (fn: () => Promise<unknown>) => void
  /** Whether the caller may manage membership of THIS project. True for a
   *  system administrator, and for the project's own administrator — the
   *  rights level the creator holds. */
  mayAdminister: (p: Project) => boolean
  onOpenProject: (id: string) => void
  onOpenEvaluation: (id: string) => void
}) {
  const [draft, setDraft] = useState({ name: '', description: '' })
  // Collapsed by default past a handful: a console with twenty projects is a
  // list to scan, not twenty member tables to scroll past. The one project a
  // person has is open, because collapsing a list of one helps nobody.
  const [open, setOpen] = useState<Set<string>>(
    () => new Set(projects.length <= 3 ? projects.map((p) => p.id) : []))
  const toggle = (id: string) => setOpen((s) => {
    const next = new Set(s)
    if (next.has(id)) next.delete(id); else next.add(id)
    return next
  })
  return (
    <>
      <Heading title="Projects"
               sub="Open one to work in it. Everything you run is stored in the project it was started from." />

      {projects.length === 0 && (
        <Empty text={isAdmin
          ? 'No projects yet. Create one below.'
          : 'You are not a member of any project yet. An administrator has to grant you access before you can open or run an assessment.'} />
      )}

      {projects.map((p) => {
        const kers = byProject[p.id] || []
        return (
          <section key={p.id} style={{
            background: 'white', border: '1px solid #e4e5e0', borderRadius: 12,
            padding: '16px 18px', marginBottom: 14,
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
              <button onClick={() => toggle(p.id)}
                aria-expanded={open.has(p.id)}
                title={open.has(p.id) ? 'Collapse' : 'Expand'}
                style={{ background: 'none', border: 'none', cursor: 'pointer',
                         padding: 0, fontSize: 12, color: MUTED, width: 12 }}>
                {open.has(p.id) ? '▾' : '▸'}
              </button>
              {p.public_id && (
                <span title="This project's permanent code — quote it in an email"
                      style={{ fontSize: 11.5, color: MUTED, fontFamily: 'ui-monospace, monospace' }}>
                  {p.public_id}
                </span>
              )}
              <h3 style={{ fontSize: 16, margin: 0, color: INK, cursor: 'pointer' }}
                  onClick={() => toggle(p.id)}>{p.name}</h3>
              {p.rights && (
                <span style={{
                  fontSize: 11, fontWeight: 700, textTransform: 'uppercase',
                  letterSpacing: '0.04em', color: PRIMARY, background: '#f0f1ee',
                  borderRadius: 999, padding: '2px 9px',
                }}>{RIGHTS.find((r) => r.value === p.rights)?.label || p.rights}</span>
              )}
              <span style={{ fontSize: 12.5, color: MUTED }}>
                {kers.length} assessment{kers.length === 1 ? '' : 's'}
              </span>
              <div style={{ marginLeft: 'auto', display: 'flex', gap: 7 }}>
                <button style={primaryBtn} onClick={() => onOpenProject(p.id)}>
                  Open project →
                </button>
                {isAdmin && (
                  <ConfirmDelete
                    label="Exclude"
                    what={`the project “${p.name}”`}
                    consequence="Its members lose access to it. Assessments inside it must be moved first."
                    busy={busy}
                    onConfirm={() => act(() => axios.delete(`/api/admin/projects/${p.id}`))}
                  />
                )}
              </div>
            </div>
            {p.description && (
              <p style={{ fontSize: 13, color: MUTED, margin: '6px 0 0' }}>{p.description}</p>
            )}

            {/* members */}
            {open.has(p.id) && (
            <div style={{ marginTop: 14 }}>
              <SubHeading text="Members" />
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <tbody>
                  {(p.members || []).map((m) => (
                    <tr key={m.user_id}>
                      <td style={{ ...cell, width: '45%' }}>
                        {m.name}
                        <span style={{ color: MUTED }}> · {m.email}</span>
                        {m.user_id === p.owner_id && (
                          <span style={{ color: '#3f464c', fontSize: 11.5 }}> · owner</span>
                        )}
                      </td>
                      <td style={cell}>{m.affiliation || '—'}</td>
                      <td style={{ ...cell, width: 170 }}>
                        {/* Phase 2 removed `POST /projects/{id}/members`:
                            granting access is an administrator's act now, and
                            the route a project administrator used is gone.
                            The control is therefore shown to a system
                            administrator only; everyone else reads the level.
                            Offering a select that the server refuses is worse
                            than not offering it. */}
                        {isAdmin ? (
                          <select value={m.rights} disabled={busy}
                            aria-label={`Rights of ${m.name} in ${p.name}`}
                            onChange={(e) => act(() => axios.post(
                              `/api/admin/projects/${p.id}/members`,
                              { user_id: m.user_id, rights: e.target.value }))}
                            style={{ ...field, padding: '4px 7px', fontSize: 12 }}>
                            {RIGHTS.map((r) => (
                              <option key={r.value} value={r.value}>{r.label}</option>
                            ))}
                          </select>
                        ) : (
                          <span style={{ fontSize: 12.5, color: MUTED }}>
                            {RIGHTS.find((r) => r.value === m.rights)?.label || m.rights}
                          </span>
                        )}
                      </td>
                      <td style={{ ...cell, width: 110 }}>
                        {isAdmin && m.user_id !== p.owner_id && (
                          <button style={btn} disabled={busy}
                            onClick={() => act(() => axios.delete(
                              `/api/admin/projects/${p.id}/members/${m.user_id}`))}>
                            Revoke
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {isAdmin ? (
                <GrantRow users={users} members={p.members || []} busy={busy}
                  onGrant={(uid, rights) => act(() => axios.post(
                    `/api/admin/projects/${p.id}/members`, { user_id: uid, rights }))} />
              ) : mayAdminister(p) ? (
                <p style={{ fontSize: 12, color: MUTED, lineHeight: 1.6, margin: '10px 0 0' }}>
                  Access to a project is granted by an administrator of the
                  installation. The grant-by-address control that stood here asked
                  the server whether an address had an account, which answered a
                  question about the installation to anyone who could create a
                  project. Somebody who needs access to this project asks for it
                  from their own console, and an administrator decides.
                </p>
              ) : null}
            </div>
            )}

            {/* assessments inside */}
            {open.has(p.id) && kers.length > 0 && (
              <div style={{ marginTop: 14 }}>
                <SubHeading text="Key event relationships" />
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7 }}>
                  {kers.map((e) => (
                    <button key={e.id} onClick={() => onOpenEvaluation(e.id)}
                      title={e.upstream_title && e.downstream_title
                        ? `${e.upstream_title} → ${e.downstream_title}` : undefined}
                      style={{ ...btn, fontSize: 12 }}>
                      KER {e.ker_id} <span style={{ color: MUTED }}>v{e.version}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </section>
        )
      })}

      {/* Phase 2 removed `POST /projects`. Creating a project is an
          administrator's act; a user who needs one asks for it. Both halves
          are shown here, each to the person who can act on it. */}
      {isAdmin ? (
        <div style={{ marginTop: 20 }}>
          <SubHeading text="New project" />
          <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 10px',
                      lineHeight: 1.55 }}>
            A project holds assessments and the people who may see them. You
            decide who is in it; a rights level inside a project gives no
            access to anything else.
          </p>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <label style={{ ...srOnlyLabel }} htmlFor="new-project-name">Project name</label>
            <input id="new-project-name" style={{ ...field, width: 230 }} placeholder="Name"
                   value={draft.name}
                   onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
            <label style={{ ...srOnlyLabel }} htmlFor="new-project-desc">
              Project description, optional
            </label>
            <input id="new-project-desc" style={{ ...field, width: 340 }}
                   placeholder="Description (optional)"
                   value={draft.description}
                   onChange={(e) => setDraft({ ...draft, description: e.target.value })} />
            <button style={primaryBtn} disabled={busy || !draft.name.trim()}
              onClick={() => act(async () => {
                await axios.post('/api/admin/projects', draft)
                setDraft({ name: '', description: '' })
              })}>Create</button>
          </div>
          {/* NP-04. Beside the decision, not in a document somebody reads
              afterwards: whoever creates the project is choosing on behalf of
              everyone who will work in it. */}
          <div style={{ marginTop: 12 }}>
            <EvidenceBankNotice />
          </div>
        </div>
      ) : (
        <div style={{ marginTop: 20 }}>
          <SubHeading text="Access to another project" />
          <RequestMembershipRow busy={busy} act={act} />
          <div style={{ marginTop: 12 }}>
            <EvidenceBankNotice />
          </div>
        </div>
      )}
    </>
  )
}

/* ── users ────────────────────────────────────────────────────────────── */

function UsersTab({ users, meId, busy, act, editingUserId, onEdit }: {
  users: User[]
  meId?: string
  busy: boolean
  act: (fn: () => Promise<unknown>) => void
  /** The account whose drawer is open, from the route. */
  editingUserId: string
  /** Open that account's drawer, which is a navigation (NU-04). */
  onEdit: (id: string) => void
}) {
  const [draft, setDraft] = useState({
    name: '', email: '', password: '', affiliation: '', role: 'user',
  })
  return (
    <>
      <Heading title="Users"
               sub="Accounts are created here; there is no public sign-up. Disabling is reversible — excluding is not." />
      <table style={{ width: '100%', borderCollapse: 'collapse', background: 'white',
                      border: '1px solid #e4e5e0', borderRadius: 10, marginBottom: 26 }}>
        <thead><tr>
          <th style={th}>Name</th><th style={th}>Email</th><th style={th}>Affiliation</th>
          <th style={th}>Role</th><th style={th}>Projects</th>
          <th style={th}>Key</th><th style={th}>Status</th><th style={th}></th>
        </tr></thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id} style={{ opacity: u.disabled ? 0.55 : 1 }}>
              <td style={cell}>{u.name}
                {u.id === meId && <span style={{ color: MUTED, fontSize: 11.5 }}> (you)</span>}
              </td>
              <td style={cell}>{u.email}</td>
              <td style={cell}>{u.affiliation || '—'}</td>
              <td style={cell}>
                <select value={u.role} disabled={busy || u.id === meId}
                  title={u.id === meId ? 'You cannot change your own role' : ''}
                  onChange={(e) => act(() => axios.patch(
                    `/api/admin/users/${u.id}`, { role: e.target.value }))}
                  style={{ ...field, padding: '3px 6px', fontSize: 12 }}>
                  <option value="user">user</option>
                  <option value="admin">admin</option>
                </select>
              </td>
              <td style={{ ...cell, fontSize: 12 }}>
                {(u.memberships || []).length === 0
                  ? <span style={{ color: '#9aa0a6' }}>none</span>
                  : (u.memberships || []).map((m) => (
                    <div key={m.project_id}>{m.name}
                      <span style={{ color: MUTED }}> · {m.rights}</span></div>))}
              </td>
              <td style={cell}>{u.has_saved_api_key ? 'saved' : '—'}</td>
              <td style={cell}>{u.disabled ? 'disabled' : 'active'}</td>
              <td style={{ ...cell, whiteSpace: 'nowrap' }}>
                {/* Named for the account it opens. "Edit" repeated down a
                    column tells a reader moving by links nothing about where
                    any of them goes. */}
                <a
                  href={`#/console/users/${encodeURIComponent(u.id)}`}
                  aria-label={`Edit the account of ${u.name}`}
                  aria-current={editingUserId === u.id ? 'true' : undefined}
                  onClick={(e) => { e.preventDefault(); onEdit(u.id) }}
                  style={{
                    ...btn, display: 'inline-block', textDecoration: 'none',
                    borderColor: editingUserId === u.id ? PRIMARY : '#c9ccc6',
                  }}
                >
                  Edit
                </a>{' '}
                <button style={btn} disabled={busy || u.id === meId}
                  title={u.id === meId ? 'You cannot disable your own account' : ''}
                  onClick={() => act(() => axios.patch(
                    `/api/admin/users/${u.id}`, { disabled: !u.disabled }))}>
                  {u.disabled ? 'Enable' : 'Disable'}
                </button>{' '}
                {u.id !== meId && (
                  <ConfirmDelete
                    label="Exclude"
                    what={`${u.name} (${u.email})`}
                    consequence="The account is removed and its sessions end. Their review history on existing assessments is kept."
                    busy={busy}
                    onConfirm={() => act(() => axios.delete(`/api/admin/users/${u.id}`))}
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <SubHeading text="Invite someone" />
      <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 10px', lineHeight: 1.55 }}>
        You set the first password and pass it on out of band. They must change
        it at first sign-in, so it stops being a credential you also hold.
      </p>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <input style={{ ...field, width: 150 }} placeholder="Name" value={draft.name}
               onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
        <input style={{ ...field, width: 210 }} placeholder="Email" value={draft.email}
               onChange={(e) => setDraft({ ...draft, email: e.target.value })} />
        <input style={{ ...field, width: 170 }} placeholder="Affiliation"
               value={draft.affiliation}
               onChange={(e) => setDraft({ ...draft, affiliation: e.target.value })} />
        <input style={{ ...field, width: 180 }} type="password"
               placeholder="Initial password" value={draft.password}
               onChange={(e) => setDraft({ ...draft, password: e.target.value })} />
        <select style={field} value={draft.role}
                onChange={(e) => setDraft({ ...draft, role: e.target.value })}>
          <option value="user">user</option>
          <option value="admin">admin</option>
        </select>
        <button style={primaryBtn} disabled={busy}
          onClick={() => act(async () => {
            await axios.post('/api/admin/users', draft)
            setDraft({ name: '', email: '', password: '', affiliation: '', role: 'user' })
          })}>Create account</button>
      </div>
    </>
  )
}

/* The inline `EditUserRow` that lived here is gone (NU-04). Editing one
   account now opens `UserEditDrawer` at `#/console/users/<id>`: the list
   stays on screen and keeps its place, the panel has an address, and Back
   closes it. The authorisation contract it works to is documented in that
   file. */

/* ── rights ───────────────────────────────────────────────────────────── */

interface RightsPayload {
  rights: string[]
  capabilities: { key: string; label: string }[]
  matrix: Record<string, string[]>
  defaults: Record<string, string[]>
  rights_labels?: Record<string, string>
  /** The server's reading of the saved matrix. */
  warnings?: string[]
  note?: string
}

/**
 * The capability matrix, as an editable grid.
 *
 * This is the rule itself, not a description of it: the policy middleware
 * reads the same table on every request, and the rest of the interface asks
 * the server what a caller may do rather than keeping its own copy. So a tick
 * changed here changes what the server enforces and what every screen offers.
 *
 * Every cell can be changed. A system administrator is not governed by this
 * table, so no setting can lock anyone out of undoing it. What a setting
 * implies — a capability nobody holds, project creators unable to manage
 * their members, a level that may act but not read — is shown as a warning
 * while editing, computed by the server from the draft (a dry-run save), so
 * the console never describes the matrix differently from the server.
 */
function RightsTab({ onSaved }: { onSaved: () => void }) {
  const [data, setData] = useState<RightsPayload | null>(null)
  const [draft, setDraft] = useState<Record<string, string[]>>({})
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [warnings, setWarnings] = useState<string[]>([])

  const load = useCallback(async () => {
    try {
      const r = await axios.get('/api/admin/rights')
      setData(r.data); setDraft(r.data.matrix); setError('')
      setWarnings(r.data.warnings || [])
    } catch (e) { setError(apiError(e, 'Could not load the rights matrix.')) }
  }, [])
  useEffect(() => { void load() }, [load])

  // The server's reading of the draft, refreshed on every change. Latest
  // request wins: a slow reply for an older draft must not overwrite the
  // warnings for the current one.
  useEffect(() => {
    if (!data) return
    let live = true
    axios.put('/api/admin/rights', { matrix: draft, dry_run: true })
      .then((res) => { if (live) setWarnings(res.data.warnings || []) })
      .catch(() => { /* a malformed draft is reported on save */ })
    return () => { live = false }
  }, [draft, data])

  if (!data) {
    return error ? <Empty text={error} /> : <Empty text="Loading…" />
  }

  const dirty = JSON.stringify(
    Object.fromEntries(Object.entries(draft).map(([k, v]) => [k, [...v].sort()])),
  ) !== JSON.stringify(
    Object.fromEntries(Object.entries(data.matrix).map(([k, v]) => [k, [...v].sort()])),
  )

  const toggle = (cap: string, level: string) => {
    setDraft((d) => {
      const have = d[cap] || []
      return { ...d, [cap]: have.includes(level)
        ? have.filter((x) => x !== level) : [...have, level] }
    })
  }

  const LEVEL_LABEL: Record<string, string> = {
    full: 'Full access', curator: 'Curator', read_only: 'Read only',
  }

  return (
    <>
      <Heading title="Rights"
               sub="What each rights level may do. Changing a tick changes what the server enforces, everywhere in the app, from the next request." />

      {error && (
        <div style={{ background: '#f3d0c3', border: '1px solid #f3cdbd',
                      color: '#8d3621', borderRadius: 8, padding: '9px 12px',
                      fontSize: 13, marginBottom: 14 }}>{error}</div>
      )}

      <table style={{ width: '100%', borderCollapse: 'collapse', background: 'white',
                      border: '1px solid #e4e5e0', borderRadius: 10 }}>
        <thead><tr>
          <th style={th}>Can…</th>
          {data.rights.map((r) => (
            <th key={r} style={{ ...th, textAlign: 'center', width: 130 }}>
              {LEVEL_LABEL[r] || r}
            </th>
          ))}
        </tr></thead>
        <tbody>
          {data.capabilities.map((c) => (
            <tr key={c.key}>
              <td style={cell}>
                {c.label}
                <div style={{ fontSize: 11, color: MUTED,
                              fontFamily: 'ui-monospace, monospace' }}>{c.key}</div>
              </td>
              {data.rights.map((r) => {
                const on = (draft[c.key] || []).includes(r)
                return (
                  <td key={r} style={{ ...cell, textAlign: 'center' }}>
                    <input
                      type="checkbox"
                      checked={on}
                      disabled={busy}
                      onChange={() => toggle(c.key, r)}
                    />
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>

      <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginTop: 14,
                    flexWrap: 'wrap' }}>
        <button style={primaryBtn} disabled={busy || !dirty}
          title={dirty ? undefined : 'Nothing has changed'}
          onClick={async () => {
            setBusy(true); setMsg(''); setError('')
            try {
              await axios.put('/api/admin/rights', { matrix: draft })
              setMsg('Saved. It applies to the next request every user makes.')
              await load(); onSaved()
            } catch (e) { setError(apiError(e)) } finally { setBusy(false) }
          }}>Save rights</button>
        <button style={btn} disabled={busy || !dirty}
          onClick={() => { setDraft(data.matrix); setMsg('') }}>Discard changes</button>
        <button style={btn} disabled={busy}
          onClick={() => { setDraft(data.defaults); setMsg('') }}>
          Reset to the shipped defaults
        </button>
        {msg && <span style={{ fontSize: 12.5, color: '#3f464c' }}>{msg}</span>}
      </div>

      {warnings.length > 0 && (
        <div style={{ marginTop: 14, background: '#f8eabe', border: '1px solid #e0b73f',
                      borderRadius: 8, padding: '10px 14px', maxWidth: 760 }}>
          <div style={{ fontSize: 12.5, fontWeight: 600, color: '#2b3136', marginBottom: 6 }}>
            {dirty ? 'If saved, this table means:' : 'The table in force means:'}
          </div>
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            {warnings.map((w) => (
              <li key={w} style={{ fontSize: 12.5, color: '#3f464c', lineHeight: 1.6 }}>{w}</li>
            ))}
          </ul>
          <div style={{ fontSize: 11.5, color: '#3f464c', marginTop: 6 }}>
            These are consequences, not errors — any of them can be saved, and
            undone here later.
          </div>
        </div>
      )}

      {data.note && (
        <p style={{ fontSize: 12.5, color: MUTED, lineHeight: 1.65,
                    marginTop: 16, maxWidth: 760 }}>{data.note}</p>
      )}
      <p style={{ fontSize: 12.5, color: MUTED, lineHeight: 1.65, maxWidth: 760 }}>
        A system administrator holds every capability on every project and is
        not shown here — that is what the role is. These levels apply to
        project membership.
      </p>
    </>
  )
}

/* ── account ──────────────────────────────────────────────────────────── */

function AccountTab({ session }: { session: SessionState }) {
  const u = session.user
  const [name, setName] = useState(u?.name || '')
  const [affiliation, setAffiliation] = useState(u?.affiliation || '')
  const [model, setModel] = useState(u?.preferred_model || '')
  const [preset, setPreset] = useState(u?.preferred_preset || '')
  const [models, setModels] = useState<{
    choices: string[]
    installation_default: string
    note?: string
    presets?: Record<string, Record<string, number>>
  } | null>(null)
  const [apiKey, setApiKey] = useState('')
  const [remember, setRemember] = useState(true)
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  async function run(fn: () => Promise<string>) {
    setBusy(true); setMsg('')
    try { setMsg(await fn()); await session.refresh() }
    catch (e) { setMsg(apiError(e)) } finally { setBusy(false) }
  }

  useEffect(() => {
    axios.get('/api/auth/models').then((r) => setModels(r.data)).catch(() => {})
  }, [])

  if (!u) return <Empty text="Authentication is disabled, so there is no account to configure. Every request runs as a local administrator." />

  return (
    <>
      <Heading title="Account" sub="Your details, your password and the key your runs are charged to." />

      <Card title="Your details"
            note="The email address is your login handle; only the system administrator can change it, so a mistyped address cannot lock you out with nobody able to help.">
        <Row k="Email" v={u.email} />
        <Row k="Role" v={u.role === 'admin' ? 'System administrator' : 'User'} />
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap',
                      alignItems: 'center', marginTop: 10 }}>
          <input style={{ ...field, width: 200 }} value={name} placeholder="Name"
                 onChange={(e) => setName(e.target.value)} />
          <input style={{ ...field, width: 220 }} value={affiliation}
                 placeholder="Affiliation"
                 onChange={(e) => setAffiliation(e.target.value)} />
          <button style={primaryBtn} disabled={busy || !name.trim()
                    || (name === u.name && affiliation === (u.affiliation || ''))}
            onClick={() => run(async () => {
              await axios.patch('/api/auth/profile', { name, affiliation })
              return 'Your details are saved.'
            })}>Save details</button>
        </div>
      </Card>

      <Card title="How much your runs do"
            note={'The preset decides how far an assessment reads: how many '
                + 'full texts, how many statements each consideration keeps. '
                + 'It is charged to your key, so it is yours to set.'}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <select style={{ ...field, width: 240 }} value={preset}
                  onChange={(e) => setPreset(e.target.value)}>
            <option value="">Installation default</option>
            {Object.keys(models?.presets || {}).map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
          <button style={primaryBtn}
                  disabled={busy || preset === (u.preferred_preset || '')}
            onClick={() => run(async () => {
              await axios.patch('/api/auth/profile', { preferred_preset: preset })
              return preset ? `Your runs will use the ${preset} preset.`
                            : "Your runs will use the installation's caps."
            })}>Save preset</button>
          {preset && models?.presets?.[preset] && (
            <span style={{ fontSize: 11.5, color: MUTED }}>
              {Object.entries(models.presets[preset])
                .map(([k, v]) => `${k.replace(/_/g, ' ').toLowerCase()} ${v}`)
                .join(' · ')}
            </span>
          )}
        </div>
      </Card>

      <Card title="Model"
            note={models?.note || 'Which Claude model your assessments run on.'}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <select style={{ ...field, width: 240 }} value={model}
                  onChange={(e) => setModel(e.target.value)}>
            <option value="">
              Installation default{models?.installation_default
                ? ` (${models.installation_default})` : ''}
            </option>
            {(models?.choices || []).map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
          <button style={primaryBtn}
                  disabled={busy || model === (u.preferred_model || '')}
            onClick={() => run(async () => {
              await axios.patch('/api/auth/profile', { preferred_model: model })
              return model ? `Your runs will use ${model}.`
                           : 'Your runs will use the installation default.'
            })}>Save model</button>
        </div>
      </Card>

      <Card title="Anthropic API key"
            note="Runs are charged to the key that starts them. Saved keys are obfuscated at rest and never shown again — not here, not in the admin console. Leave the box empty and save to remove a stored key.">
        <div style={{ fontSize: 12.5, color: MUTED, marginBottom: 10 }}>
          Currently: <strong style={{ color: INK }}>
            {u.has_saved_api_key ? 'a key is saved for this account' : 'no key saved'}
          </strong>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <input style={{ ...field, width: 320 }} type="password" value={apiKey}
                 placeholder="sk-ant-…" autoComplete="off"
                 onChange={(e) => setApiKey(e.target.value)} />
          <label style={{ display: 'flex', gap: 6, alignItems: 'center',
                          fontSize: 12.5, color: '#3f464c' }}>
            <input type="checkbox" checked={remember}
                   onChange={(e) => setRemember(e.target.checked)} />
            Keep it for next time
          </label>
          <button style={primaryBtn} disabled={busy}
            onClick={() => run(async () => {
              const r = await axios.post('/api/auth/api-key',
                                         { api_key: apiKey, remember })
              setApiKey('')
              return apiKey
                ? (r.data?.stored ? 'Key saved for future sessions.'
                                  : 'Key set for this session only.')
                : 'Key cleared.'
            })}>Save key</button>
        </div>
      </Card>

      <Card title="Password">
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <input style={{ ...field, width: 210 }} type="password" value={current}
                 placeholder="Current password"
                 onChange={(e) => setCurrent(e.target.value)} />
          <input style={{ ...field, width: 240 }} type="password" value={next}
                 placeholder="New password (10+ characters)"
                 onChange={(e) => setNext(e.target.value)} />
          <button style={primaryBtn} disabled={busy}
            onClick={() => run(async () => {
              await axios.post('/api/auth/password',
                               { current_password: current, new_password: next })
              setCurrent(''); setNext('')
              return 'Password changed.'
            })}>Change password</button>
        </div>
      </Card>

      {msg && <div style={{ fontSize: 13, color: '#3f464c', marginTop: 4 }}>{msg}</div>}
    </>
  )
}

/* ── small pieces ─────────────────────────────────────────────────────── */

/**
 * Deletion in two deliberate steps.
 *
 * The first click only arms it and says what will happen; the second does it.
 * A single red button next to a dropdown is a mis-click away from removing
 * someone's access, and a browser confirm() cannot say which row it refers to.
 */
function ConfirmDelete({ label, what, consequence, busy, onConfirm }: {
  label: string
  what: string
  consequence: string
  busy: boolean
  onConfirm: () => void
}) {
  const [armed, setArmed] = useState(false)
  if (!armed) {
    return (
      <button style={{ ...btn, color: '#8d3621', borderColor: '#f3cdbd' }}
              disabled={busy} onClick={() => setArmed(true)}>{label}</button>
    )
  }
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 8, flexWrap: 'wrap',
      background: '#f3d0c3', border: '1px solid #f3cdbd', borderRadius: 8,
      padding: '6px 10px',
    }}>
      <span style={{ fontSize: 12, color: '#8d3621', maxWidth: 420, lineHeight: 1.45 }}>
        Permanently remove {what}? {consequence}
      </span>
      <button style={{ ...btn, borderColor: '#c9ccc6' }} disabled={busy}
              onClick={() => setArmed(false)}>Cancel</button>
      <button style={{ ...btn, background: '#8d3621', color: 'white',
                       borderColor: '#8d3621', fontWeight: 600 }}
              disabled={busy}
              onClick={() => { setArmed(false); onConfirm() }}>
        Yes, remove
      </button>
    </span>
  )
}

function GrantRow({ users, members, busy, onGrant }: {
  users: User[]
  members: { user_id: string }[]
  busy: boolean
  onGrant: (userId: string, rights: Rights) => void
}) {
  const [userId, setUserId] = useState('')
  const [rights, setRights] = useState<Rights>('curator')
  const already = new Set(members.map((m) => m.user_id))
  const candidates = users.filter((u) => !already.has(u.id) && !u.disabled)
  if (candidates.length === 0) return null
  return (
    <div style={{ display: 'flex', gap: 8, marginTop: 10, alignItems: 'center',
                  flexWrap: 'wrap' }}>
      <select style={{ ...field, fontSize: 12.5 }} value={userId}
              onChange={(e) => setUserId(e.target.value)}>
        <option value="">Give someone access…</option>
        {candidates.map((u) => (
          <option key={u.id} value={u.id}>{u.name} ({u.email})</option>
        ))}
      </select>
      <select style={{ ...field, fontSize: 12.5 }} value={rights}
              onChange={(e) => setRights(e.target.value as Rights)}>
        {RIGHTS.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
      </select>
      <button style={btn} disabled={busy || !userId}
              onClick={() => { onGrant(userId, rights); setUserId('') }}>Grant</button>
      <span style={{ fontSize: 11.5, color: MUTED }}>
        {RIGHTS.find((r) => r.value === rights)?.hint}
      </span>
    </div>
  )
}

/**
 * Asking for access to a project (Phase 2, NS-05).
 *
 * What stood here granted access by email address, which made every project
 * creator an account-enumeration oracle: the server had to answer "no account
 * with that address" to somebody who was not entitled to ask. Both the route
 * and the control are gone.
 *
 * What replaces it is a request. The caller names a project by its readable
 * identifier, an administrator sees it in their console and decides. The
 * server answers a request for an invented project exactly as it answers one
 * for a real project the caller is not in, so this form cannot be used to
 * discover which projects exist either.
 */
function RequestMembershipRow({ busy, act }: {
  busy: boolean
  act: (fn: () => Promise<unknown>) => void
}) {
  const [projectId, setProjectId] = useState('')
  const [note, setNote] = useState('')
  const [sent, setSent] = useState(false)
  return (
    <div>
      <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 10px', lineHeight: 1.6 }}>
        Ask for access to a project somebody else runs. An administrator
        decides, and you are told either way. Whatever you type here, the
        answer is the same for a project that does not exist and one you may
        not see.
      </p>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <label style={srOnlyLabel} htmlFor="request-project-id">Project identifier</label>
        <input id="request-project-id" style={{ ...field, width: 190, fontSize: 12.5 }}
               placeholder="Project identifier (PJ0001)" value={projectId}
               onChange={(e) => { setProjectId(e.target.value); setSent(false) }} />
        <label style={srOnlyLabel} htmlFor="request-note">Why you need access</label>
        <input id="request-note" style={{ ...field, width: 300, fontSize: 12.5 }}
               placeholder="Why you need it (optional)" value={note}
               onChange={(e) => setNote(e.target.value)} />
        <button style={primaryBtn} disabled={busy || !projectId.trim()}
          onClick={() => act(async () => {
            await axios.post('/api/projects/request-membership',
                             { project_id: projectId.trim(), note: note.trim() })
            setProjectId(''); setNote(''); setSent(true)
          })}>Request access</button>
      </div>
      {sent && (
        <p role="status" style={{ fontSize: 12, color: MUTED, marginTop: 8 }}>
          The request was recorded. An administrator decides on it.
        </p>
      )}
    </div>
  )
}

function Heading({ title, sub }: { title: string; sub: string }) {
  return (
    <div style={{ marginBottom: 18 }}>
      <h2 style={{ fontSize: 21, margin: '0 0 4px', color: INK,
                   letterSpacing: '-0.015em' }}>{title}</h2>
      <p style={{ fontSize: 13, color: MUTED, margin: 0, lineHeight: 1.6 }}>{sub}</p>
    </div>
  )
}

function SubHeading({ text }: { text: string }) {
  return (
    <div style={{
      fontSize: 11, fontWeight: 700, color: MUTED, textTransform: 'uppercase',
      letterSpacing: '0.05em', marginBottom: 7,
    }}>{text}</div>
  )
}

function Card({ title, note, children }: {
  title?: string; note?: string; children: React.ReactNode
}) {
  return (
    <section style={{
      background: 'white', border: '1px solid #e4e5e0', borderRadius: 12,
      padding: '16px 18px', marginBottom: 14,
    }}>
      {title && <h3 style={{ fontSize: 15, margin: '0 0 4px', color: INK }}>{title}</h3>}
      {note && (
        <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 12px', lineHeight: 1.6 }}>
          {note}
        </p>
      )}
      {children}
    </section>
  )
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div style={{ display: 'flex', gap: 14, fontSize: 13.5, padding: '4px 0' }}>
      <span style={{ width: 110, color: MUTED }}>{k}</span>
      <span style={{ color: INK }}>{v}</span>
    </div>
  )
}

function Empty({ text }: { text: string }) {
  return (
    <div style={{
      background: 'white', border: '1px dashed #c9ccc6', borderRadius: 12,
      padding: '22px 20px', fontSize: 13.5, color: MUTED, lineHeight: 1.65,
    }}>{text}</div>
  )
}
