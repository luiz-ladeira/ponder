/**
 * The Platform button of the top bar: whether the server is answering, what is
 * running, and, once a run has finished, a way to the assessed page.
 *
 * It lives in the shell, not in the page that started the job, so a reader can
 * leave a running assessment, browse anywhere, and still see that it is
 * working. The job list comes from GET /jobs (the caller's own jobs only).
 */
import axios from 'axios'
import { useCallback, useEffect, useRef, useState } from 'react'
import { usingFallback, type SourceState, type SourceStatus } from '../sources'
import { useSourceStatus } from '../useSourceStatus'
import { formatDuration } from './formatDuration'

export interface PlatformJob {
  id: string
  kind: 'ker' | 'reassess' | 'aop_ker' | 'aop_derive'
  status: string
  started_at?: number
  evaluation_id?: string | null
  aop_eval_id?: string | null
  ker_id?: string | null
  error?: string | null
  project_id?: string | null
  project_name?: string
  started_by?: string
  mine?: boolean
  /** 0 to 100, or null while the server has no estimate. */
  percent?: number | null
  /** The stage the run is in, in words, e.g. "Reading full texts". */
  stage?: string | null
  eta_seconds?: number | null
}

const POLL_MS = 5000
const SEEN_KEY = 'ponder.jobsSeen'
const DISMISSED_KEY = 'ponder.jobsDismissed'
const KEEP = 200
const ACTIVE = ['queued', 'running']

export function jobLabel(j: PlatformJob): string {
  if (j.kind === 'aop_ker') return `AOP assessment, relationship ${j.ker_id ?? ''}`.trim()
  if (j.kind === 'aop_derive') return 'AOP-level assessment'
  if (j.kind === 'reassess') return 'Reassessment'
  return j.ker_id ? `Relationship ${j.ker_id} assessment` : 'Relationship assessment'
}

/** "Anna is running a reassessment for Project X", the same for every member. */
export function runningSentence(j: PlatformJob): string {
  const who = j.mine ? 'You are' : `${j.started_by ?? 'A project member'} is`
  const what = jobLabel(j).replace(/^./, (c) => c.toLowerCase())
  return j.project_name ? `${who} running: ${what}, for ${j.project_name}.` : `${who} running: ${what}.`
}

function elapsed(startedAt?: number): string {
  if (!startedAt) return ''
  return formatDuration(Math.max(0, Date.now() / 1000 - startedAt))
}

export { formatDuration }

/** "Reassessment, KER 12, Reading full texts, 42%": where a running job is, in the server's words. */
export function progressLine(j: PlatformJob): string {
  if (!j.stage && j.percent == null) return ''
  const what = j.kind === 'reassess' ? 'Reassessment' : j.kind === 'aop_derive' ? 'AOP-level assessment' : 'Assessment'
  return [what, j.ker_id ? `KER ${j.ker_id}` : '', j.stage ?? '', j.percent != null ? `${Math.round(j.percent)}%` : '']
    .filter(Boolean).join(', ')
}

function loadIds(key: string): string[] {
  try { return JSON.parse(localStorage.getItem(key) || '[]') } catch { return [] }
}

const SOURCE_DOT: Record<SourceState, string> = {
  up: '#4caf50', degraded: '#f0ad4e', down: '#d9534f', disabled: '#9aa0a6',
}

/** "12 seconds", "5 minutes", "2 hours": how long ago, with units, whatever the reader's time zone. */
export function ago(iso: string, now = Date.now()): string {
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return ''
  const s = Math.max(0, Math.floor((now - t) / 1000))
  const unit = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
  if (s < 60) return unit(s, 'second')
  if (s < 3600) return unit(Math.floor(s / 60), 'minute')
  return unit(Math.floor(s / 3600), 'hour')
}

/** The Sources block: one row per source, each with a dot and a word, then the server's message. */
function SourcesBlock({ status, loaded }: { status: SourceStatus | null, loaded: boolean }) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 5000)
    return () => window.clearInterval(id)
  }, [])
  const head = <div style={{ fontWeight: 700, margin: '8px 0 4px' }}>Sources</div>
  if (!status) {
    return <div style={{ borderTop: '1px solid #eceee9' }}>{head}
      <div style={{ color: '#6b7178' }}>{loaded ? 'Status unavailable.' : 'Checking sources.'}</div></div>
  }
  const blocked = !status.assessment_possible
  const info = !blocked && usingFallback(status)
  // [label, dot colour state, word]. The word carries the meaning, the dot only helps.
  // While the backup carries the downloads, a slow or unavailable Europe PMC is amber, not red.
  const calm = (s: SourceState): SourceState => (info && s === 'down' ? 'degraded' : s)
  const WORD: Record<SourceState, string> = { up: 'up', degraded: 'slow', down: 'unavailable', disabled: 'off' }
  const rows: [string, SourceState, string][] = [
    ['Europe PMC (search)', status.europe_pmc.search, WORD[status.europe_pmc.search]],
    ['Europe PMC (full text)', calm(status.europe_pmc.fulltext), WORD[status.europe_pmc.fulltext]],
    ['NCBI PMC (backup)', status.ncbi_pmc.fulltext,
      info ? 'in use' : status.ncbi_pmc.fulltext === 'up' ? 'ready' : WORD[status.ncbi_pmc.fulltext]],
  ]
  const tone = blocked ? { bg: '#fbe9e7', fg: '#8d3621' } : info ? { bg: '#e3eef4', fg: '#24475c' } : null
  return (
    <div style={{ borderTop: '1px solid #eceee9' }}>
      {head}
      {rows.map(([label, state, word]) => (
        <div key={label} style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '2px 0' }}>
          <span aria-hidden style={{ width: 8, height: 8, borderRadius: '50%', background: SOURCE_DOT[state] }} />
          <span style={{ flex: 1 }}>{label}</span>
          <span style={{ fontWeight: 600 }}>{word}</span>
        </div>
      ))}
      {status.message && (
        <div role={blocked ? 'alert' : 'status'} style={{
          marginTop: 6, padding: '5px 8px', borderRadius: 5,
          background: tone?.bg ?? 'transparent', color: tone?.fg ?? '#4b5157',
        }}>{status.message}</div>
      )}
      {ago(status.checked_at, now) && (
        <div style={{ color: '#6b7178', marginTop: 4 }}>Checked {ago(status.checked_at, now)} ago.</div>
      )}
    </div>
  )
}

const BTN: React.CSSProperties = {
  fontSize: 12, padding: '4px 10px', borderRadius: 6, background: 'transparent',
  border: '1px solid #3f464c', color: '#c9ccc6', cursor: 'pointer', whiteSpace: 'nowrap',
  display: 'inline-flex', alignItems: 'center', gap: 6,
}

export default function PlatformStatus({ onOpenJob }: { onOpenJob: (job: PlatformJob) => void }) {
  const [jobs, setJobs] = useState<PlatformJob[]>([])
  const [up, setUp] = useState(true)
  const [stats, setStats] = useState<{ avg_seconds: number | null, n_timed: number }>({ avg_seconds: null, n_timed: 0 })
  const [open, setOpen] = useState(false)
  const [seen, setSeen] = useState<string[]>(() => loadIds(SEEN_KEY))
  const [dismissed, setDismissed] = useState<string[]>(() => loadIds(DISMISSED_KEY))
  const timer = useRef<number | undefined>(undefined)
  const sources = useSourceStatus(open || jobs.some((j) => ACTIVE.includes(j.status)))
  const refreshSources = sources.refresh
  useEffect(() => { if (open) void refreshSources(true) }, [open, refreshSources])
  // The badge means "an assessment cannot start". A working backup is not a warning.
  const sourceWarn = !!sources.status && !sources.status.assessment_possible

  const poll = useCallback(async () => {
    try {
      const r = await axios.get('/api/jobs', { timeout: 4000 })
      setJobs(r.data?.jobs ?? [])
      setStats({ avg_seconds: r.data?.avg_seconds ?? null, n_timed: r.data?.n_timed ?? 0 })
      setUp(true)
    } catch {
      setUp(false)
    }
  }, [])

  useEffect(() => {
    void poll()
    timer.current = window.setInterval(() => void poll(), POLL_MS)
    return () => window.clearInterval(timer.current)
  }, [poll])

  const shown = jobs.filter((j) => !dismissed.includes(j.id))
  const running = shown.filter((j) => ACTIVE.includes(j.status))
  const clearable = shown.filter((j) => !ACTIVE.includes(j.status))
  const finished = shown.filter((j) => j.status === 'done' && !seen.includes(j.id))
  const markSeen = (id: string) => {
    const next = [...seen, id].slice(-KEEP)
    setSeen(next)
    localStorage.setItem(SEEN_KEY, JSON.stringify(next))
  }
  /** Hide finished, failed or cancelled entries; a running job is never dismissed. */
  const dismiss = (ids: string[]) => {
    const next = [...dismissed, ...ids].slice(-KEEP)
    setDismissed(next)
    localStorage.setItem(DISMISSED_KEY, JSON.stringify(next))
  }

  let dot = '#4caf50'
  let text = 'Platform: ready'
  if (!up) { dot = '#d9534f'; text = 'Platform: not responding' }
  else if (running.length) { dot = '#f0ad4e'; text = `Platform: ${running.length} running` }
  else if (finished.length) { dot = '#5bc0de'; text = `Platform: ${finished.length} finished` }

  return (
    <div style={{ position: 'relative' }}>
      <button onClick={() => setOpen((o) => !o)} aria-expanded={open}
              title="Platform status and your assessments" style={BTN}>
        <span aria-hidden style={{
          width: 8, height: 8, borderRadius: '50%', background: dot,
          animation: running.length ? 'ponderPulse 1.2s ease-in-out infinite' : undefined,
        }} />
        {text}
        {sourceWarn && (
          <span role="img" aria-label="Paper sources need attention" title="Paper sources need attention"
                style={{ width: 14, height: 14, borderRadius: '50%', background: '#f0ad4e', color: '#1f2328',
                         fontSize: 10, fontWeight: 700, lineHeight: '14px', textAlign: 'center' }}>!</span>
        )}
      </button>
      <style>{'@keyframes ponderPulse { 50% { opacity: 0.25 } }'}</style>
      {open && (
        <div role="dialog" aria-label="Platform status" style={{
          position: 'absolute', right: 0, top: 'calc(100% + 6px)', width: 340, zIndex: 1100,
          background: 'white', color: '#2b3136', border: '1px solid #c9ccc6', borderRadius: 8,
          boxShadow: '0 6px 20px rgba(0,0,0,.2)', padding: 12, fontSize: 12.5,
        }}>
          <div style={{ fontWeight: 700, marginBottom: 6 }}>
            {up ? 'The platform is answering.' : 'The platform is not responding. Retrying.'}
          </div>
          <div style={{ color: '#4b5157', marginBottom: 4 }}>
            {stats.avg_seconds != null
              ? `Average time per completed assessment: ${formatDuration(stats.avg_seconds)} (${stats.n_timed} ${stats.n_timed === 1 ? 'assessment' : 'assessments'}).`
              : 'No completed assessment has been timed yet.'}
          </div>
          <SourcesBlock status={sources.status} loaded={sources.loaded} />
          {shown.length === 0 && <div style={{ color: '#6b7178' }}>No assessments running.</div>}
          {clearable.length > 0 && (
            <div style={{ borderTop: '1px solid #eceee9', paddingTop: 6, display: 'flex',
                          justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontWeight: 700 }}>Notifications ({clearable.length})</span>
              <button style={{ ...BTN, color: '#2b3136', border: '1px solid #c9ccc6' }}
                      onClick={() => dismiss(clearable.map((j) => j.id))}>
                Clear all
              </button>
            </div>
          )}
          {shown.map((j) => (
            <div key={j.id} style={{ borderTop: '1px solid #eceee9', padding: '7px 0' }}>
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: 6 }}>
                <span style={{ fontWeight: 600, flex: 1 }}>
                  {jobLabel(j)}{j.project_name ? `, ${j.project_name}` : ''}
                </span>
                {!ACTIVE.includes(j.status) && (
                  <button aria-label={`Clear notification: ${jobLabel(j)}`} title="Clear this notification"
                          onClick={() => dismiss([j.id])}
                          style={{ ...BTN, padding: '0 7px', color: '#6b7178', border: '1px solid #c9ccc6' }}>
                    ×
                  </button>
                )}
              </div>
              {ACTIVE.includes(j.status) && (
                <div style={{ color: '#8a6d1d' }}>
                  {runningSentence(j)} Running for {elapsed(j.started_at)}.
                  {j.mine && ' It keeps going while you browse.'}
                  {progressLine(j) && <div data-testid={`job-progress-${j.id}`}>{progressLine(j)}</div>}{' '}
                  <button style={{ ...BTN, color: '#2b3136', border: '1px solid #c9ccc6' }}
                          aria-label={`Open ${jobLabel(j)}`}
                          onClick={() => { setOpen(false); onOpenJob(j) }}>
                    Open
                  </button>
                </div>
              )}
              {j.status === 'done' && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ color: '#2e7d32' }}>
                    Finished{j.mine ? '' : `, started by ${j.started_by ?? 'a project member'}`}
                  </span>
                  <button style={{ ...BTN, color: '#2b3136', border: '1px solid #c9ccc6' }}
                          aria-label={`Open ${jobLabel(j)}`}
                          onClick={() => { markSeen(j.id); setOpen(false); onOpenJob(j) }}>
                    Open
                  </button>
                </div>
              )}
              {j.status === 'error' && (
                <div style={{ color: '#8d3621' }}>Failed: {j.error || 'unknown error'}</div>
              )}
              {j.status === 'cancelled' && <div style={{ color: '#6b7178' }}>Cancelled</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
