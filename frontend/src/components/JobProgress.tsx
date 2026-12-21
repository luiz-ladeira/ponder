/**
 * The live progress view of one assessment run.
 *
 * Lifted out of App.tsx unchanged in behaviour so it can be mounted in more
 * than one shell (a single KER run and a run started from inside an AOP) and
 * tested on its own, without the application's session, routing and layout
 * around it.
 */
import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { openStream, apiError } from '../session'
import styles from '../app.module.css'

// The ladder is driven by `[STEP] <key> <running|done>` events the backend emits
// at each transition (app.py `_run_evaluation_job.step`). It used to be inferred by
// regex-matching log prose, which is why the tracker carried an "inferred" chip;
// the events replaced the guesswork, so the chip is gone.
const STEPS = [
  { key: 'fetch',    label: 'Fetch KER' },
  { key: 'query',    label: 'Build query' },
  { key: 'search',   label: 'Search PMC' },
  { key: 'fulltext', label: 'Full texts' },
  { key: 'assess',   label: 'Assess' },
  { key: 'done',     label: 'Complete' },
]

const DEVELOPER_EMAIL = 'lcladeira@uliege.be'

/**
 * A rejected credential cannot be cured by running the same job again, so the
 * "Many failures are transient ... try again" advice is wrong for it and costs
 * the reader a second futile attempt before the "contact the developer" text.
 * Provider wording varies, so this matches the status and the usual phrases.
 */
export function isAuthFailure(message: string): boolean {
  return /\b(401|403)\b|unauthori[sz]ed|authentication|invalid[_ ]api[_ ]key|incorrect api key|api key.{0,30}(invalid|rejected|not valid)|permission denied/i
    .test(message)
}

// The steps that do work; 'done' is the terminal marker, not a stage, so it is
// not counted in "step N of M". No time estimate is ever announced: the
// stages vary from seconds to many minutes with the number of papers, and a
// guess would be a claim the code cannot back.
const WORK_STEPS = STEPS.filter((s) => s.key !== 'done')
const HEARTBEAT_MS = 60_000
const NO_RETRY = 'This run was reopened, or the page was reloaded, so its settings are not known. Start it again with New KER assessment.'

type StepStatus = 'pending' | 'active' | 'done' | 'failed'

export default function JobProgress({ jobId, attempt, onDone, onRetry, onOpenConsole }: {
  jobId: string
  /** 1 for the first run, 2+ after a retry — a second failure offers the developer. */
  attempt: number
  onDone: (eid: string) => void
  /** Absent when the run's settings are not known (reopened from the Platform menu, or the page reloaded): Retry is then disabled. */
  onRetry?: () => Promise<void> | void
  /** Shows the console screen; the link alone changes the address but not the screen. */
  onOpenConsole?: () => void
}) {
  const [lines, setLines] = useState<string[]>([])
  const [done, setDone] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [cancelled, setCancelled] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  // P-11: the server's own refusal of a cancel, so a failed stop is visible
  // instead of leaving the button latched at 'Cancelling…' forever.
  const [cancelError, setCancelError] = useState<string | null>(null)
  const [retrying, setRetrying] = useState(false)
  const [reconnecting, setReconnecting] = useState(false)
  const [stepStatus, setStepStatus] = useState<Record<string, StepStatus>>({})
  const esRef = useRef<EventSource | null>(null)
  const doneRef = useRef(false)
  // P-14: a run lasts minutes and a screen-reader user otherwise hears nothing
  // from start to finish. `announcement` feeds one polite live region; the
  // step ref and start time let the heartbeat read current values rather than
  // the ones captured when the interval was created.
  const [announcement, setAnnouncement] = useState('Assessment started.')
  const currentStepRef = useRef<string | null>(null)
  const startedAtRef = useRef(Date.now())

  // The step the run was on when it failed, so the ladder shows WHERE it broke
  // instead of freezing mid-spinner.
  const markFailedWhereItStopped = () => setStepStatus((prev) => {
    const next = { ...prev }
    for (const st of STEPS) if (next[st.key] === 'active') next[st.key] = 'failed'
    return next
  })

  const finish = () => { doneRef.current = true; setDone(true); esRef.current?.close() }

  useEffect(() => {
    doneRef.current = false
    setLines([]); setDone(false); setError(null); setCancelled(false)
    setStepStatus({}); setReconnecting(false)
    currentStepRef.current = null
    startedAtRef.current = Date.now()
    setAnnouncement('Assessment started.')
    const heartbeat = window.setInterval(() => {
      if (doneRef.current) return
      const mins = Math.floor((Date.now() - startedAtRef.current) / 60_000)
      const idx = WORK_STEPS.findIndex((w) => w.key === currentStepRef.current)
      const where = idx >= 0
        ? `step ${idx + 1} of ${WORK_STEPS.length}, ${WORK_STEPS[idx].label}`
        : 'waiting for the first step'
      setAnnouncement(`Still running — ${where}. ${mins} ${mins === 1 ? 'minute' : 'minutes'} elapsed.`)
    }, HEARTBEAT_MS)
    // Opened asynchronously: the stream needs a ticket before it can be
    // authorised, because EventSource cannot send a header. `cancelled`
    // guards the gap — the effect can be torn down while the ticket is in
    // flight, and attaching handlers to a stream nobody is watching leaks it.
    let cancelled = false
    let es: EventSource | null = null
    void openStream(`/api/jobs/${jobId}/stream`).then((opened) => {
      if (cancelled) { opened.close(); return }
      es = opened
      esRef.current = opened
      wire(opened)
    })

    function wire(es: EventSource) {
    es.onopen = () => setReconnecting(false)

    es.onmessage = (e) => {
      const msg: string = e.data
      setReconnecting(false)

      // Protocol line, not prose: it drives the ladder and stays out of the log.
      const stepEvent = /^\[STEP\] (\S+) (running|done)$/.exec(msg)
      if (stepEvent) {
        const [, key, state] = stepEvent
        setStepStatus((prev) => ({ ...prev, [key]: state === 'done' ? 'done' : 'active' }))
        const idx = WORK_STEPS.findIndex((w) => w.key === key)
        if (state === 'running') currentStepRef.current = key
        if (idx >= 0) {
          setAnnouncement(`Step ${idx + 1} of ${WORK_STEPS.length}: ${WORK_STEPS[idx].label} ${state === 'running' ? 'started' : 'finished'}.`)
        }
        return
      }

      setLines((prev) => [...prev, msg])

      if (msg.startsWith('[DONE]')) {
        const eid = msg.replace('[DONE] ', '').trim()
        setAnnouncement('Assessment complete.')
        setStepStatus(() => Object.fromEntries(STEPS.map(st => [st.key, 'done' as StepStatus])))
        finish()
        if (eid && eid !== 'None') onDone(eid)
        else setError('Assessment completed but no evaluation ID was returned.')
      }
      if (msg.startsWith('[CANCELLED]')) {
        setCancelled(true)
        setAnnouncement('Assessment cancelled.')
        finish()
      }
      if (msg.startsWith('[ERROR]')) {
        setError(msg.replace('[ERROR] ', '') || 'Unknown error')
        markFailedWhereItStopped()
        finish()
      }
    }

    // A dropped stream used to leave the page spinning forever: EventSource
    // retries silently, and if the job had gone (server restarted, job id
    // forgotten) it retried against a 404 with nothing shown. Ask the job
    // endpoint what actually happened and report it.
    es.onerror = () => {
      if (doneRef.current) return
      setReconnecting(true)
      axios.get(`/api/jobs/${jobId}`).then((r) => {
        const st = r.data?.status
        if (st === 'error') {
          setError(r.data?.error || 'The assessment failed.')
          markFailedWhereItStopped()
          finish()
        } else if (st === 'cancelled') {
          setCancelled(true); finish()
        } else if (st === 'done') {
          const eid = r.data?.evaluation_id
          setStepStatus(() => Object.fromEntries(STEPS.map(x => [x.key, 'done' as StepStatus])))
          finish()
          if (eid) onDone(eid)
        }
        // still queued/running: the browser is reconnecting on its own.
      }).catch(() => {
        setError(
          'Lost contact with the assessment: the job is no longer known to the server. ' +
          'This happens when the backend restarts mid-run. Nothing was saved.',
        )
        markFailedWhereItStopped()
        finish()
      })
    }

    }

    return () => {
      doneRef.current = true
      cancelled = true
      window.clearInterval(heartbeat)
      es?.close()
    }
  }, [jobId, onDone])

  const handleCancel = async () => {
    setCancelling(true)
    setCancelError(null)
    try {
      // P-11 — axios, not a bare fetch. POST /jobs/{job_id}/cancel is a
      // `signed_in` route (backend/api/policy.py), and only the axios request
      // interceptor in session.ts attaches the bearer token. A bare window
      // fetch of the same path reached the server with no credential, was
      // refused with 401, and the rejection was swallowed by an empty catch:
      // the button stayed at 'Cancelling…' for good while the run went on
      // spending the caller's API credit.
      await axios.post(`/api/jobs/${jobId}/cancel`)
      // Only now close the stream. It used to be closed BEFORE the request, so
      // that a slow server could not make the page look stuck; but a cancel the
      // server refuses then left the reader with no stream and no button, which
      // is the worse of the two failures. The 'Cancelling…' label already covers
      // the wait, and `[CANCELLED]` arrives on the stream when the job stops.
      esRef.current?.close()
    } catch (e) {
      // The server's own words, and the control goes back to being pressable.
      setCancelError(apiError(e, 'The run could not be stopped.'))
    } finally {
      // Always: a latched button is how P-11 presented itself.
      setCancelling(false)
    }
  }

  const handleRetry = async () => {
    setRetrying(true)
    try { await onRetry?.() } finally { setRetrying(false) }
  }

  /** The failed run's log, as a file to keep or send on. */
  const logText = () => [
    `Ponder — failed assessment log`,
    `Job:      ${jobId}`,
    `Attempt:  ${attempt}`,
    `When:     ${new Date().toISOString()}`,
    `Error:    ${error || '(none recorded)'}`,
    '',
    'SESSION LOG',
    ...lines,
    '',
  ].join('\n')

  const downloadLog = () => {
    const url = URL.createObjectURL(new Blob([logText()], { type: 'text/plain;charset=utf-8' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `ponder-failed-job-${jobId.slice(0, 8)}.txt`
    a.click()
    URL.revokeObjectURL(url)
  }

  // Kept short on purpose: a mailto: body is URL-encoded into the address bar,
  // so the log travels as the downloaded attachment, not inside the link.
  const mailtoHref = () => {
    const subject = `Ponder assessment failure (job ${jobId.slice(0, 8)})`
    const body = [
      'The assessment failed twice.',
      '',
      `Job id:  ${jobId}`,
      `Attempts: ${attempt}`,
      `Error:   ${error || '(none recorded)'}`,
      '',
      'The session log is attached (downloaded from the failure panel).',
      '',
    ].join('\n')
    return `mailto:${DEVELOPER_EMAIL}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`
  }

  const stepIcon = (key: string) => {
    const st = stepStatus[key]
    if (st === 'done') return <span style={{ color: '#3f464c' }}>✓</span>
    if (st === 'failed') return <span style={{ color: '#eebcaa' }}>✗</span>
    if (st === 'active') return <span className={styles.spinnerSm} />
    return <span style={{ color: '#4b5157' }}>○</span>
  }

  const btn = (bg: string, color: string, border: string): React.CSSProperties => ({
    padding: '7px 14px', fontSize: 13, borderRadius: 6, background: bg, color,
    border: `1px solid ${border}`, cursor: 'pointer', fontWeight: 600,
    textDecoration: 'none', display: 'inline-block',
  })

  return (
    <div style={{ padding: '2rem', maxWidth: 680, margin: '0 auto' }}>
      {/* The one live region for the run. Failures are not announced here:
          the failure card below is role="alert" and carries the server's text. */}
      <div role="status" aria-live="polite" data-testid="job-live-region"
        style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap' }}>
        {error ? '' : announcement}
      </div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20, gap: 12 }}>
        <h2 style={{ margin: 0, fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: 12 }}>
          {!done && <span className={styles.spinner} style={{ width: 22, height: 22, borderWidth: 2 }} />}
          {done && !error && !cancelled && <span style={{ color: '#3f464c', fontSize: 20 }}>✓</span>}
          {done && cancelled && <span style={{ color: '#d7d9d3', fontSize: 20 }}>⛔</span>}
          {error && <span style={{ color: '#8d3621', fontSize: 20 }}>✗</span>}
          <span className={!done ? styles.pulse : undefined}>
            {cancelled ? 'Assessment cancelled' : done && !error ? 'Assessment complete' : error ? 'Assessment failed' : 'Assessment in progress…'}
          </span>
        </h2>
        {/* The title sits on the wrapper: a disabled button receives no pointer
            events, so its own tooltip would never appear. */}
        {!done && (
          <span
            title={cancelling ? 'Stopping — the stage in flight finishes, no new call starts' : 'Stop this assessment run'}
            style={{ display: 'inline-flex' }}
          >
          <button
            onClick={handleCancel}
            disabled={cancelling}
            style={{
              padding: '6px 14px', fontSize: 12, borderRadius: 6,
              background: cancelling ? '#3b4147' : '#7d3122',
              color: cancelling ? '#a7adb3' : '#e8b89a',
              border: '1px solid #8d3621', cursor: cancelling ? 'not-allowed' : 'pointer',
              whiteSpace: 'nowrap',
            }}
          >
            {cancelling ? 'Cancelling…' : '⛔ Kill session'}
          </button>
          </span>
        )}
      </div>

      {/* Step tracker */}
      <div style={{ display: 'flex', gap: 0, marginBottom: 20, background: '#2b3136', borderRadius: 8, overflow: 'hidden' }}>
        {STEPS.map((step, i) => (
          <div key={step.key} style={{
            flex: 1, padding: '10px 8px', textAlign: 'center', fontSize: 11,
            borderRight: i < STEPS.length - 1 ? '1px solid #3f464c' : 'none',
            background: stepStatus[step.key] === 'active' ? '#2b3136'
              : stepStatus[step.key] === 'failed' ? '#7d3122' : 'transparent',
            transition: 'background 0.3s',
          }}>
            <div style={{ fontSize: 16, marginBottom: 4, display: 'flex', justifyContent: 'center' }}>{stepIcon(step.key)}</div>
            <div style={{ color: stepStatus[step.key] ? '#e4e5e0' : '#6b7178', lineHeight: 1.3 }}>{step.label}</div>
          </div>
        ))}
      </div>

      {cancelError && (
        <div role="alert" style={{ marginBottom: 12, padding: '8px 12px', background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 8, color: '#8d3621', fontSize: 12.5 }}>
          The run was not stopped: {cancelError}
        </div>
      )}

      {reconnecting && !done && (
        <div style={{ marginBottom: 12, padding: '8px 12px', background: '#f8eabe', border: '1px solid #e0b73f', borderRadius: 8, color: '#2b3136', fontSize: 12.5 }}>
          Connection to the run interrupted — reconnecting…
        </div>
      )}

      {/* Log */}
      <div style={{ fontFamily: 'monospace', fontSize: 12, background: '#2b3136', color: '#c9ccc6', padding: 16, borderRadius: 8, minHeight: 160, maxHeight: 320, overflowY: 'auto' }}>
        {lines.map((l, i) => (
          <div key={i} style={{ color: l.startsWith('  [+]') ? '#c9ccc6' : l.startsWith('  [−]') ? '#e8b89a' : l.startsWith('⚠') ? '#e4e5e0' : undefined }}>
            {l}
          </div>
        ))}
        {!done && <span style={{ animation: 'blink 1s step-end infinite' }}>▌</span>}
      </div>

      {error && (
        <div role="alert" style={{ marginTop: 12, padding: '14px 16px', background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 8, color: '#8d3621', fontSize: 13 }}>
          <div style={{ fontWeight: 700, marginBottom: 6 }}>
            The assessment failed{attempt > 1 ? ` (attempt ${attempt})` : ''} — nothing was saved.
          </div>
          <div style={{ marginBottom: 12, whiteSpace: 'pre-wrap', fontFamily: 'ui-monospace, monospace', fontSize: 12, background: '#f3d0c3', padding: '8px 10px', borderRadius: 6, border: '1px solid #f3cdbd' }}>
            {error}
          </div>

          {isAuthFailure(error) ? (
            <>
              <p style={{ margin: '0 0 10px' }} data-testid="auth-failure-advice">
                <strong>The model provider rejected the API key.</strong> Running it again
                will fail the same way. Update the key (in your account, or in Settings
                if you administer this installation), then start the assessment again.
              </p>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <a href="#/console" onClick={onOpenConsole} style={btn('#8d3621', 'white', '#7d3122')}>
                  Open the console to update the key
                </a>
                <button onClick={downloadLog} style={btn('white', '#8d3621', '#e8b89a')}>
                  Download session log
                </button>
              </div>
            </>
          ) : attempt < 2 ? (
            <>
              <p style={{ margin: '0 0 10px' }}>
                Many failures are transient — a source that did not answer, a model call that
                timed out. Running it again starts a fresh attempt with the same settings.
              </p>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button onClick={handleRetry} disabled={retrying || !onRetry} aria-describedby={onRetry ? undefined : 'retry-reason'} style={btn('#8d3621', 'white', '#7d3122')}>
                  {retrying ? 'Starting…' : '↻ Try again'}
                </button>
                <button onClick={downloadLog} style={btn('white', '#8d3621', '#e8b89a')}>
                  Download session log
                </button>
              </div>
              {!onRetry && <p id="retry-reason" style={{ margin: '8px 0 0' }}>{NO_RETRY}</p>}
            </>
          ) : (
            <>
              <p style={{ margin: '0 0 10px' }}>
                It has now failed twice with the same settings, so this is unlikely to be a
                passing fault. Please send the error above and the session log to the
                developer at <strong>{DEVELOPER_EMAIL}</strong> — download the log first and
                attach it to the message.
              </p>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button onClick={downloadLog} style={btn('#8d3621', 'white', '#7d3122')}>
                  1. Download session log
                </button>
                <a href={mailtoHref()} style={btn('white', '#8d3621', '#e8b89a')}>
                  2. Email {DEVELOPER_EMAIL}
                </a>
                <button onClick={handleRetry} disabled={retrying || !onRetry} aria-describedby={onRetry ? undefined : 'retry-reason'} style={btn('white', '#4b5157', '#c9ccc6')}>
                  {retrying ? 'Starting…' : 'Try once more anyway'}
                </button>
              </div>
              {!onRetry && <p id="retry-reason" style={{ margin: '8px 0 0' }}>{NO_RETRY}</p>}
            </>
          )}
        </div>
      )}
      {cancelled && (
        <div style={{ marginTop: 12, padding: '10px 14px', background: '#f8eabe', border: '1px solid #e0b73f', borderRadius: 8, color: '#2b3136', fontSize: 13 }}>
          Session killed. Any partial results were not saved. You can start a new evaluation.
        </div>
      )}
    </div>
  )
}
