import { useEffect, useRef, useState, Component, ReactNode, CSSProperties } from 'react'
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
import SideNav, { clampNavWidth, DEFAULT_NAV_WIDTH, type TocEntry, type AppDestination } from './components/SideNav'
import PromptManagerPanel from './components/PromptManagerPanel'
import SetupWizard from './components/SetupWizard'
import KeyStep from './components/KeyStep'
import AboutPanel from './components/AboutPanel'
import LandingPage from './components/LandingPage'
import ExplorerPage from './components/ExplorerPage'
import { hashFor, parseHash, useHashRoute, type Route } from './useHashRoute'
import DatabasePanel from './components/DatabasePanel'
import StatementsDatabasePanel from './components/StatementsDatabasePanel'
import Footer from './components/Footer'
import Console from './components/Console'
import ConsoleMenu from './components/ConsoleMenu'
import ItemControls from './components/ItemControls'
import { KePage } from './components/KeTab'
import ProjectConsole from './components/ProjectConsole'
import ProjectSettings from './components/ProjectSettings'
import JobProgress from './components/JobProgress'
import AopWorkspace from './components/aop/AopWorkspace'
import { guardedStart } from './sources'
import { srOnly } from './components/ExportMenu'
import BackLabel from './components/BackLabel'
import PlatformStatus, { type PlatformJob } from './components/PlatformStatus'
import AccountMenu from './components/AccountMenu'
import { useSession, apiError, getActiveProject, getToken } from './session'
import { APP_NAME } from './appInfo'
import { ORIGIN_KEY, FROM_KEY, readStored, writeStored } from './origin'
import styles from './app.module.css'

const PROBE_MAX_RETRIES = 4

// 'console' is the screen you land on after signing in: projects, account
// and — for an administrator — users, assessments and the statement bank. The
// assessment app proper only opens once a project has been chosen, which is
// why 'landing' is gone: the console IS the landing place for a signed-in
// user, and the public page is a separate screen entirely.
type View = 'loading' | 'console' | 'entry' | 'job' | 'evaluation' | 'database' | 'statements' | 'prompts' | 'settings'

/**
 * The screen an address stands for, or null when the address does not decide it
 * (a project or key event page draws itself from the route alone). `#/ker` with
 * no id is the KER entry; with an id, that KER workspace.
 */
function viewFor(route: Route, params: string[]): View | null {
  if (route === 'ker') return params[0] ? 'evaluation' : 'entry'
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
/** Where the KE and KER workspaces return: the same, or the AOP (with its KER and screen) they were opened from. */
function originLabel(key = ORIGIN_KEY): string {
  const { route, params } = parseHash(readStored(key))
  if (route === 'aop') return '← AOP workspace'
  if (route === 'project') return '← Project'
  return route === 'console' && TAB_NAMES[params[0]] ? `← ${TAB_NAMES[params[0]]}` : '← Projects'
}

const SCREEN_TITLES: Record<Route, string> = {
  landing: 'Welcome', ker: 'KER workspace', explorer: 'AOP-Wiki explorer', aop: 'AOP workspace',
  console: 'Console', project: 'Project', ke: 'KE workspace',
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
  const [jobId, setJobId] = useState<string | null>(null)
  // The request body the running job was started from, kept so a failed run can
  // be retried with the identical settings instead of being re-typed, and the
  // attempt number, so the second failure can point at the developer.
  const [jobRequest, setJobRequest] = useState<Record<string, unknown> | null>(null)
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
  const [evalTitle, setEvalTitle] = useState<{ title: string; subtitle?: string; wikiUrl?: string | null } | null>(null)

  // The screen follows the address: Back and Forward, a reload and a pasted link
  // land on the screen the address names, not the one last drawn.
  useEffect(() => {
    if (route === 'ker') setEvalId(routeParams[0] || null)
    const next = viewFor(route, routeParams)
    if (!next) return
    setView((v) => {
      if (v === 'loading') return v
      // `#/ker` alone also stands for a run's progress and the library views, which have no address.
      if (route === 'ker' && !routeParams[0] && v !== 'console' && v !== 'evaluation') return v
      return next
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [route, routeParams[0]])

  // Remember the console tab or project page the reader is on, for the back link of the page they open from it.
  useEffect(() => {
    // A tab or a project page only: a user's drawer or a method's page (a second segment) is not somewhere to return to.
    const onTab = (route === 'console' || (route === 'project' && routeParams[0] !== 'new')) && !routeParams[1]
    if (onTab) writeStored(ORIGIN_KEY, window.location.hash)
    if (onTab || (route === 'aop' && routeParams[0])) writeStored(FROM_KEY, window.location.hash)
  }, [route, routeParams])

  // An AOP opened by address (a reload, a link) works in the project that holds it, as opening it from the list does.
  useEffect(() => {
    const id = routeParams[0]
    if (route !== 'aop' || !id) return
    let live = true   // a late reply for the AOP the reader has left must not switch the project
    Promise.resolve(axios.get('/api/aops')).then((r) => {
      if (!live) return
      const row = (Array.isArray(r?.data) ? r.data : []).find((a: { id: string }) => a.id === id)
      const held: string[] = row?.project_ids ?? (row?.project_id ? [row.project_id] : [])
      if (held.length && !held.includes(getActiveProject())) session.setProject(held[0])
    }).catch(() => { /* the workspace reports a record it cannot read */ })
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [route, routeParams[0]])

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
  const noProject = route === 'project' && !routeParams[0]
  useEffect(() => { if (noProject) window.location.replace(hashFor('console', ['projects'])) }, [noProject])
  // On a change of screen (not the first load) say where the reader is: the tab title, and focus on the page.
  const screenKey = `${route}/${routeParams[0] ?? ''}`
  const lastScreen = useRef<string | null>(null)
  useEffect(() => {
    document.title = `${SCREEN_TITLES[route]} · ${APP_NAME}`
    const main = document.querySelector('main')
    if (lastScreen.current !== null && lastScreen.current !== screenKey && main) {
      main.setAttribute('tabindex', '-1')
      main.focus()
    }
    lastScreen.current = screenKey
  }, [screenKey])
  // While the session is still being read, a visitor (no stored token) already sees the Explorer.
  if (route === 'explorer' && (session.loading ? !getToken() : !session.signedIn)) {
    return <ExplorerPage />
  }

  if (session.loading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16, height: '100vh', alignItems: 'center', justifyContent: 'center', background: '#1f2328', color: '#9aa0a6', fontSize: 14 }}>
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
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16, height: '100vh', alignItems: 'center', justifyContent: 'center', background: '#1f2328', color: '#9aa0a6', fontSize: 14 }}>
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
    setJobId(null)
    setView('entry')
    navigate('ker')
  })

  // The page a finished run leads to: a relationship opens its evaluation, an
  // AOP run opens the AOP workspace, in the project that holds the work.
  const openEvaluation = (eid: string) => {
    setEvalId(eid); setSection('review'); setView('evaluation'); navigate('ker', [eid])
  }
  const openJob = (job: PlatformJob) => {
    if (job.project_id) session.setProject(job.project_id)
    if (job.kind === 'aop_ker' || job.kind === 'aop_derive') {
      setView('entry'); navigate('aop', job.aop_eval_id ? [job.aop_eval_id] : [])
    } else if (job.status === 'queued' || job.status === 'running') {
      // A relationship run still going: its progress page, as when it started.
      setJobId(job.id); setJobRequest(null); setJobAttempt(1); setView('job'); navigate('ker')
    } else if (job.evaluation_id) {
      openEvaluation(job.evaluation_id)
    }
  }

  if (keyGate && settingsStatus) {
    const proceed = () => { const { go } = keyGate; setKeyGate(null); go() }
    return (
      <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
        <div style={{ flex: 1 }}>
          {isAdmin ? (
            <SetupWizard status={settingsStatus} onComplete={proceed} />
          ) : (
            <KeyStep session={session} onSaved={proceed} />
          )}
          <div style={{ textAlign: 'center', padding: 12 }}>
            <button onClick={() => setKeyGate(null)}
              style={{ background: 'none', border: 'none', color: '#6b7178', cursor: 'pointer', textDecoration: 'underline' }}>
              Not now
            </button>
          </div>
        </div>
        <Footer />
      </div>
    )
  }

  // #/project/<id> is that project's console, #/project/<id>/settings its
  // settings and #/project/new the new-project form. They are pages of the
  // console (its left panel stays), so they are handed to Console below.
  // A library view: the KER workspace's side menu, also linked from the KERs, Evidence and Settings tabs.
  const openLibrary = (d: AppDestination) => {
    if (d === 'settings') {
      axios.get('/api/settings/status').then((r) => { setSettingsStatus(r.data); setView('settings') })
    } else setView(d)
    if (route === 'console') navigate('ker')
  }
  const toConsole = () => { setView('console'); navigate('console', ['projects']) }
  // The back link of the KER, KE and AOP workspaces: the tab or project they were opened from.
  // The AOP workspace leaves to the tab or project; the KE and KER workspaces go back to the AOP or tab they were opened from.
  const backKey = route === 'aop' ? ORIGIN_KEY : FROM_KEY
  const goOrigin = () => {
    setView('console')
    window.location.hash = readStored(backKey) || hashFor('console', ['projects'])
  }
  // The menu on the KER, KE and AOP pages: the console's tabs, one click away.
  const menuBtn: CSSProperties = { fontSize: 12, padding: '5px 10px', borderRadius: 6,
    background: 'transparent', border: '1px solid #9aa0a6', color: '#9aa0a6', cursor: 'pointer' }
  const consoleMenu = (
    <ConsoleMenu isAdmin={isAdmin} style={menuBtn}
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
        projectId={pid}
        session={session}
        onBack={toConsole}
        onSettings={(id) => navigate('project', [id, 'settings'])}
        onNewKer={startNewKer}
        onAssembleAop={() => void withKeys(() => { setView('entry'); navigate('aop') })}
        onOpenAop={(id) => { setView('entry'); navigate('aop', [id]) }}
        onOpenEvaluation={openEvaluation}
        onOpenMethod={(mid) => { setView('console'); navigate('console', ['methods', mid]) }}
      />
    )
  }

  // #/ke/<ke_id> is that key event's own page, as #/project/<id> is a project's.
  if (route === 'ke') {
    return (
      <>
        {showAbout && <AboutPanel onClose={() => setShowAbout(false)} />}
        <div data-dark style={{ background: '#1f2328', padding: '8px 22px', display: 'flex',
                      alignItems: 'center', gap: 8 }}>
          <h1 style={{ color: 'white', fontSize: '1.25rem', fontWeight: 700, margin: 0 }}>{APP_NAME}</h1>
          {consoleMenu}
          <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'center' }}>
            <PlatformStatus onOpenJob={openJob} />
            <AccountMenu session={session} onAdmin={toConsole} />
            <button onClick={() => setShowAbout(true)} style={menuBtn}>About</button>
            <a href="/api/docs-page" target="_blank" rel="noreferrer"
              style={{ ...menuBtn, textDecoration: 'none', display: 'inline-flex', alignItems: 'center' }}>
              Docs<span style={srOnly}> (opens in a new tab)</span></a>
          </div>
        </div>
        <main aria-label="KE workspace" style={{ maxWidth: 900, margin: '0 auto', padding: '24px 22px 60px' }}>
          <KePage keId={routeParams[0] || ''} onBack={goOrigin} backLabel={originLabel(backKey)} />
        </main>
        <Footer />
      </>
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
          page={projectPage}
          onLeavePage={() => setView('console')}
          onOpenProject={(pid) => {
            session.setProject(pid)
            setEvalId(null)
            navigate('project', [pid])
          }}
          onOpenEvaluation={openEvaluation}
          onOpenLibrary={openLibrary}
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
      {showAbout && <AboutPanel onClose={() => setShowAbout(false)} />}
      <header className={styles.header}>
        <h1>{APP_NAME}</h1>
        {consoleMenu}
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'center' }}>
          <button onClick={goOrigin}
            title="Back to where you came from"
            style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent', border: '1px solid #3f464c', color: '#9aa0a6', cursor: 'pointer' }}>
            <BackLabel text={originLabel(backKey)} />
          </button>
          {session.activeProject && (
            <a href={`#/project/${encodeURIComponent(session.activeProject.id)}`}
              title="The project this work belongs to. Open its console."
              style={{ textDecoration: 'none', fontSize: 12, color: '#9aa0a6', padding: '4px 10px',
                       borderRadius: 6, border: '1px solid #3f464c' }}>
              Project: {session.activeProject.name}
            </a>
          )}
          <PlatformStatus onOpenJob={openJob} />
          <AccountMenu session={session} onAdmin={toConsole} />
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
      <main className={styles.main}>
        <AnchorsProvider value={anchors}>
        <div style={{ display: 'flex', height: '100%', minHeight: 0 }}>
          {/* The AOP workspace is a second shell over the same machinery: its
              own rail and its own three screens, but a relationship opened
              inside it is the ordinary evaluation panel, unchanged. It is
              layered here rather than given its own top-level return so the
              header, the account menu and the footer stay where they are. */}
          {route === 'aop' ? (
            <AopWorkspace
              key={routeParams[0] || ''}
              params={routeParams}
              rights={session.rights}
              may={session.may}
              navWidth={navWidth}
              beforeStart={(go) => void withKeys(() => void guardedStart(go))}
              onLeave={goOrigin}
              leaveLabel={originLabel(backKey)}
            />
          ) : (
          <>
          {/* showSettings: the Settings screen writes the INSTALLATION's
              shared keys, caps and AOP-Wiki snapshot, so POST /settings is
              admin-only. Offering it to everyone produced "This action is
              restricted to administrators" on save. A user's own model and
              preset live in the console's Account tab instead. */}
          <SideNav
            header={evalId && evalTitle ? evalTitle : null}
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
            destination={view === 'database' || view === 'statements' || view === 'prompts' || view === 'settings' ? view : null}
            showSettings={isAdmin}
            onNewKer={startNewKer}
            onOpenAop={() => navigate('aop')}
            width={navWidth}
            onWidthChange={setNavWidthPersisted}
            onDestination={openLibrary}
          />
          <div style={{ flex: 1, minWidth: 0, height: '100%', overflow: 'hidden', background: 'white' }}>
            {view === 'entry' && (
              <div style={{ height: '100%', overflowY: 'auto' }}>
                <KerEntry
                  onJobStarted={(jid, payload) => {
                    setJobId(jid); setJobRequest(payload || null); setJobAttempt(1); setView('job')
                  }}
                  onExisting={openEvaluation}
                />
              </div>
            )}
            {view === 'job' && jobId && (
              <div style={{ height: '100%', overflowY: 'auto' }}>
                <JobProgress
                  jobId={jobId}
                  attempt={jobAttempt}
                  onDone={openEvaluation}
                  onOpenConsole={toConsole}
                  onRetry={jobRequest ? async () => {
                    // force_new: the previous attempt saved nothing, and the user
                    // asked for this run — never hand back an older evaluation here.
                    const res = await axios.post('/api/evaluate', { ...jobRequest, force_new: true })
                    if (res.data?.job_id) {
                      setJobAttempt((n) => n + 1)
                      setJobId(res.data.job_id)
                    }
                  } : undefined}
                />
              </div>
            )}
            {view === 'evaluation' && evalId && (
              <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
                <ItemControls kind="evaluation" id={evalId}
                  onDeleted={() => { setEvalId(null); setView('entry'); navigate('ker') }} />
                <div style={{ flex: 1, minHeight: 0 }}>
                  <ErrorBoundary>
                    <EvaluationPanel beforeStart={(go) => void withKeys(() => void guardedStart(go))} evalId={evalId} section={section} rights={session.rights} may={session.may} onTopicsLoaded={setTopicKeys} onKerLoaded={setEvalTitle} />
                  </ErrorBoundary>
                </div>
              </div>
            )}
            {view === 'prompts' && (
              <div style={{ height: '100%', overflowY: 'auto', padding: '1.5rem' }}>
                <PromptManagerPanel />
              </div>
            )}
            {view === 'settings' && settingsStatus && (
              <SetupWizard
                embedded
                status={settingsStatus}
                isReopen
                onComplete={() => { setView(evalId ? 'evaluation' : 'entry') }}
              />
            )}
            {view === 'database' && (
              <DatabasePanel
                embedded
                onClose={() => setView(evalId ? 'evaluation' : 'entry')}
                onOpen={openEvaluation}
              />
            )}
            {view === 'statements' && (
              <StatementsDatabasePanel
                embedded
                onClose={() => setView(evalId ? 'evaluation' : 'entry')}
                onOpenEvaluation={openEvaluation}
              />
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
    </div>
  )
}
