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
import PlatformStatus, { type PlatformJob } from './PlatformStatus'
import axios from 'axios'
import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react'
import { APP_NAME } from '../appInfo'
import { apiError, type Project, type Rights, type SessionState, type User } from '../session'
import { hashFor, navigate, useHashRoute } from '../useHashRoute'
import ConsoleNav, { isAdminTab, isTab, type Tab } from './ConsoleNav'
import Footer from './Footer'
import AopAssessmentsPanel, { type AopRow } from './AopAssessmentsPanel'
import type { SummaryRow } from './ProjectConsole'
import KeTab from './KeTab'
import PerformanceTab from './PerformanceTab'
import type { AppDestination } from './SideNav'
import KeyStep from './KeyStep'
import SetupWizard from './SetupWizard'
// The narrow-viewport hook lives beside the panel that shares the console's
// breakpoint; this file imports it so there is one definition (P-20).
import DatabasePanel, { useNarrow } from './DatabasePanel'
import MethodsPanel from './MethodsPanel'
import PaperDesignReview from './PaperDesignReview'
import ClaimReviewQueue from './ClaimReviewQueue'
import StatementsDatabasePanel from './StatementsDatabasePanel'
import UserEditDrawer from './UserEditDrawer'
import EvidenceBankNotice from './EvidenceBankNotice'
import ProjectExportButton from './ProjectExportButton'
import ProjectEditModal from './ProjectEditModal'

export const INK = '#1f2328'
export const MUTED = '#6b7178'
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

/** A soft shadow on whichever edge of a scrolling box has more behind it, so a
 *  table that is wider than its column says so (the standard background-
 *  attachment technique; no script). */
export const SCROLL_CUE: React.CSSProperties = {
  background: 'linear-gradient(to right, #fcfcfb 30%, rgba(252,252,251,0)) 0 0 / 28px 100% no-repeat local, '
    + 'linear-gradient(to left, #fcfcfb 30%, rgba(252,252,251,0)) 100% 0 / 28px 100% no-repeat local, '
    + 'linear-gradient(to right, rgba(31,35,40,.18), rgba(31,35,40,0)) 0 0 / 10px 100% no-repeat scroll, '
    + 'linear-gradient(to left, rgba(31,35,40,.18), rgba(31,35,40,0)) 100% 0 / 10px 100% no-repeat scroll',
}

const RIGHTS: { value: Rights; label: string; hint: string }[] = [
  { value: 'full', label: 'Full access', hint: 'Run, re-run, override, export' },
  { value: 'curator', label: 'Curator', hint: 'Accept and reject evidence only' },
  { value: 'read_only', label: 'Read only', hint: 'Read and export, change nothing' },
]

export const cell: React.CSSProperties = {
  padding: '9px 11px', borderBottom: '1px solid #f6f7f4', fontSize: 13,
  color: '#3f464c', verticalAlign: 'top',
}
export const th: React.CSSProperties = {
  padding: '8px 11px', borderBottom: '2px solid #d7d9d3', textAlign: 'left',
  background: '#3f464c', fontSize: 12, fontWeight: 700, color: '#ffffff', textTransform: 'uppercase',
  letterSpacing: '0.05em',
}
export const btn: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
export const primaryBtn: React.CSSProperties = {
  ...btn, background: PRIMARY, color: 'white', borderColor: PRIMARY, fontWeight: 600,
}
/** A header button: quiet on the dark bar, the same as the app's own header. */
const HEADER_BTN: React.CSSProperties = {
  ...btn, background: 'transparent', color: '#c9ccc6', borderColor: '#9aa0a6',
  whiteSpace: 'nowrap', flexShrink: 0,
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

/**
 * A form control with a real, visible label bound by id.
 *
 * A placeholder is not a name: it vanishes when the field is filled and is not
 * reliably announced. The label is on screen, so a person who has typed into
 * the box still sees what the box is. `width` is the width on a wide screen;
 * on a narrow one the control takes the whole row.
 */
function Labeled({ label, width, hint, children }: {
  label: string
  width?: number
  hint?: string
  children: (id: string, style: React.CSSProperties) => React.ReactNode
}) {
  const id = useId()
  const narrow = useNarrow()
  const w: React.CSSProperties = narrow || !width
    ? { width: '100%', maxWidth: '100%' } : { width, maxWidth: '100%' }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 3,
                  minWidth: 0, ...(narrow ? { flex: '1 1 100%' } : { flex: '0 1 auto' }),
                  ...(narrow || !width ? {} : { width }) }}>
      <label htmlFor={id} style={{ fontSize: 12, color: MUTED, fontWeight: 600 }}>{label}</label>
      {children(id, { ...field, ...w })}
      {hint && <span style={{ fontSize: 12, color: MUTED }}>{hint}</span>}
    </div>
  )
}

export default function Console({ session, page, onLeavePage, onOpenProject, onOpenEvaluation, onOpenAop, onAbout, onOpenJob, onOpenLibrary }: {
  session: SessionState
  /** A page that takes the Projects tab's place in the main area (a project's
   *  console, settings or the new-project form). The left panel stays. */
  page?: React.ReactNode
  /** Called when a tab is chosen while a page is showing, to go back to the console address. */
  onLeavePage?: () => void
  /** Enter the assessment app with this project active. */
  onOpenProject: (projectId: string) => void
  onOpenEvaluation: (evalId: string) => void
  /** Open an assembled AOP in the workspace of the project that holds it. */
  onOpenAop?: (row: AopRow) => void
  onAbout?: () => void
  /** Open the page a finished run leads to (from the Platform button). */
  onOpenJob?: (job: PlatformJob) => void
  /** Open a library view: the same records on the KER workspace's own side menu. */
  onOpenLibrary?: (view: AppDestination) => void
}) {
  const isAdmin = session.user?.role === 'admin' || !session.authEnabled
  const narrow = useNarrow()
  // NU-04. The console's deep links live in the hash: `#/console/users/<id>`
  // opens that account's drawer. The drawer is therefore a place and not a
  // state variable — it can be linked to, reloaded into, and left with Back.
  const [, , routeParams] = useHashRoute()
  // The tab is in the address (`#/console/<tab>`), so a console that mounts again
  // after an item page (Back, reload) opens on the tab it was left on.
  const [tab, setTab] = useState<Tab>(isTab(routeParams[0]) ? routeParams[0] : 'projects')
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
  // `#/console/methods` and `#/console/methods/<public_id>` open the Methods tab,
  // and the method named there.
  const inMethods = routeParams[0] === 'methods'
  const methodId = inMethods ? (routeParams[1] || '') : ''
  useEffect(() => { if (inMethods) setTab('methods') }, [inMethods])
  // `#/console/kes` opens the Key Events tab (where a key event's page returns to).
  const inKes = routeParams[0] === 'kes'
  useEffect(() => { if (inKes) setTab('ke') }, [inKes])
  // `#/console/<tab>` opens that tab: how the menu on the KER, KE and AOP pages lands here.
  const routeTab = routeParams[0]
  useEffect(() => { if (isTab(routeTab)) setTab(routeTab) }, [routeTab])
  // A member who types an administrator tab's address lands on Projects; the entry is replaced so Back does not return.
  // (The server already refuses the data; this keeps the screen honest.)
  const blocked = !isAdmin && isAdminTab(routeTab)
  useEffect(() => { if (blocked) window.location.replace(hashFor('console', ['projects'])) }, [blocked])
  // Arriving from the menu, focus lands on the page instead of dropping to the body.
  const main = useRef<HTMLElement>(null)
  useEffect(() => { if (isTab(routeTab)) main.current?.focus() }, [routeTab])
  // A link from a tab to the library view of the same records (the KER workspace's side menu).
  const libraryLink = (view: AppDestination, label: string) => onOpenLibrary && (
    <p style={{ margin: '0 0 12px', fontSize: 13 }}>
      <button type="button" onClick={() => onOpenLibrary(view)}
        style={{ background: 'none', border: 'none', padding: 0, color: PRIMARY, textDecoration: 'underline', cursor: 'pointer', font: 'inherit' }}>
        {label} →</button>
    </p>
  )
  const selectTab = (id: Tab) => {
    setTab(id)
    // A page (project, settings) closes; the tab goes into the address.
    if (page) onLeavePage?.()
    navigate('console', [id])
  }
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

  // Reload when a page closes: a project made or renamed there shows in the list.
  const hasPage = !!page
  // A page stands in the Projects tab's place whichever tab was last chosen.
  const shown: Tab = page ? 'projects' : blocked ? 'projects' : tab
  useEffect(() => { void load() }, [load, hasPage])

  async function act(fn: () => Promise<unknown>) {
    setBusy(true); setError('')
    try { await fn(); await load(); await session.refresh() }
    catch (e) { setError(apiError(e)) }
    finally { setBusy(false) }
  }

  const byProject = useMemo(() => {
    const m: Record<string, EvalRow[]> = {}
    for (const e of evaluations) {
      const k = e.project_id || '—'
      ;(m[k] ||= []).push(e)
    }
    return m
  }, [evaluations])

  return (
    // paddingBottom: the page footer is fixed (33px) and reserves no room of
    // its own, so without this the last lines of the rail and of the panel sit
    // underneath it (CP-01).
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column',
                  background: '#fcfcfb', paddingBottom: 33, boxSizing: 'border-box' }}>
      <header style={{
        background: INK, color: 'white', padding: narrow ? '0 14px' : '0 22px', height: 52,
        display: 'flex', alignItems: 'center', gap: 12, flexShrink: 0,
      }}>
        <a href={hashFor('console', ['projects'])} aria-label={`${APP_NAME}, Projects`}
          onClick={(e) => { e.preventDefault(); selectTab('projects') }}
          style={{ color: 'inherit', textDecoration: 'none', fontSize: 16, fontWeight: 700,
                   letterSpacing: '-0.01em' }}>{APP_NAME}</a>
        <nav aria-label="Site" style={{ marginLeft: 'auto', display: 'flex',
                                         alignItems: 'center', gap: 8, minWidth: 0 }}>
          {onOpenJob && <PlatformStatus onOpenJob={onOpenJob} />}
          <button onClick={onAbout} style={HEADER_BTN}>About</button>
          <a href="/api/docs-page" target="_blank" rel="noreferrer"
             style={{ ...HEADER_BTN, textDecoration: 'none', display: 'inline-flex',
                      alignItems: 'center' }}>Docs<span style={srOnlyLabel}> (opens in a new tab)</span></a>
          {session.user && (
            <button onClick={() => void session.signOut()}
                    title={`Signed in as ${session.user.name}${isAdmin ? ' (administrator)' : ''}`}
                    style={HEADER_BTN}>Logout</button>
          )}
        </nav>
      </header>

      <div style={{ flex: 1, display: 'flex', minHeight: 0,
                    flexDirection: narrow ? 'column' : 'row' }}>
        {/* The console's own left bar. Below the breakpoint it is a wrapping
            strip of sections above the content. On a project page it stays,
            with Projects as the current section. */}
        <ConsoleNav current={shown} isAdmin={isAdmin} narrow={narrow}
          onSelect={selectTab} />

        {/* ── the panel ───────────────────────────────────────────────── */}
        <main ref={main} tabIndex={-1} style={{ flex: 1, minWidth: 0, overflowY: 'auto', outline: 'none',
                       padding: narrow ? '18px 14px 32px' : '24px 28px 40px' }}>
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

            {shown === 'projects' && (page ?? (
              <ProjectsTab projects={projects} byProject={byProject} users={users}
                           isAdmin={isAdmin} busy={busy} act={act}
                           meId={session.user?.id}
                           onReload={() => { void load(); void session.refresh() }}
                           mayAdminister={(p) =>
                             isAdmin || (!!p.rights
                               && (session.matrix?.administer || ['full']).includes(p.rights))}
                           onOpenProject={onOpenProject}
                           onOpenEvaluation={onOpenEvaluation}
                           onOpenAop={onOpenAop} />
            ))}
            {shown === 'methods' && (
              <MethodsPanel methodId={methodId} isAdmin={isAdmin}
                            onOpen={(id) => navigate('console', ['methods', id])}
                            onClose={() => navigate('console', ['methods'])} />
            )}
            {shown === 'ker' && libraryLink('database', 'KERs library view')}
            {shown === 'ker' && (
              <DatabasePanel embedded admin={isAdmin} projects={projects}
                             onClose={() => navigate('console', ['projects'])}
                             onOpen={onOpenEvaluation} />
            )}
            {shown === 'ke' && <KeTab isAdmin={isAdmin} projects={projects} />}
            {shown === 'aop' && <AopAssessmentsPanel isAdmin={isAdmin} projects={projects} onOpen={onOpenAop} />}
            {shown === 'statements' && (
              <>
                {libraryLink('statements', 'Evidence library view')}
                {isAdmin && <PaperDesignReview />}
                <ClaimReviewQueue />
                <StatementsDatabasePanel embedded onClose={() => navigate('console', ['projects'])}
                                         onOpenEvaluation={onOpenEvaluation} />
              </>
            )}
            {shown === 'account' && <AccountTab session={session} />}
            {shown === 'settings' && (
              <>
                {isAdmin && libraryLink('settings', 'Settings: installation setup')}
                {libraryLink('prompts', 'Prompt manager')}
                <SettingsTab session={session} isAdmin={isAdmin} />
              </>
            )}
            {shown === 'performance' && isAdmin && <PerformanceTab />}
            {shown === 'users' && (
              <UsersTab users={users} meId={session.user?.id} busy={busy} act={act}
                        editingUserId={editingUserId} onEdit={openUser} />
            )}
            {shown === 'rights' && <RightsTab onSaved={() => session.refresh()} />}
          </div>
        </main>
      </div>

      <Footer />

      {/* NU-04. Mounted at the console root rather than inside the table, so
          the list keeps its scroll position and the drawer is not clipped by
          it. Only an administrator reaches the users tab at all; the drawer
          asks the server anyway and renders its refusal, because a control
          the interface decides not to show is not an authorisation rule. */}
      {editingUserId && !blocked && (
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

function ProjectsTab({ projects, byProject, users, isAdmin, busy, act, meId, onReload,
                       mayAdminister, onOpenProject, onOpenEvaluation, onOpenAop }: {
  projects: Project[]
  /** The signed-in user: the owner of a project may edit it. */
  meId?: string
  /** Reload the console's data after the edit dialog saved or deleted. */
  onReload: () => void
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
  onOpenAop?: (row: AopRow) => void
}) {
  const narrow = useNarrow()
  // The project whose Edit dialog is open. Deleting a project lives in that
  // dialog (administrators only), behind its own two-step confirmation.
  const [editing, setEditing] = useState<Project | null>(null)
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
        <Empty text="No projects yet. Start one below." />
      )}

      {projects.map((p) => {
        const kers = byProject[p.id] || []
        return (
          <section key={p.id} style={{
            background: 'white', border: '1px solid #e4e5e0', borderRadius: 12,
            padding: '16px 18px', marginBottom: 14,
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
              {/* The arrow and the name are one button: a 12px arrow was the
                  only keyboard target, and its name was a tooltip (CP-08). */}
              <button onClick={() => toggle(p.id)}
                aria-expanded={open.has(p.id)}
                aria-label={`${open.has(p.id) ? 'Collapse' : 'Expand'} ${p.name}`}
                title={open.has(p.id) ? 'Collapse' : 'Expand'}
                style={{ background: 'none', border: 'none', cursor: 'pointer',
                         padding: '4px 6px', margin: '-4px -6px', minHeight: 24,
                         display: 'flex', alignItems: 'center', gap: 8, textAlign: 'left',
                         minWidth: 24 }}>
                <span aria-hidden style={{ fontSize: 13, color: MUTED, width: 14 }}>
                  {open.has(p.id) ? '▾' : '▸'}
                </span>
                <h3 style={{ fontSize: 16, margin: 0, color: INK, overflowWrap: 'anywhere' }}>
                  {p.name}
                </h3>
              </button>
              {p.public_id && (
                <span title="This project's permanent code — quote it in an email"
                      style={{ fontSize: 12, color: MUTED, fontFamily: 'ui-monospace, monospace' }}>
                  {p.public_id}
                </span>
              )}
              {p.rights && (
                <span title="Your rights level in this project"
                      aria-label={`Your access: ${RIGHTS.find((r) => r.value === p.rights)?.label || p.rights}`}
                      style={{
                  fontSize: 12, fontWeight: 700, textTransform: 'uppercase',
                  letterSpacing: '0.04em', color: PRIMARY, background: '#f0f1ee',
                  borderRadius: 999, padding: '2px 9px',
                }}>{RIGHTS.find((r) => r.value === p.rights)?.label || p.rights}</span>
              )}
              <span style={{ fontSize: 12.5, color: MUTED }}>
                {kers.length} assessment{kers.length === 1 ? '' : 's'}
              </span>
              <div style={{ marginLeft: narrow ? 0 : 'auto', display: 'flex', gap: 7,
                            flexWrap: 'wrap' }}>
                <button style={primaryBtn} aria-label={`Open ${p.name}`} onClick={() => onOpenProject(p.id)}>
                  Open
                </button>
                <ProjectExportButton projectId={p.id} name={p.name} style={btn}
                  disabledReason={isAdmin || p.rights ? undefined : 'Only members may export.'} />
                {(isAdmin || (!!meId && p.owner_id === meId)) && (
                  <button style={btn} disabled={busy}
                          aria-label={`Edit the project ${p.name}`}
                          onClick={() => setEditing(p)}>Edit</button>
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
              <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead><tr>
                  <th style={th}>Member</th>
                  {!narrow && <th style={th}>Affiliation</th>}
                  <th style={th}>Rights</th>
                  <th style={th}><span style={srOnlyLabel}>Actions</span></th>
                </tr></thead>
                <tbody>
                  {(p.members || []).map((m) => (
                    <tr key={m.user_id}>
                      <td style={{ ...cell, width: narrow ? undefined : '45%',
                                   overflowWrap: 'anywhere' }}>
                        {m.name}
                        {m.user_id === p.owner_id && (
                          <span style={{ color: '#3f464c', fontSize: 12 }}
                                title="The owner's access cannot be revoked"> · owner</span>
                        )}
                        <span style={{ color: MUTED, display: 'block', fontSize: 12.5 }}>
                          {m.email}
                          {narrow && m.affiliation ? ` · ${m.affiliation}` : ''}
                        </span>
                      </td>
                      {!narrow && <td style={cell}>{m.affiliation || ''}</td>}
                      <td style={{ ...cell, width: narrow ? undefined : 170 }}>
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
                      <td style={{ ...cell, width: narrow ? undefined : 110 }}>
                        {isAdmin && m.user_id !== p.owner_id && (
                          <button style={btn} disabled={busy}
                            aria-label={`Revoke ${m.name} from ${p.name}`}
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
              </div>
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

            {/* what the project holds: AOPs, then KERs, then KEs */}
            {open.has(p.id) && (
              <ProjectContents projectId={p.id} kers={kers}
                               onOpenEvaluation={onOpenEvaluation} onOpenAop={onOpenAop} />
            )}
          </section>
        )
      })}

      {editing && (
        <ProjectEditModal project={editing} isAdmin={isAdmin}
                          onClose={() => setEditing(null)}
                          onChanged={() => { setEditing(null); onReload() }} />
      )}

      {/* Any approved user starts a project and owns it; the form is its own
          page. Access to somebody else's project is still asked for. */}
      <div style={{ marginTop: 20 }}>
        <SubHeading text="New project" />
        <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 10px', lineHeight: 1.55 }}>
          A project holds assessments and the people who may see them. You own
          the projects you start and decide who is in them.
        </p>
        <button style={primaryBtn} onClick={() => navigate('project', ['new'])}>
          New project
        </button>
        <div style={{ marginTop: 12 }}>
          <EvidenceBankNotice />
        </div>
      </div>
      {!isAdmin && (
        <div style={{ marginTop: 20 }}>
          <SubHeading text="Access to another project" />
          <RequestMembershipRow busy={busy} act={act} />
        </div>
      )}
    </>
  )
}

/** The AOPs, KERs and KEs a project holds, in that order, as the project page lists them. */
function ProjectContents({ projectId, kers, onOpenEvaluation, onOpenAop }: {
  projectId: string
  kers: EvalRow[]
  onOpenEvaluation: (id: string) => void
  onOpenAop?: (row: AopRow) => void
}) {
  const [held, setHeld] = useState<{ aops: SummaryRow[]; kes: SummaryRow[] }>({ aops: [], kes: [] })
  useEffect(() => {
    let live = true
    axios.get(`/api/projects/${encodeURIComponent(projectId)}/summary`)
      .then((r) => { if (live) setHeld({ aops: r.data?.aops ?? [], kes: r.data?.kes ?? [] }) })
      .catch(() => undefined)
    return () => { live = false }
  }, [projectId])
  const section = (title: string, count: number, chips: React.ReactNode) => count > 0 && (
    <div style={{ marginTop: 14 }}>
      <SubHeading text={`${title} (${count})`} />
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7 }}>{chips}</div>
    </div>
  )
  return (
    <>
      {section('AOPs', held.aops.length, held.aops.map((a) => (
        <button key={a.id} style={{ ...btn, fontSize: 12 }} title={a.title || undefined}
                onClick={() => onOpenAop?.({ id: a.id, aop_id: a.ponder_id, title: a.title,
                  version: 1, n_kers: a.n_kers ?? 0, n_done: a.n_done ?? 0, project_id: projectId })}>
          AOP {a.ponder_id}</button>)))}
      {section('KERs', kers.length, kers.map((e) => (
        <button key={e.id} onClick={() => onOpenEvaluation(e.id)}
          title={e.upstream_title && e.downstream_title
            ? `${e.upstream_title} → ${e.downstream_title}` : undefined}
          style={{ ...btn, fontSize: 12 }}>
          KER {e.ker_id} <span style={{ color: MUTED }}>v{e.version}</span>
        </button>)))}
      {section('Key events', held.kes.length, held.kes.map((k) => (
        <a key={`${k.id}:${k.ponder_id}`} title={`Open the KE workspace${k.title ? `: ${k.title}` : ""}`} href={hashFor('ke', [k.ponder_id])}
           style={{ ...btn, fontSize: 12, textDecoration: 'none', display: 'inline-block' }}>KE {k.ponder_id}</a>)))}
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
  const narrow = useNarrow()
  const [draft, setDraft] = useState({
    name: '', email: '', password: '', affiliation: '', role: 'user',
  })
  return (
    <>
      <Heading title="Users"
               sub="Accounts are created here; there is no public sign-up. Disabling an account ends its sessions and revokes every project membership it holds, and enabling it again does not give the memberships back. Excluding removes the account for good." />
      {/* The table has eight columns and a phone has one screen's width: it
          scrolls inside its own box instead of being cut off after Email. */}
      {narrow && (
        <p style={{ fontSize: 12, color: MUTED, margin: '0 0 6px' }}>
          Scroll sideways for the other columns.
        </p>
      )}
      <div style={{ overflowX: 'auto', marginBottom: 26, ...SCROLL_CUE }}>
      <table style={{ width: '100%', minWidth: 880,
                      borderCollapse: 'collapse', background: 'white',
                      border: '1px solid #e4e5e0', borderRadius: 10 }}>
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
                  aria-label={`Role of ${u.name}`}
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
                {u.disabled ? (
                  <button style={btn} disabled={busy}
                    aria-label={`Enable the account of ${u.name}`}
                    onClick={() => act(() => axios.patch(
                      `/api/admin/users/${u.id}`, { disabled: false }))}>
                    Enable
                  </button>
                ) : u.id === meId ? (
                  <button style={btn} disabled
                    title="You cannot disable your own account">Disable</button>
                ) : (
                  // Disabling ends sessions and deletes memberships (see
                  // `update_user` in backend/api/admin.py), so it is armed
                  // first like Exclude. It was one click.
                  <ConfirmDelete
                    label="Disable"
                    ariaLabel={`Disable the account of ${u.name}`}
                    question={`Disable ${u.name} (${u.email})?`}
                    consequence="They cannot sign in, their sessions end and every project membership is revoked. Enabling the account again does not restore the memberships."
                    confirmLabel="Yes, disable"
                    busy={busy}
                    onConfirm={() => act(() => axios.patch(
                      `/api/admin/users/${u.id}`, { disabled: true }))}
                  />
                )}{' '}
                {u.id !== meId && (
                  <ConfirmDelete
                    label="Exclude"
                    ariaLabel={`Exclude the account of ${u.name}`}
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
      </div>

      <SubHeading text="Invite someone" />
      <p style={{ fontSize: 12.5, color: MUTED, margin: '0 0 10px', lineHeight: 1.55 }}>
        You set the first password and pass it on out of band. They must change
        it at first sign-in, so it stops being a credential you also hold.
      </p>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
        <Labeled label="Name" width={150}>
          {(id, st) => (
            <input id={id} style={st} value={draft.name}
                   onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
          )}
        </Labeled>
        <Labeled label="Email" width={210}>
          {(id, st) => (
            <input id={id} style={st} type="email" value={draft.email}
                   onChange={(e) => setDraft({ ...draft, email: e.target.value })} />
          )}
        </Labeled>
        <Labeled label="Affiliation" width={170}>
          {(id, st) => (
            <input id={id} style={st} value={draft.affiliation}
                   onChange={(e) => setDraft({ ...draft, affiliation: e.target.value })} />
          )}
        </Labeled>
        <Labeled label="Initial password" width={180}>
          {(id, st) => (
            <input id={id} style={st} type="password" autoComplete="new-password"
                   value={draft.password}
                   onChange={(e) => setDraft({ ...draft, password: e.target.value })} />
          )}
        </Labeled>
        <Labeled label="Role">
          {(id, st) => (
            <select id={id} style={{ ...st, width: narrow ? '100%' : 'auto' }} value={draft.role}
                    onChange={(e) => setDraft({ ...draft, role: e.target.value })}>
              <option value="user">user</option>
              <option value="admin">admin</option>
            </select>
          )}
        </Labeled>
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
  const narrow = useNarrow()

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

      <div style={{ overflowX: 'auto', ...SCROLL_CUE }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', background: 'white',
                      border: '1px solid #e4e5e0', borderRadius: 10 }}>
        <thead><tr>
          <th style={th}>Can…</th>
          {data.rights.map((r) => (
            <th key={r} style={{ ...th, textAlign: 'center', width: narrow ? 74 : 130,
                                 padding: narrow ? '8px 4px' : th.padding }}>
              {LEVEL_LABEL[r] || r}
            </th>
          ))}
        </tr></thead>
        <tbody>
          {data.capabilities.map((c) => (
            <tr key={c.key}>
              <td style={cell}>
                {c.label}
                <div style={{ fontSize: 12, color: MUTED, overflowWrap: 'anywhere',
                              fontFamily: 'ui-monospace, monospace' }}>{c.key}</div>
              </td>
              {data.rights.map((r) => {
                const on = (draft[c.key] || []).includes(r)
                return (
                  <td key={r} style={{ ...cell, textAlign: 'center' }}>
                    <input
                      type="checkbox"
                      aria-label={`${LEVEL_LABEL[r] || r} may: ${c.label}`}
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
      </div>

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
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  // `card` names the card the action belongs to, so its answer is printed
  // inside that card and not at the foot of a page that may be a screen away.
  const [msgCard, setMsgCard] = useState('')
  async function run(card: string, fn: () => Promise<string>) {
    setBusy(true); setMsg(''); setMsgCard(card)
    try { setMsg(await fn()); await session.refresh() }
    catch (e) { setMsg(apiError(e)) } finally { setBusy(false) }
  }

  const statusFor = (card: string) => (msgCard === card ? msg : '')

  useEffect(() => {
    axios.get('/api/auth/models').then((r) => setModels(r.data)).catch(() => {})
  }, [])

  if (!u) return <Empty text="Authentication is disabled, so there is no account to configure. Every request runs as a local administrator." />

  return (
    <>
      <Heading title="Account" sub="Your details, your password and the model your runs use." />

      <Card title="Your details" status={statusFor('details')}
            note="The email address is your login handle; only the system administrator can change it, so a mistyped address cannot lock you out with nobody able to help.">
        <Row k="Email" v={u.email} />
        <Row k="Role" v={u.role === 'admin' ? 'System administrator' : 'User'} />
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap',
                      alignItems: 'flex-end', marginTop: 10 }}>
          <Labeled label="Name" width={200}>
            {(id, st) => (
              <input id={id} style={st} value={name}
                     onChange={(e) => setName(e.target.value)} />
            )}
          </Labeled>
          <Labeled label="Affiliation" width={220}>
            {(id, st) => (
              <input id={id} style={st} value={affiliation}
                     onChange={(e) => setAffiliation(e.target.value)} />
            )}
          </Labeled>
          <button style={primaryBtn} disabled={busy || !name.trim()
                    || (name === u.name && affiliation === (u.affiliation || ''))}
            onClick={() => run('details', async () => {
              await axios.patch('/api/auth/profile', { name, affiliation })
              return 'Your details are saved.'
            })}>Save details</button>
        </div>
      </Card>

      <Card title="How much your runs do" status={statusFor('preset')}
            note={'The preset decides how far an assessment reads: how many '
                + 'full texts, how many statements each consideration keeps. '
                + 'It is charged to your key, so it is yours to set.'}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
          <Labeled label="Preset" width={240}>
            {(id, st) => (
              <select id={id} style={st} value={preset}
                      onChange={(e) => setPreset(e.target.value)}>
                <option value="">Installation default</option>
                {Object.keys(models?.presets || {}).map((name) => (
                  <option key={name} value={name}>{name}</option>
                ))}
              </select>
            )}
          </Labeled>
          <button style={primaryBtn}
                  disabled={busy || preset === (u.preferred_preset || '')}
            onClick={() => run('preset', async () => {
              await axios.patch('/api/auth/profile', { preferred_preset: preset })
              return preset ? `Your runs will use the ${preset} preset.`
                            : "Your runs will use the installation's caps."
            })}>Save preset</button>
          {preset && models?.presets?.[preset] && (
            <span style={{ fontSize: 12, color: MUTED }}>
              {Object.entries(models.presets[preset])
                .map(([k, v]) => `${k.replace(/_/g, ' ').toLowerCase()} ${v}`)
                .join(' · ')}
            </span>
          )}
        </div>
      </Card>

      <Card title="Model" status={statusFor('model')}
            note={models?.note || 'Which Claude model your assessments run on.'}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
          <Labeled label="Model" width={320}>
            {(id, st) => (
              <select id={id} style={st} value={model}
                      onChange={(e) => setModel(e.target.value)}>
                <option value="">
                  Installation default{models?.installation_default
                    ? ` (${models.installation_default})` : ''}
                </option>
                {(models?.choices || []).map((m) => <option key={m} value={m}>{m}</option>)}
              </select>
            )}
          </Labeled>
          <button style={primaryBtn}
                  disabled={busy || model === (u.preferred_model || '')}
            onClick={() => run('model', async () => {
              await axios.patch('/api/auth/profile', { preferred_model: model })
              return model ? `Your runs will use ${model}.`
                           : 'Your runs will use the installation default.'
            })}>Save model</button>
        </div>
      </Card>

      <Card title="Password" status={statusFor('password')}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
          <Labeled label="Current password" width={210}>
            {(id, st) => (
              <input id={id} style={st} type="password" autoComplete="current-password"
                     value={current} onChange={(e) => setCurrent(e.target.value)} />
            )}
          </Labeled>
          <Labeled label="New password (10+ characters)" width={260}>
            {(id, st) => (
              <input id={id} style={st} type="password" autoComplete="new-password"
                     value={next} onChange={(e) => setNext(e.target.value)} />
            )}
          </Labeled>
          <button style={primaryBtn} disabled={busy}
            onClick={() => run('password', async () => {
              await axios.post('/api/auth/password',
                               { current_password: current, new_password: next })
              setCurrent(''); setNext('')
              return 'Password changed.'
            })}>Change password</button>
        </div>
      </Card>
    </>
  )
}

/* ── settings ─────────────────────────────────────────────────────────── */

/** An administrator sets the installation up (provider, shared keys, caps, the
 *  AOP-Wiki snapshot); anybody else sets the one thing that is theirs, the key
 *  their runs are charged to. Account holds the person, this holds the setup. */
function SettingsTab({ session, isAdmin }: { session: SessionState; isAdmin: boolean }) {
  const [setup, setSetup] = useState<React.ComponentProps<typeof SetupWizard>['status'] | null>(null)
  const [error, setError] = useState('')
  const loadSetup = useCallback(() => {
    if (!isAdmin) return
    axios.get('/api/settings/status').then((r) => setSetup(r.data))
      .catch((e) => setError(apiError(e, 'The settings could not be loaded.')))
  }, [isAdmin])
  useEffect(() => { loadSetup() }, [loadSetup])
  return (
    <>
      <Heading title="Settings"
               sub={isAdmin ? 'The provider, the shared keys, how far an assessment reads and the AOP-Wiki snapshot.'
                            : 'The API key your runs are charged to.'} />
      {error && <Empty text={error} />}
      {isAdmin ? (setup && <SetupWizard embedded isReopen status={setup} onComplete={loadSetup} />)
               : <KeyStep session={session} onSaved={() => undefined} />}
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
function ConfirmDelete({ label, ariaLabel, what, question, consequence, confirmLabel = 'Yes, remove',
                         busy, onConfirm }: {
  label: string
  /** The button's accessible name, when the visible word is not enough on its own. */
  ariaLabel?: string
  what?: string
  question?: string
  consequence: string
  confirmLabel?: string
  busy: boolean
  onConfirm: () => void
}) {
  const [armed, setArmed] = useState(false)
  if (!armed) {
    return (
      <button style={{ ...btn, color: '#8d3621', borderColor: '#f3cdbd' }}
              aria-label={ariaLabel}
              disabled={busy} onClick={() => setArmed(true)}>{label}</button>
    )
  }
  return (
    <ConfirmPanel
      question={question || `Permanently remove ${what}?`}
      consequence={consequence} confirmLabel={confirmLabel} busy={busy}
      onCancel={() => setArmed(false)}
      onConfirm={() => { setArmed(false); onConfirm() }}
    />
  )
}

/** The armed half of a destructive action: what will happen, Cancel, confirm.
 *  `block` makes it a full-width row; otherwise it sits inline where the
 *  button was. It never exceeds the width of its container, so on a phone the
 *  buttons wrap under the text instead of leaving the card (CP-03). */
function ConfirmPanel({ question, consequence, confirmLabel, busy, block, onCancel, onConfirm }: {
  question: string
  consequence: string
  confirmLabel: string
  busy: boolean
  block?: boolean
  onCancel: () => void
  onConfirm: () => void
}) {
  return (
    <div role="alertdialog" aria-label={question} style={{
      display: block ? 'flex' : 'inline-flex', alignItems: 'center', gap: 8, flexWrap: 'wrap',
      background: '#f3d0c3', border: '1px solid #f3cdbd', borderRadius: 8,
      padding: '6px 10px', boxSizing: 'border-box', maxWidth: '100%',
      // Inline (inside a table cell) it is a fixed-width note with the buttons
      // wrapped beneath; left to size itself it stretched the whole row.
      width: block ? undefined : 300, whiteSpace: 'normal', verticalAlign: 'top',
    }}>
      <span style={{ fontSize: 12.5, color: '#8d3621', maxWidth: block ? 560 : 420,
                     lineHeight: 1.45, flex: '1 1 220px', minWidth: 0 }}>
        {question} {consequence}
      </span>
      <span style={{ display: 'inline-flex', gap: 8 }}>
        <button style={{ ...btn, borderColor: '#c9ccc6' }} disabled={busy}
                onClick={onCancel}>Cancel</button>
        <button style={{ ...btn, background: '#8d3621', color: 'white',
                         borderColor: '#8d3621', fontWeight: 600 }}
                disabled={busy} onClick={onConfirm}>
          {confirmLabel}
        </button>
      </span>
    </div>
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
      <select style={{ ...field, fontSize: 12.5, maxWidth: '100%' }} value={userId}
              aria-label="Person to give access to"
              onChange={(e) => setUserId(e.target.value)}>
        <option value="">Give someone access…</option>
        {candidates.map((u) => (
          <option key={u.id} value={u.id}>{u.name} ({u.email})</option>
        ))}
      </select>
      <select style={{ ...field, fontSize: 12.5 }} value={rights}
              aria-label="Rights level to give"
              onChange={(e) => setRights(e.target.value as Rights)}>
        {RIGHTS.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
      </select>
      <button style={btn} disabled={busy || !userId}
              onClick={() => { onGrant(userId, rights); setUserId('') }}>Grant</button>
      <span style={{ fontSize: 12, color: MUTED }}>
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

export function Heading({ title, sub }: { title: string; sub?: string }) {
  return (
    <div style={{ marginBottom: 18 }}>
      <h2 style={{ fontSize: 21, margin: '0 0 4px', color: INK,
                   letterSpacing: '-0.015em' }}>{title}</h2>
      {sub && <p style={{ fontSize: 13, color: MUTED, margin: 0, lineHeight: 1.6 }}>{sub}</p>}
    </div>
  )
}

export function SubHeading({ text }: { text: string }) {
  return (
    <div style={{
      fontSize: 12, fontWeight: 700, color: MUTED, textTransform: 'uppercase',
      letterSpacing: '0.05em', marginBottom: 7,
    }}>{text}</div>
  )
}

export function Card({ title, note, status, children }: {
  title?: string; note?: string
  /** The answer to the last action taken in THIS card. */
  status?: string
  children: React.ReactNode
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
      {status && (
        <div role="status" style={{ fontSize: 13, color: '#3f464c', marginTop: 10 }}>{status}</div>
      )}
    </section>
  )
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div style={{ display: 'flex', gap: 14, fontSize: 13.5, padding: '4px 0' }}>
      <span style={{ width: 110, flexShrink: 0, color: MUTED }}>{k}</span>
      <span style={{ color: INK, minWidth: 0, overflowWrap: 'anywhere' }}>{v}</span>
    </div>
  )
}

export function Empty({ text }: { text: string }) {
  return (
    <div style={{
      background: 'white', border: '1px dashed #c9ccc6', borderRadius: 12,
      padding: '22px 20px', fontSize: 13.5, color: MUTED, lineHeight: 1.65,
    }}>{text}</div>
  )
}
