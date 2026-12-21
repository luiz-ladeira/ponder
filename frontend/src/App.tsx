import { useCallback, useEffect, useRef, useState, Component, ReactNode, CSSProperties } from 'react'
import axios from 'axios'

class ErrorBoundary extends Component<{ children: ReactNode }, { error: string | null }> {
  state = { error: null }
  static getDerivedStateFromError(e: Error) { return { error: e.message } }
  render() {
    if (this.state.error) return (
      <div style={{ padding: 24, color: '#8d3621', background: '#f3d0c3', borderRadius: 8, margin: 16 }}>
        <strong>Render error:</strong> {this.state.error}
        <br /><button style={{ marginTop: 8 }} onClick={() => this.setState({ error: null })}>Retry</button>
      </div>
    )
    return this.props.children
  }
}
import KerEntry from './components/KerEntry'
import EvaluationPanel, { SECTIONS, KER_PAGE_TOC, TOPIC_LABELS, type Section } from './components/EvaluationPanel'
import EvidencePanel, { AnchorsProvider, clampEvidenceWidth, useAnchors } from './components/EvidencePanel'
import SideNav, { clampNavWidth, DEFAULT_NAV_WIDTH, type TocEntry } from './components/SideNav'
import SetupWizard from './components/SetupWizard'
import KeyStep from './components/KeyStep'
import AboutPanel from './components/AboutPanel'
import LandingPage from './components/LandingPage'
import ExplorerPage from './components/ExplorerPage'
import { hashFor, legacyTab, parseHash, useHashRoute, type Route } from './useHashRoute'
import Footer from './components/Footer'
import PrivacyPage from './components/PrivacyPage'
import Console from './components/Console'
import ConsoleMenu from './components/ConsoleMenu'
import { isPlainClick, isTab } from './components/ConsoleNav'
import SkipLink from './components/SkipLink'
import ItemProjectsModal from './components/ItemProjectsModal'
import { DELETE_TEXT, type ItemKind } from './components/itemKinds'
import { KE_SECTIONS, KePage, type KeHeader, type KeSection } from './components/KeTab'
import ProjectConsole from './components/ProjectConsole'
import ProjectSettings from './components/ProjectSettings'
import RunPage from './components/RunPage'
import AopSwitch from './components/AopSwitch'
import AopWorkspace from './components/aop/AopWorkspace'
import { guardedStart } from './sources'
import { srOnly } from './components/ExportMenu'
import BackLabel from './components/BackLabel'
import PlatformStatus, { type PlatformJob } from './components/PlatformStatus'
import AccountMenu from './components/AccountMenu'
import { useSession, apiError, getToken, type SessionState } from './session'
import { APP_NAME } from './appInfo'
import { ORIGIN_KEY, FROM_KEY, readStored, writeStored } from './origin'
import styles from './app.module.css'

const PROBE_MAX_RETRIES = 4

// 'console' is the screen you land on after signing in: projects, account
// and — for an administrator — users, assessments and the statement bank. The
// assessment app proper only opens once a project has been chosen, which is
// why 'landing' is gone: the console IS the landing place for a signed-in
// user, and the public page is a separate screen entirely.
type View = 'loading' | 'console' | 'entry' | 'job' | 'evaluation'

/**
 * The screen an address stands for, or null when the address does not decide it
 * (a project or key event page draws itself from the route alone). `#/ker` with
 * no id is the KER entry; with an id, that KER workspace. `#/run/<id>` is a run's progress.
 */
function viewFor(route: Route, params: string[]): View | null {
  // `#/ker/new/<ker id>/<aop eval id>` is the entry form, filled in by an AOP workspace.
  if (route === 'ker') return params[0] && params[0] !== 'new' ? 'evaluation' : 'entry'
  if (route === 'run') return params[0] ? 'job' : 'console'
  if (route === 'aop') return 'entry'
  if (route === 'ke' || route === 'project') return null
  return 'console'
}
const currentView = (): View => {
  const { route, params } = parseHash(window.location.hash)
  return viewFor(route, params) ?? 'console'
}

/** Where the back link of a KER, KE or AOP workspace returns: the console tab or
 *  project page last shown, remembered for the browser tab so a reload keeps it. */
const TAB_NAMES: Record<string, string> = { ker: 'KERs', ke: 'KEs', aop: 'AOPs', statements: 'Evidence', methods: 'Methods' }
/** A name from a table keyed by an address segment: only its own keys, so 'constructor' names nothing. */
const named = (table: Record<string, string>, key = ''): string | undefined =>
  Object.prototype.hasOwnProperty.call(table, key) ? table[key] : undefined
/** Where the KE and KER workspaces return: the same, or the AOP (with its KER and screen) they were opened from. */
function originLabel(key = ORIGIN_KEY, kind = ''): string {
  const { route, params } = parseHash(readStored(key))
  if (route === 'aop') return '← AOP workspace'
  if (route === 'project') return '← Project'
  const tab = route === 'console' ? named(TAB_NAMES, params[0]) : undefined
  if (tab) return `← ${tab}`
  // Nothing remembered (a pasted link): the tab of the kind of item the page shows.
  const own = named(TAB_NAMES, kind)
  return own ? `← ${own}` : '← Projects'
}

const SCREEN_TITLES: Record<Route, string> = {
  landing: 'Welcome', ker: 'KER workspace', explorer: 'AOP-Wiki explorer', aop: 'AOP workspace',
  console: 'Console', project: 'Project', ke: 'KE workspace', run: 'Run progress', privacy: 'Privacy notice',
}
const TAB_TITLES: Record<string, string> = {
  ...TAB_NAMES, projects: 'Projects', account: 'Account', settings: 'Settings',
  prompts: 'Prompt manager', users: 'Users', rights: 'Rights', performance: 'Platform health',
}

/** The tab title: the item or tab where known, then the screen, then the app. */
function screenTitle(route: Route, params: string[], itemName?: string): string {
  let head = SCREEN_TITLES[route]
  if (route === 'console' && params[0] === 'methods' && params[1]) head = `Method ${params[1]} · Methods · ${head}`
  else if (route === 'console') head = `${named(TAB_TITLES, params[0]) ?? 'Projects'} · ${head}`
  else if (route === 'ke' && params[0]) head = `KE ${params[0]} · ${head}`
  else if (route === 'ker' && params[0] && itemName) head = `${itemName} · ${head}`
  else if (route === 'project') {
    // The new-project form and a project's settings are not the project's own page.
    if (params[0] === 'new') head = 'New project'
    else if (params[1] === 'settings') head = itemName ? `${itemName} · Project settings` : 'Project settings'
    else if (itemName) head = `${itemName} · ${head}`
  }
  return `${head} · ${APP_NAME}`
}

interface SettingsStatus {
  llm_provider?: 'anthropic'
  anthropic_api_key_set?: boolean
  anthropic_model?: string
  ncbi_api_key_set: boolean
  ncbi_email_set?: boolean
  pmc_fallback_enabled?: boolean
  aopwiki_snapshot_exists: boolean
  aopwiki_snapshot_size_mb: number | null
  aopwiki_snapshot_mtime: string | null
  aopwiki_snapshot_release: string | null
  is_configured: boolean
  /** The caller's own key (session or saved) is in force. */
  caller_key_set?: boolean
  cap_max_articles?: number
  cap_max_full_text?: number
  cap_max_stmts_per_key?: number
  cap_max_iter?: number
  recommended_caps?: {
    MAX_ARTICLES: number
    MAX_FULL_TEXT: number
    MAX_STMTS_PER_KEY: number
    MAX_ITER: number
  }
}

export default function App() {
  const session = useSession()
  // Screens returns early for gates and pages; AopSwitch sits above those returns, on the same session object, so it mounts once.
  return (
    <>
      <Screens session={session} />
      <AopSwitch session={session} />
    </>
  )
}

function Screens({ session }: { session: SessionState }) {
  const [view, setView] = useState<View>('loading')
  const [route, navigate, routeParams] = useHashRoute()
  const [settingsStatus, setSettingsStatus] = useState<SettingsStatus | null>(null)
  // Left-panel width: user-adjustable, remembered across sessions.
  // The evidence panel's own width, persisted separately from the left nav so
  // resizing one does not move the other.
  const [evidenceWidth, setEvidenceWidth] = useState<number>(() => {
    const stored = Number(localStorage.getItem('ponder.evidenceWidth'))
    return Number.isFinite(stored) && stored > 0 ? clampEvidenceWidth(stored) : 340
  })
  const setEvidenceWidthPersisted = (w: number) => {
    setEvidenceWidth(w)
    localStorage.setItem('ponder.evidenceWidth', String(w))
  }
  const [navWidth, setNavWidth] = useState<number>(() => {
    const stored = Number(localStorage.getItem('ponder.navWidth'))
    return stored ? clampNavWidth(stored) : DEFAULT_NAV_WIDTH
  })
  const setNavWidthPersisted = (px: number) => {
    const w = clampNavWidth(px)
    setNavWidth(w)
    localStorage.setItem('ponder.navWidth', String(w))
  }
  const [evalId, setEvalId] = useState<string | null>(null)
  // The run on screen is the one the address names (#/run/<id>).
  const runId = route === 'run' ? routeParams[0] || null : null
  // The request body that run was started from, kept so a failed run can be
  // retried with the identical settings instead of being re-typed, and the
  // attempt number, so the second failure can point at the developer. Held
  // with the job it belongs to: a reload, or another run's address, has none.
  const [jobRequest, setJobRequest] = useState<{ jobId: string; payload: Record<string, unknown> } | null>(null)
  const [jobAttempt, setJobAttempt] = useState(1)
  const [showAbout, setShowAbout] = useState(false)
  // Set while the key step stands in front of an assessment the user is
  // starting; `go` is what they were starting, run once a key is in place.
  const [keyGate, setKeyGate] = useState<{ go: () => void } | null>(null)
  // The build-status card is addressed to whoever decides what gets built
  // next, not to an assessor: a list of unfinished surfaces tells a curator
  // nothing they can act on. The count is read from FEATURES and stated in
  // the card itself (UX-12); it is not repeated here, because the number
  // written in this comment said fourteen while the registry held six. Local
  // mode counts as administrator, since there is nobody else there.
  const isAdmin = !session.authEnabled || session.user?.role === 'admin'
  const [section, setSection] = useState<Section>('review')
  const showEvidence = view === 'evaluation' && !!evalId
    && (section === 'topics' || section === 'tailored')
  // Fetched once per evaluation and shared by the panel and the markers, so
  // switching between the KER page and the WoE page does not refetch.
  const [anchors, reloadAnchors] = useAnchors(showEvidence ? evalId : null)
  const [topicKeys, setTopicKeys] = useState<string[]>([])
  // Label of the open evaluation, shown at the top of the left panel.
  // Held with the id it was loaded for: another KER, or a failed one, shows no title of the last.
  const [loadedTitle, setLoadedTitle] = useState<{ id: string; title: string; subtitle?: string; wikiUrl?: string | null } | null>(null)
  const evalTitle = loadedTitle && loadedTitle.id === evalId ? loadedTitle : null
  // Stable: the panel reloads whenever this changes.
  const onKerLoaded = useCallback((info: { title: string; subtitle?: string; wikiUrl?: string | null }) => {
    if (evalId) setLoadedTitle({ ...info, id: evalId })
  }, [evalId])
  // The KE workspace's own section and the key event it names in the left panel.
  const [keSection, setKeSection] = useState<KeSection>('page')
  const [keInfo, setKeInfo] = useState<KeHeader | null>(null)
  // The Edit card of the open item: who can see it, and delete.
  const [editing, setEditing] = useState<{ kind: ItemKind; id: string; title: string; subtitle?: string } | null>(null)

  // The screen follows the address: Back and Forward, a reload and a pasted link
  // land on the screen the address names, not the one last drawn.
  useEffect(() => {
    if (route === 'ker') setEvalId(routeParams[0] && routeParams[0] !== 'new' ? routeParams[0] : null)
    const next = viewFor(route, routeParams)
    if (!next) return
    setView((v) => {
      if (v === 'loading') return v
      return next
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [route, routeParams[0]])

  // A route change closes the key set-up overlay.
  useEffect(() => { setKeyGate(null) }, [route, routeParams[0]])  // eslint-disable-line react-hooks/exhaustive-deps

  // Remember the console tab or project page the reader is on, for the back link of the page they open from it.
  useEffect(() => {
    // A tab or a project page only: a user's drawer or a method's page (a second segment) is not somewhere to return to.
    const onTab = (route === 'console' || (route === 'project' && routeParams[0] !== 'new')) && !routeParams[1]
    if (onTab) writeStored(ORIGIN_KEY, window.location.hash)
    if (onTab || (route === 'aop' && routeParams[0])) writeStored(FROM_KEY, window.location.hash)
    // An assessment opened for an AOP's relationship returns to that AOP, however the address was reached.
    const forAop = route === 'ker' && routeParams[0] === 'new' ? routeParams[2] : undefined
    const from = parseHash(readStored(FROM_KEY))
    if (forAop && !(from.route === 'aop' && from.params[0] === forAop)) {
      writeStored(FROM_KEY, hashFor('aop', [forAop, 'pathway']))
    }
  }, [route, routeParams])

  // P-12: the probe used to answer a failure with window.location.reload()
  // after two seconds. A reload re-fires the probe, so a slow or down API made
  // an endless reload loop that looked like the page freezing. Now it retries
  // a bounded number of times with growing delays, then says what failed.
  const [probeError, setProbeError] = useState<string | null>(null)
  const [probeTry, setProbeTry] = useState(0)

  useEffect(() => {
    // Wait for the session: /settings/status needs one, and firing it while
    // signed out produced the 401 that looked like a broken backend.
    if (session.loading || !session.signedIn) return
    let stopped = false
    let timer: number | undefined
    axios.get('/api/settings/status').then((r) => {
      if (stopped) return
      setProbeError(null)
      setSettingsStatus(r.data)
      // Only decide the opening screen if nothing else has navigated yet.
      //
      // This request probes the AOP-Wiki snapshot on disk and can take a
      // second or two. Setting the view unconditionally in its `then` meant a
      // late reply overwrote wherever the reader had gone in the meantime:
      // press Assess inside that window and the job view appeared and was
      // immediately replaced by the console — a blink straight back to the
      // screen you just left, with the run going on invisibly behind it.
      // Always the console: keys are asked for when an assessment starts.
      setView((current) => (current === 'loading' ? currentView() : current))
    }).catch((e) => {
      if (stopped) return
      if (probeTry < PROBE_MAX_RETRIES) {
        // API not ready yet: wait 2s, 4s, 8s, 16s, then give up.
        timer = window.setTimeout(() => setProbeTry((n) => n + 1), 2000 * 2 ** probeTry)
      } else {
        setProbeError(apiError(e, 'No response from the server.'))
      }
    })
    return () => { stopped = true; if (timer !== undefined) window.clearTimeout(timer) }
  }, [session.loading, session.signedIn, probeTry])

  // The AOP-Wiki explorer is a public page. It reads one static release file
  // and needs no session, so it renders ahead of both the connecting gate and
  // the sign-in gate - reaching it from the landing page must not require an
  // account, and waiting on /settings/status would stall a page that never
  // uses it.
  // For visitors only: a signed-in user is sent to the console, the entry replaced so Back does not return.
  const explorerBounce = route === 'explorer' && !session.loading && session.signedIn
  useEffect(() => { if (explorerBounce) window.location.replace(hashFor('console')) }, [explorerBounce])
  //  with no id has no project to show: the Projects list.
  // An old library address (#/database, #/prompts ...) lands on its console tab; Back does not return to it.
  const legacy = route === 'landing' ? legacyTab(window.location.hash) : null
  useEffect(() => { if (legacy) window.location.replace(hashFor('console', [legacy])) }, [legacy])
  const noProject = route === 'project' && !routeParams[0]
  useEffect(() => { if (noProject) window.location.replace(hashFor('console', ['projects'])) }, [noProject])
  // A run address with no job id names nothing: the KERs tab, replacing the entry.
  const noRun = route === 'run' && !routeParams[0]
  useEffect(() => { if (noRun) window.location.replace(hashFor('console', ['ker'])) }, [noRun])
  // On a change of screen (not the first load) say where the reader is: the tab title, and focus on the page.
  // A project's settings and a method's page are screens of their own; a user's drawer is not, and keeps its focus.
  const sub = route === 'project' || (route === 'console' && routeParams[0] === 'methods') ? routeParams[1] ?? '' : ''
  const screenKey = `${route}/${routeParams[0] ?? ''}/${sub}`
  const lastScreen = useRef<string | null>(null)
  const itemName = route === 'ker' ? evalTitle?.title
    : route === 'project' && routeParams[0] && session.activeProject?.id === routeParams[0] ? session.activeProject.name : undefined
  const title = screenTitle(route, routeParams, itemName)
  useEffect(() => { document.title = title }, [title])
  useEffect(() => {
    // A reader who used a navigation (console tabs, sections, AOP rail) keeps their place in it;
    // other controls (the account menu in the header) do not count.
    const inNav = !!document.activeElement?.closest(
      'nav[aria-label="Console sections"], nav[aria-label="Sections"], nav[aria-label="AOP workspace"]')
    const moves = lastScreen.current !== null && lastScreen.current !== screenKey && !inNav
    lastScreen.current = screenKey
    if (!moves) return
    // After the render: on Back or Forward the shell of the new screen is drawn by the view effect, one render later.
    const frame = requestAnimationFrame(() => {
      const main = document.querySelector('main')
      if (!main) return
      main.setAttribute('tabindex', '-1')
      main.focus({ preventScroll: true }) // focus must not scroll the top bar out of view
    })
    return () => cancelAnimationFrame(frame)
  }, [screenKey])
  // While the session is still being read, a visitor (no stored token) already sees the Explorer.
  if (route === 'explorer' && (session.loading ? !getToken() : !session.signedIn)) {
    return <ExplorerPage />
  }

  // The privacy notice is public: it opens for visitors and signed-in users alike.
  if (route === 'privacy') return <PrivacyPage />

  if (session.loading) {
    return (
      <div role="status" style={{ display: 'flex', flexDirection: 'column', gap: 16, height: '100vh', alignItems: 'center', justifyContent: 'center', background: '#1f2328', color: '#9aa0a6', fontSize: 14 }}>
        <div className={styles.spinner} />
        <span className={styles.pulse}>Connecting…</span>
      </div>
    )
  }

  // Everything below this line is for someone who is signed in (or for a
  // local installation with enforcement switched off).
  if (!session.signedIn) {
    return <LandingPage onSignedIn={() => { void session.refresh(); setView(currentView()) }} />
  }

  if (view === 'loading') {
    return (
      <div role="status" style={{ display: 'flex', flexDirection: 'column', gap: 16, height: '100vh', alignItems: 'center', justifyContent: 'center', background: '#1f2328', color: '#9aa0a6', fontSize: 14 }}>
        {probeError && (
          <div role="alert" data-testid="probe-error" style={{ maxWidth: 460, padding: '14px 16px', background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 8, color: '#8d3621', fontSize: 13 }}>
            <div style={{ fontWeight: 700, marginBottom: 6 }}>Cannot reach the Ponder API</div>
            <div style={{ marginBottom: 10 }}>
              The status check (GET /api/settings/status) failed after {PROBE_MAX_RETRIES + 1} attempts: {probeError}
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <button onClick={() => { setProbeError(null); setProbeTry(0) }}>Try again</button>
              <button onClick={() => { setProbeError(null); setView((c) => (c === 'loading' ? 'console' : c)) }}>Dismiss</button>
            </div>
          </div>
        )}
        <div className={styles.spinner} />
        <span className={styles.pulse}>{probeError ? 'Not connected' : 'Connecting…'}</span>
      </div>
    )
  }

  // Reset to the session-configuration screen for a fresh KER, clearing state.
  // KER-page contents for the left panel: AOP-Wiki order, only topics produced.
  const toc: TocEntry[] = KER_PAGE_TOC.flatMap((e): TocEntry[] => {
    if ('group' in e) return [{ group: e.group }]
    if (!topicKeys.includes(e.key)) return []
    return [{ key: e.key, label: TOPIC_LABELS[e.key] || e.key, indent: e.indent }]
  })

  // Starting an assessment needs a key: the caller's own (this session or
  // saved) or the installation's. Read fresh, because the user may have just
  // set one from the account menu. Browsing never goes through here. If the
  // status cannot be read the start proceeds and the backend gives the reason.
  const withKeys = async (go: () => void) => {
    let status = settingsStatus
    try {
      status = (await axios.get('/api/settings/status')).data
      setSettingsStatus(status)
    } catch { /* fall through */ }
    if (!status || status.is_configured || status.caller_key_set) go()
    else setKeyGate({ go })
  }

  const startNewKer = () => void withKeys(() => {
    setEvalId(null)
    setView('entry')
    navigate('ker')
  })

  // The page a finished run leads to: a relationship opens its evaluation, an
  // AOP run opens the AOP workspace, in the project that holds the work.
  // `replace` swaps the current history entry (a finished run), so Back does not return to the run.
  const openEvaluation = (eid: string, replace = false) => {
    setEvalId(eid); setSection('review'); setView('evaluation')
    if (replace) window.location.replace(hashFor('ker', [eid])); else navigate('ker', [eid])
  }
  const openJob = (job: PlatformJob) => {
    if (job.project_id) session.setProject(job.project_id)
    if (job.kind === 'aop_ker' || job.kind === 'aop_derive') {
      setView('entry'); navigate('aop', job.aop_eval_id ? [job.aop_eval_id] : [])
    } else if (job.status !== 'queued' && job.status !== 'running' && job.evaluation_id) {
      openEvaluation(job.evaluation_id)
    } else {
      // A run still going, or one that ended without a result: its progress page says which.
      setJobRequest(null); setJobAttempt(1); setView('job'); navigate('run', [job.id])
    }
  }

  if (keyGate && settingsStatus) {
    const proceed = () => { const { go } = keyGate; setKeyGate(null); go() }
    return (
      <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', background: '#1f2328' }}>
        <main aria-label="Set up an API key" style={{ flex: 1 }}>
          {isAdmin ? (
            <SetupWizard status={settingsStatus} onComplete={proceed} />
          ) : (
            <KeyStep session={session} onSaved={proceed} />
          )}
          <div style={{ textAlign: 'center', padding: '12px 12px 64px' }}>
            <button onClick={() => setKeyGate(null)}
              style={{ background: 'none', border: 'none', color: '#c9ccc6', cursor: 'pointer', textDecoration: 'underline' }}>
              Not now
            </button>
          </div>
        </main>
        <Footer />
      </div>
    )
  }

  // #/project/<id> is that project's console, #/project/<id>/settings its
  // settings and #/project/new the new-project form. They are pages of the
  // console (its left panel stays), so they are handed to Console below.
  const toConsole = () => { setView('console'); navigate('console', ['projects']) }
  // The back link of the KER, KE and AOP workspaces: the tab or project they were opened from.
  // The AOP workspace leaves to the tab or project; the KE and KER workspaces go back to the AOP or tab they were opened from.
  const backKey = route === 'aop' ? ORIGIN_KEY : FROM_KEY
  // With nothing remembered the link leads to the tab of the item's own kind.
  const kind = route === 'run' ? 'ker' : route
  const originHash = readStored(backKey) || hashFor('console', [named(TAB_NAMES, kind) ? kind : 'projects'])
  const goOrigin = () => {
    setView('console')
    window.location.hash = originHash
  }
  const backLabel = originLabel(backKey, kind)
  // The menu on the KER, KE and AOP pages: the console's tabs, one click away.
  const menuBtn: CSSProperties = { fontSize: 12, padding: '5px 10px', borderRadius: 6,
    background: 'transparent', border: '1px solid #9aa0a6', color: '#9aa0a6', cursor: 'pointer' }
  const consoleMenu = (
    <ConsoleMenu isAdmin={isAdmin} style={menuBtn}
      current={route === 'console' && isTab(routeParams[0]) ? routeParams[0] : null}
      onSelect={(tab) => { setView('console'); navigate('console', [tab]) }} />
  )
  let projectPage: ReactNode
  if (route === 'project' && routeParams[0]) {
    const pid = routeParams[0]
    projectPage = (pid === 'new' || routeParams[1] === 'settings') ? (
      <ProjectSettings
        projectId={pid === 'new' ? undefined : pid}
        isAdmin={isAdmin}
        onDone={(id) => {
          void session.refresh()
          // A saved new project replaces the blank form in the history, so Back does not show it again.
          if (pid === 'new') window.location.replace(hashFor('project', [id])); else navigate('project', [id])
        }}
        onCancel={() => (pid === 'new' ? toConsole() : navigate('project', [pid]))}
      />
    ) : (
      <ProjectConsole
        key={pid}
        projectId={pid}
        session={session}
        onBack={toConsole}
        onSettings={(id) => navigate('project', [id, 'settings'])}
        onNewKer={startNewKer}
        onAssembleAop={() => void withKeys(() => { setView('entry'); navigate('aop') })}
        onOpenAop={(id) => { setView('entry'); navigate('aop', [id]) }}
        onOpenEvaluation={openEvaluation}
        onOpenMethod={(mid) => { writeStored(ORIGIN_KEY, window.location.hash); setView('console'); navigate('console', ['methods', mid]) }}
      />
    )
  }

  // One account menu for both shells: the workspace header and the console's.
  const accountMenu = <AccountMenu session={session} />
  // One header for the KER, KE and AOP workspaces: the brand leads back to the console.
  const appHeader = (
    <header className={styles.header}>
      <h1>
        <a href={hashFor('console', ['projects'])} aria-label={`${APP_NAME}, back to the console`}
          onClick={(e) => { e.preventDefault(); toConsole() }}>{APP_NAME}</a>
      </h1>
      {consoleMenu}
      <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'center' }}>
        <a href={originHash} onClick={(e) => { if (isPlainClick(e)) { e.preventDefault(); goOrigin() } }}
          title="Back to where you came from"
          style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent', border: '1px solid #3f464c', color: '#9aa0a6', cursor: 'pointer', textDecoration: 'none' }}>
          <BackLabel text={backLabel} />
        </a>
        {session.activeProject && (
          <a href={`#/project/${encodeURIComponent(session.activeProject.id)}`}
            title="The project this work belongs to. Open its console."
            style={{ textDecoration: 'none', fontSize: 12, color: '#9aa0a6', padding: '4px 10px',
                     borderRadius: 6, border: '1px solid #3f464c' }}>
            Project: {session.activeProject.name}
          </a>
        )}
        <PlatformStatus onOpenJob={openJob} isAdmin={isAdmin} />
        {accountMenu}
        <button onClick={() => setShowAbout(true)}
          style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent', border: '1px solid #3f464c', color: '#9aa0a6', cursor: 'pointer' }}>
          About
        </button>
        <a href="/api/docs-page" target="_blank" rel="noreferrer"
          style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent', border: '1px solid #3f464c', color: '#9aa0a6', cursor: 'pointer', textDecoration: 'none', display: 'inline-flex', alignItems: 'center' }}>
          Docs<span style={srOnly}> (opens in a new tab)</span>
        </a>
      </div>
    </header>
  )
  // The Edit card, shared by the KER, KE and AOP workspaces.
  const editCard = editing && (
    <ItemProjectsModal kind={editing.kind} itemId={editing.id} title={editing.title}
      subtitle={editing.subtitle}
      onClose={() => setEditing(null)} onChanged={() => setEditing(null)}
      onDeleted={() => { setEditing(null); setEvalId(null); toConsole() }} />
  )

  // #/ke/<ke_id> is that key event's own page, as #/project/<id> is a project's.
  if (route === 'ke') {
    return (
      <div className={styles.layout}>
        <SkipLink />
        {showAbout && <AboutPanel onClose={() => setShowAbout(false)} />}
        {appHeader}
        <main id="main" tabIndex={-1} className={styles.main} aria-label="KE workspace">
          <div style={{ display: 'flex', height: '100%', minHeight: 0 }}>
            <SideNav
              header={keInfo}
              onEdit={keInfo?.evalId ? () => setEditing({
                kind: 'ke_eval', id: keInfo.evalId!, title: keInfo.title, subtitle: DELETE_TEXT.ke_eval.noun }) : undefined}
              sections={KE_SECTIONS}
              activeSection={keSection}
              onSection={(k) => setKeSection(k as KeSection)}
              toc={[]} onToc={() => undefined}
              width={navWidth} onWidthChange={setNavWidthPersisted}
            />
            <div style={{ flex: 1, minWidth: 0, height: '100%', overflowY: 'auto', background: 'white' }}>
              <div style={{ maxWidth: 900, padding: '24px 22px 60px' }}>
                <KePage keId={routeParams[0] || ''} section={keSection} onHeader={setKeInfo} />
              </div>
            </div>
          </div>
        </main>
        <Footer />
        {editCard}
      </div>
    )
  }

  // The console is its own shell — its own left bar, no KER navigation — so
  // it is returned here rather than inside the app layout below.
  if (view === 'console' || projectPage) {
    return (
      <>
        {showAbout && <AboutPanel onClose={() => setShowAbout(false)} />}
        <Console
          session={session}
          accountMenu={accountMenu}
          page={projectPage}
          onLeavePage={() => setView('console')}
          onOpenProject={(pid) => {
            session.setProject(pid)
            setEvalId(null)
            navigate('project', [pid])
          }}
          onOpenEvaluation={openEvaluation}
          onNewKer={startNewKer}
          onNewAop={() => void withKeys(() => { setView('entry'); navigate('aop') })}
          onOpenAop={(row) => {
            // The AOP's own project becomes the active one, then the address
            // names the AOP: the workspace opens that one.
            if (row.project_id) session.setProject(row.project_id)
            setView('entry'); navigate('aop', [row.id])
          }}
          onAbout={() => setShowAbout(true)}
          onOpenJob={openJob}
        />
      </>
    )
  }

  return (
    <div className={styles.layout}>
      <SkipLink />
      {showAbout && <AboutPanel onClose={() => setShowAbout(false)} />}
      {appHeader}
      <main id="main" tabIndex={-1} className={styles.main} aria-label={route === 'aop' ? 'AOP workspace' : 'KER workspace'}>
        <AnchorsProvider value={anchors}>
        <div style={{ display: 'flex', height: '100%', minHeight: 0 }}>
          {/* The AOP workspace is a second shell over the same machinery: its
              own rail and its own three screens, but a relationship opened
              inside it is the ordinary evaluation panel, unchanged. It is
              layered here rather than given its own top-level return so the
              header, the account menu and the footer stay where they are. */}
          {route === 'aop' ? (
            <AopWorkspace
              key={`${session.user?.id ?? ''}/${session.activeProject?.id ?? ''}/${routeParams[0] || ''}`}
              params={routeParams}
              rights={session.rights}
              may={session.may}
              navWidth={navWidth}
              beforeStart={(go) => void withKeys(() => void guardedStart(go))}
              onLeave={goOrigin}
              leaveLabel={backLabel}
            />
          ) : (
          <>
          <SideNav
            header={evalId && evalTitle ? evalTitle : null}
            onEdit={evalId && evalTitle ? () => setEditing({
              kind: 'evaluation', id: evalId, title: evalTitle.title, subtitle: evalTitle.subtitle }) : undefined}
            sections={SECTIONS}
            sectionsEnabled={!!evalId}
            activeSection={section}
            onSection={(k) => { setSection(k as Section); setView('evaluation') }}
            toc={toc}
            onToc={(k) => {
              setSection('topics')
              requestAnimationFrame(() => {
                document.getElementById(`topic-${k}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
              })
            }}
            width={navWidth}
            onWidthChange={setNavWidthPersisted}
          />
          <div style={{ flex: 1, minWidth: 0, height: '100%', overflow: 'hidden', background: 'white' }}>
            {view === 'entry' && (
              <div style={{ height: '100%', overflowY: 'auto' }}>
                <KerEntry
                  key={`${routeParams[1] ?? ''}/${routeParams[2] ?? ''}`}
                  prefilledKerId={route === 'ker' && routeParams[0] === 'new' ? routeParams[1] : undefined}
                  aopEvalId={route === 'ker' && routeParams[0] === 'new' ? routeParams[2] : undefined}
                  onJobStarted={(jid, payload) => {
                    setJobRequest(payload ? { jobId: jid, payload } : null); setJobAttempt(1); setView('job'); navigate('run', [jid])
                  }}
                  onExisting={openEvaluation}
                />
              </div>
            )}
            {view === 'job' && runId && (
              <div style={{ height: '100%', overflowY: 'auto' }}>
                <RunPage
                  key={runId}
                  jobId={runId}
                  attempt={jobAttempt}
                  onDone={(eid) => openEvaluation(eid, true)}
                  onOpenConsole={() => { setView('console'); navigate('console', ['settings']) }}
                  onRetry={jobRequest?.jobId === runId ? async () => {
                    // force_new: the previous attempt saved nothing, and the user
                    // asked for this run — never hand back an older evaluation here.
                    const res = await axios.post('/api/evaluate', { ...jobRequest.payload, force_new: true })
                    if (res.data?.job_id) {
                      setJobAttempt((n) => n + 1)
                      setJobRequest({ jobId: res.data.job_id, payload: jobRequest.payload })
                      window.location.replace(hashFor('run', [res.data.job_id]))
                    }
                  } : undefined}
                />
              </div>
            )}
            {view === 'evaluation' && evalId && (
              <div style={{ height: '100%' }}>
                <ErrorBoundary>
                  <EvaluationPanel key={evalId} beforeStart={(go) => void withKeys(() => void guardedStart(go))} evalId={evalId} section={section} onSection={(k) => setSection(k)} rights={session.rights} may={session.may} onTopicsLoaded={setTopicKeys} onKerLoaded={onKerLoaded} />
                </ErrorBoundary>
              </div>
            )}
          </div>
          {/* Only on the two pages that carry narrative prose. Elsewhere there is
              no text for evidence to be bound to, and a permanently docked panel
              would take width from pages that need it. */}
          {showEvidence && (
            <ErrorBoundary>
              <EvidencePanel
                data={anchors}
                evalId={evalId}
                width={evidenceWidth}
                onWidthChange={setEvidenceWidthPersisted}
                onValidated={reloadAnchors}
              />
            </ErrorBoundary>
          )}
          </>
          )}
        </div>
        </AnchorsProvider>
      </main>
      <Footer />
      {editCard}
    </div>
  )
}
