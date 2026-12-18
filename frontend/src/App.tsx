import { useEffect, useState, Component, ReactNode } from 'react'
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
import PromptManagerPanel from './components/PromptManagerPanel'
import SetupWizard from './components/SetupWizard'
import KeyStep from './components/KeyStep'
import AboutPanel from './components/AboutPanel'
import LandingPage from './components/LandingPage'
import ExplorerPage from './components/ExplorerPage'
import { useHashRoute } from './useHashRoute'
import DatabasePanel from './components/DatabasePanel'
import StatementsDatabasePanel from './components/StatementsDatabasePanel'
import Footer from './components/Footer'
import Console from './components/Console'
import ItemControls from './components/ItemControls'
import { KePage } from './components/KeTab'
import ProjectConsole from './components/ProjectConsole'
import ProjectSettings from './components/ProjectSettings'
import JobProgress from './components/JobProgress'
import AopWorkspace, { aopOpenKey } from './components/aop/AopWorkspace'
import { guardedStart } from './sources'
import PlatformStatus, { type PlatformJob } from './components/PlatformStatus'
import AccountMenu from './components/AccountMenu'
import { useSession, apiError } from './session'
import { APP_NAME } from './appInfo'
import styles from './app.module.css'

const PROBE_MAX_RETRIES = 4

// 'console' is the screen you land on after signing in: projects, account
// and — for an administrator — users, assessments and the statement bank. The
// assessment app proper only opens once a project has been chosen, which is
// why 'landing' is gone: the console IS the landing place for a signed-in
// user, and the public page is a separate screen entirely.
type View = 'loading' | 'console' | 'entry' | 'job' | 'evaluation' | 'database' | 'statements' | 'prompts' | 'settings'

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
      setView((current) => (current === 'loading' ? 'console' : current))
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
  if (route === 'explorer') {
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
    return <LandingPage onSignedIn={() => { void session.refresh(); setView('console') }} />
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
  const openJob = (job: PlatformJob) => {
    if (job.project_id) session.setProject(job.project_id)
    if (job.kind === 'aop_ker' || job.kind === 'aop_derive') {
      if (job.project_id && job.aop_eval_id) localStorage.setItem(aopOpenKey(job.project_id), job.aop_eval_id)
      setView('entry'); navigate('aop')
    } else if (job.evaluation_id) {
      setEvalId(job.evaluation_id); setSection('review'); setView('evaluation'); navigate('ker')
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
  // settings and #/project/new the new-project form.
  if (route === 'project') {
    const pid = routeParams[0]
    // The project pages have no navbar of their own; this bar keeps the
    // Platform button on every page after sign-in.
    const platformBar = (
      <div style={{ background: '#1f2328', padding: '8px 22px', display: 'flex',
                    alignItems: 'center', gap: 8 }}>
        <strong style={{ color: 'white', cursor: 'pointer' }}
                onClick={() => { setView('console'); navigate('console') }}>{APP_NAME}</strong>
        <div style={{ marginLeft: 'auto' }}><PlatformStatus onOpenJob={openJob} /></div>
      </div>
    )
    if (pid === 'new' || routeParams[1] === 'settings') {
      return (
        <>{platformBar}
        <ProjectSettings
          projectId={pid === 'new' ? undefined : pid}
          isAdmin={isAdmin}
          onDone={(id) => { void session.refresh(); navigate('project', [id]) }}
          onCancel={() => (pid === 'new' ? navigate('console') : navigate('project', [pid]))}
        />
        </>
      )
    }
    return (
      <>{platformBar}
      <ProjectConsole
        projectId={pid}
        session={session}
        onBack={() => { setView('console'); navigate('console') }}
        onSettings={(id) => navigate('project', [id, 'settings'])}
        onNewKer={startNewKer}
        onAssembleAop={() => void withKeys(() => { setView('entry'); navigate('aop') })}
        onOpenAop={(id) => {
          localStorage.setItem(aopOpenKey(pid), id)
          setView('entry'); navigate('aop')
        }}
        onOpenEvaluation={(eid) => {
          setEvalId(eid); setSection('review'); setView('evaluation'); navigate('ker')
        }}
        onJob={(jid) => {
          setJobId(jid); setJobRequest(null); setJobAttempt(1); setView('job'); navigate('ker')
        }}
        beforeStart={(go) => void withKeys(() => void guardedStart(go))}
        onOpenMethod={(mid) => { setView('console'); navigate('console', ['methods', mid]) }}
      />
      </>
    )
  }

  // #/ke/<ke_id> is that key event's own page, as #/project/<id> is a project's.
  if (route === 'ke') {
    const backToKes = () => { setView('console'); navigate('console', ['kes']) }
    return (
      <>
        <div style={{ background: '#1f2328', padding: '8px 22px', display: 'flex',
                      alignItems: 'center', gap: 8 }}>
          <strong style={{ color: 'white', cursor: 'pointer' }} onClick={backToKes}>{APP_NAME}</strong>
          <div style={{ marginLeft: 'auto' }}><PlatformStatus onOpenJob={openJob} /></div>
        </div>
        <main style={{ maxWidth: 900, margin: '0 auto', padding: '24px 22px 60px' }}>
          <KePage keId={routeParams[0] || ''} onBack={backToKes} />
        </main>
        <Footer />
      </>
    )
  }

  // The console is its own shell — its own left bar, no KER navigation — so
  // it is returned here rather than inside the app layout below.
  if (view === 'console') {
    return (
      <>
        {showAbout && <AboutPanel onClose={() => setShowAbout(false)} />}
        <Console
          session={session}
          onOpenProject={(pid) => {
            session.setProject(pid)
            setEvalId(null)
            navigate('project', [pid])
          }}
          onOpenEvaluation={(eid) => {
            setEvalId(eid); setSection('review'); setView('evaluation'); navigate('ker')
          }}
          onOpenAop={(row) => {
            // The AOP workspace opens the AOP remembered for the active project,
            // so make the AOP's own project active first. Changing the address
            // alone left the console on screen.
            if (row.project_id) {
              session.setProject(row.project_id)
              localStorage.setItem(aopOpenKey(row.project_id), row.id)
            }
            setView('entry'); navigate('aop')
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
        <h1 onClick={() => setView('console')}
            style={{ cursor: 'pointer' }} title="Back to your projects">{APP_NAME}</h1>
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'center' }}>
          <button onClick={() => { setView('console'); navigate('console') }}
            title="Your projects"
            style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent', border: '1px solid #3f464c', color: '#9aa0a6', cursor: 'pointer' }}>
            ← Projects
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
          <AccountMenu session={session} onAdmin={() => setView('console')} />
          <button onClick={() => setShowAbout(true)}
            style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent', border: '1px solid #3f464c', color: '#9aa0a6', cursor: 'pointer' }}>
            About
          </button>
          <a href="/api/docs-page" target="_blank" rel="noreferrer"
            style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent', border: '1px solid #3f464c', color: '#9aa0a6', cursor: 'pointer', textDecoration: 'none', display: 'inline-flex', alignItems: 'center' }}>
            Docs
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
              rights={session.rights}
              may={session.may}
              navWidth={navWidth}
              beforeStart={(go) => void withKeys(() => void guardedStart(go))}
              onLeave={() => { navigate('ker'); setView(evalId ? 'evaluation' : 'entry') }}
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
            onDestination={(d) => {
              if (d === 'settings') {
                axios.get('/api/settings/status').then(r => {
                  setSettingsStatus(r.data); setView('settings')
                })
              } else {
                setView(d)
              }
            }}
          />
          <div style={{ flex: 1, minWidth: 0, height: '100%', overflow: 'hidden', background: 'white' }}>
            {view === 'entry' && (
              <div style={{ height: '100%', overflowY: 'auto' }}>
                <KerEntry
                  onJobStarted={(jid, payload) => {
                    setJobId(jid); setJobRequest(payload || null); setJobAttempt(1); setView('job')
                  }}
                  onExisting={(eid) => { setEvalId(eid); setView('evaluation') }}
                />
              </div>
            )}
            {view === 'job' && jobId && (
              <div style={{ height: '100%', overflowY: 'auto' }}>
                <JobProgress
                  jobId={jobId}
                  attempt={jobAttempt}
                  onDone={(eid) => { setEvalId(eid); setView('evaluation') }}
                  onRetry={async () => {
                    if (!jobRequest) return
                    // force_new: the previous attempt saved nothing, and the user
                    // asked for this run — never hand back an older evaluation here.
                    const res = await axios.post('/api/evaluate', { ...jobRequest, force_new: true })
                    if (res.data?.job_id) {
                      setJobAttempt((n) => n + 1)
                      setJobId(res.data.job_id)
                    }
                  }}
                />
              </div>
            )}
            {view === 'evaluation' && evalId && (
              <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
                <ItemControls kind="evaluation" id={evalId}
                  onDeleted={() => { setEvalId(null); setView('entry') }} />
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
                onOpen={(eid) => { setEvalId(eid); setSection('review'); setView('evaluation') }}
              />
            )}
            {view === 'statements' && (
              <StatementsDatabasePanel
                embedded
                onClose={() => setView(evalId ? 'evaluation' : 'entry')}
                onOpenEvaluation={(eid) => { setEvalId(eid); setSection('review'); setView('evaluation') }}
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
