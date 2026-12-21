/**
 * One loading panel for every long operation: an assessment, a reassessment and
 * a file being prepared for download.
 *
 * It shows what is running, the stage it is in, a bar and the time. A number is
 * shown only when the server sent one. Without it the bar is indeterminate and
 * the panel says the time remaining is unknown, so nothing on screen is a guess.
 * Cancel appears only where the backend can stop the work.
 */
import axios from 'axios'
import { useEffect, useRef, useState } from 'react'
import { formatDuration } from './formatDuration'
import styles from '../app.module.css'

export type Outcome = 'running' | 'done' | 'failed' | 'cancelled'

const MILESTONES = [25, 50, 75, 100]
const POLL_MS = 5000
const TICK_MS = 10_000

export interface JobProgressInfo { percent: number | null; stage: string; etaSeconds: number | null }

/**
 * What the server says about one job. The list of the caller's jobs is the one
 * place it reports percent, stage and eta_seconds, so it is read here and
 * nowhere else.
 */
export function useJobProgress(jobId: string | null, active: boolean): JobProgressInfo {
  const [info, setInfo] = useState<JobProgressInfo>({ percent: null, stage: '', etaSeconds: null })
  useEffect(() => {
    if (!jobId || !active) return
    let live = true
    const poll = async () => {
      try {
        const r = await axios.get('/api/jobs', { timeout: 4000 })
        const job = (r?.data?.jobs ?? []).find((j: { id: string }) => j.id === jobId)
        if (live && job) {
          setInfo({
            percent: typeof job.percent === 'number' ? job.percent : null,
            stage: job.stage ?? '',
            etaSeconds: typeof job.eta_seconds === 'number' ? job.eta_seconds : null,
          })
        }
      } catch { /* the next poll tries again; the panel keeps its last words */ }
    }
    void poll()
    const timer = window.setInterval(() => void poll(), POLL_MS)
    return () => { live = false; window.clearInterval(timer) }
  }, [jobId, active])
  return info
}

export default function OperationProgress({
  label, stage, percent, etaSeconds = null, startedAt, onCancel, cancelling = false,
  outcome = 'running', failure, announcement, children,
}: {
  /** What is running, e.g. "Reassessing KER 12". */
  label: string
  stage: string
  /** 0 to 100, or null when the server has no estimate. */
  percent: number | null
  /** From the server only. Without it no remaining time is claimed. */
  etaSeconds?: number | null
  /** Milliseconds since the epoch. */
  startedAt: number
  /** Present only where the backend can stop the work. */
  onCancel?: () => void
  cancelling?: boolean
  outcome?: Outcome
  /** The server's own words for a failure, announced as an alert. */
  failure?: string
  /** Replaces the computed announcement, for a caller that has its own step wording. */
  announcement?: string
  children?: React.ReactNode
}) {
  const running = outcome === 'running'
  const known = percent != null
  const shown = known ? Math.max(0, Math.min(100, Math.round(percent))) : null

  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    if (!running) return
    setNow(Date.now())
    const timer = window.setInterval(() => setNow(Date.now()), TICK_MS)
    return () => window.clearInterval(timer)
  }, [running])

  // One polite region, spoken on a change of stage and at 25, 50, 75 and 100 per cent.
  const [spoken, setSpoken] = useState('')
  const lastMilestone = useRef(0)
  useEffect(() => { if (stage) setSpoken(`${stage}.`) }, [stage])
  useEffect(() => {
    if (shown == null) return
    const reached = MILESTONES.filter((m) => m <= shown).pop() ?? 0
    if (reached > lastMilestone.current) {
      lastMilestone.current = reached
      setSpoken(`${reached} percent.`)
    }
  }, [shown])

  useEffect(() => {
    if (outcome === 'done') setSpoken('100 percent. Complete.')
    if (outcome === 'cancelled') setSpoken('Cancelled.')
  }, [outcome])

  const seconds = Math.max(0, (now - startedAt) / 1000)
  const time = [
    `Elapsed ${formatDuration(seconds)}`,
    etaSeconds != null ? `about ${etaSeconds < 60 ? 'under a minute' : formatDuration(etaSeconds)} left`
      : !known ? 'Time remaining unknown' : '',
  ].filter(Boolean).join(' · ')

  const valueText = known ? `${stage ? `${stage}, ` : ''}${shown} percent` : 'Working, no estimate'
  const icon = outcome === 'done' ? '✓' : outcome === 'failed' ? '✗' : outcome === 'cancelled' ? '⛔' : null
  return (
    <section aria-label={label} style={{ marginBottom: 16 }}>
      <div role="status" aria-live="polite" data-testid="progress-live-region" style={{
        position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap' }}>
        {failure ? '' : announcement ?? spoken}
      </div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, marginBottom: 10 }}>
        <h2 style={{ margin: 0, fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: 12 }}>
          {running
            ? <span className={styles.spinner} style={{ width: 22, height: 22, borderWidth: 2 }} />
            : <span aria-hidden style={{ fontSize: 20, color: outcome === 'failed' ? '#8d3621' : '#3f464c' }}>{icon}</span>}
          <span className={running ? styles.pulse : undefined}>{label}</span>
        </h2>
        {running && onCancel && (
          <span title={cancelling ? 'Stopping. The stage in flight finishes and no new call starts.' : 'Stop this run'}
                style={{ display: 'inline-flex' }}>
            <button type="button" onClick={onCancel} disabled={cancelling} style={{
              padding: '6px 14px', fontSize: 12, borderRadius: 6, whiteSpace: 'nowrap',
              background: cancelling ? '#3b4147' : '#7d3122', color: cancelling ? '#a7adb3' : '#e8b89a',
              border: '1px solid #8d3621', cursor: cancelling ? 'not-allowed' : 'pointer',
            }}>{cancelling ? 'Cancelling…' : 'Cancel'}</button>
          </span>
        )}
      </div>

      {children}

      {running && (
        <>
          {stage && <div style={{ fontSize: 13, color: '#2b3136', marginBottom: 6 }}>{stage}</div>}
          <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100}
               aria-valuenow={shown ?? undefined} aria-valuetext={valueText}
               style={{ position: 'relative', height: 8, borderRadius: 4, background: '#e4e5e0', overflow: 'hidden' }}>
            {known
              ? <div style={{ width: `${shown}%`, height: '100%', background: '#3f464c', transition: 'width .4s' }} />
              : <div className="ponder-indeterminate" style={{ position: 'absolute', width: '35%', height: '100%', background: '#3f464c' }} />}
          </div>
          <style>{'@keyframes ponderSlide { from { left: -35% } to { left: 100% } } '
            + '.ponder-indeterminate { animation: ponderSlide 1.6s ease-in-out infinite } '
            + '@media (prefers-reduced-motion: reduce) { .ponder-indeterminate { animation: none; left: 32% } }'}</style>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: '#4b5157', marginTop: 6 }}>
            <span>{time}</span>
            {known && <span>{shown}%</span>}
          </div>
        </>
      )}
      {failure && <div role="alert" style={{ marginTop: 8, color: '#8d3621', fontSize: 13 }}>{failure}</div>}
    </section>
  )
}
