import { useEffect, useState, type ComponentProps } from 'react'
import axios from 'axios'
import JobProgress from './JobProgress'
import { hashFor } from '../useHashRoute'

/**
 * The page at #/run/<job id>. It asks the server what became of the run, then
 * shows its progress while it goes on, its result once it has finished, or says
 * it is gone. A reload, Back or a bookmark of the address all arrive here.
 */
const ENDED_BECAUSE: Record<string, string> = {
  cancelled: 'It was cancelled.',
  error: 'It ended with an error.',
  failed: 'It ended with an error.',
  interrupted: 'The server restarted while it was running.',
  done: 'It finished without saving a result.',
}

type Check = { state: 'checking' } | { state: 'live' } | { state: 'ended'; why: string; error?: string } | { state: 'gone' }

export default function RunPage({ jobId, ...progress }: ComponentProps<typeof JobProgress>) {
  const [check, setCheck] = useState<Check>({ state: 'checking' })
  useEffect(() => {
    let live = true
    // A finished run goes to its record; the history entry is replaced so Back does not return to the run.
    const open = (to: string) => window.location.replace(to)
    axios.get(`/api/jobs/${jobId}`).then((r) => {
      if (!live) return
      const { status, kind, error, evaluation_id: evalId, aop_eval_id: aopId } = r.data ?? {}
      if (aopId && String(kind).startsWith('aop')) open(hashFor('aop', [aopId]))
      else if (status === 'done' && evalId) open(hashFor('ker', [evalId]))
      else if (status in ENDED_BECAUSE) setCheck({ state: 'ended', why: ENDED_BECAUSE[status], error: error || undefined })
      else setCheck({ state: 'live' })
    }).catch((e) => {
      if (!live) return
      // Only a 404 means the run is gone; any other failure leaves JobProgress to report what it can.
      setCheck(e?.response?.status === 404 ? { state: 'gone' } : { state: 'live' })
    })
    return () => { live = false }
  }, [jobId])

  if (check.state === 'live') return <JobProgress jobId={jobId} {...progress} />
  if (check.state === 'checking') return <p role="status" style={{ padding: 24, fontSize: 13, color: '#6b7178' }}>Checking this run…</p>
  return (
    <div style={{ padding: 24, maxWidth: 560, fontSize: 14, lineHeight: 1.6 }}>
      <h2 style={{ fontSize: 16, margin: '0 0 8px' }}>Run progress</h2>
      <p role="status" style={{ margin: '0 0 8px' }}>
        {check.state === 'ended' ? `This run ended. ${check.why}` : 'This run is no longer available.'}
      </p>
      {check.state === 'ended' && check.error && <p style={{ margin: '0 0 8px', color: '#8d3621' }}>{check.error}</p>}
      <a href={hashFor('console', ['ker'])}>Go to the KERs tab</a>
    </div>
  )
}
