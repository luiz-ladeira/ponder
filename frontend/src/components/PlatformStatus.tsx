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
}

const POLL_MS = 5000
const SEEN_KEY = 'ponder.jobsSeen'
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
  const mins = Math.max(0, Math.floor((Date.now() / 1000 - startedAt) / 60))
  return mins < 1 ? 'under a minute' : `${mins} min`
}

export function formatDuration(seconds: number): string {
  const mins = Math.round(seconds / 60)
  if (mins < 1) return 'under a minute'
  if (mins < 60) return `${mins} min`
  return `${Math.floor(mins / 60)} h ${mins % 60} min`
}

function loadSeen(): string[] {
  try { return JSON.parse(localStorage.getItem(SEEN_KEY) || '[]') } catch { return [] }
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
  const [seen, setSeen] = useState<string[]>(loadSeen)
  const timer = useRef<number | undefined>(undefined)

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

  const running = jobs.filter((j) => ACTIVE.includes(j.status))
  const finished = jobs.filter((j) => j.status === 'done' && !seen.includes(j.id))
  const markSeen = (id: string) => {
    const next = [...seen, id].slice(-50)
    setSeen(next)
    localStorage.setItem(SEEN_KEY, JSON.stringify(next))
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
          {jobs.length === 0 && <div style={{ color: '#6b7178' }}>No assessments running.</div>}
          {jobs.map((j) => (
            <div key={j.id} style={{ borderTop: '1px solid #eceee9', padding: '7px 0' }}>
              <div style={{ fontWeight: 600 }}>
                {jobLabel(j)}{j.project_name ? `, ${j.project_name}` : ''}
              </div>
              {ACTIVE.includes(j.status) && (
                <div style={{ color: '#8a6d1d' }}>
                  {runningSentence(j)} Running for {elapsed(j.started_at)}.
                  {j.mine && ' It keeps going while you browse.'}
                </div>
              )}
              {j.status === 'done' && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ color: '#2e7d32' }}>
                    Finished{j.mine ? '' : `, started by ${j.started_by ?? 'a project member'}`}
                  </span>
                  <button style={{ ...BTN, color: '#2b3136', border: '1px solid #c9ccc6' }}
                          onClick={() => { markSeen(j.id); setOpen(false); onOpenJob(j) }}>
                    Open assessment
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
