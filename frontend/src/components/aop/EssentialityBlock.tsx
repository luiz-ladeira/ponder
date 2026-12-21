/**
 * The one action on key event essentiality (Handbook §4B): extract evidence
 * from the papers the relationship assessments already cite.
 *
 * It calls the model, so it runs only when the reader presses the button and
 * never on load. The essentiality table and its single rating are drawn by
 * `HandbookAssessment`; the Handbook rates essentiality once for the AOP, and a
 * rating per key event is a number the method does not produce.
 */
import { useState } from 'react'
import { apiError } from '../../session'
import { extractEssentiality } from '../../aop/api'

export default function EssentialityBlock({ aopEvalId, canAssess, onStarted, beforeStart }: {
  aopEvalId: string
  canAssess: boolean
  /** Receives the job id; the workspace then shows the run's progress. */
  onStarted: (jobId: string) => void
  /** Gate for a model call: runs go() once a key is in place. */
  beforeStart?: (go: () => void) => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = async () => {
    setBusy(true); setError(null)
    try {
      const jobId = await extractEssentiality(aopEvalId)
      if (jobId) onStarted(jobId)
      else setError('The extraction was accepted but no job id came back.')
    } catch (e) {
      setError(apiError(e, 'The essentiality evidence could not be extracted.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div data-testid="essentiality-extract" style={{ marginTop: 12 }}>
      <p style={{ fontSize: 11.5, color: '#6b7178', lineHeight: 1.6, margin: '0 0 6px', maxWidth: 760 }}>
        This reads the papers already cited by the relationship assessments for studies that
        manipulated a key event, and re-downloads only the papers that are not cached. It uses the
        model, so it runs only when you start it.
      </p>
      <button
        type="button"
        disabled={busy || !canAssess}
        title={canAssess ? undefined : 'Extracting evidence needs assessment rights in this project'}
        onClick={() => (beforeStart ?? ((go) => go()))(() => void run())}
        style={{
          fontSize: 12.5, padding: '6px 12px', borderRadius: 6, fontWeight: 600, border: 'none',
          background: canAssess && !busy ? '#1f2328' : '#9aa0a6', color: 'white',
          cursor: canAssess && !busy ? 'pointer' : 'not-allowed',
        }}
      >{busy ? 'Starting…' : 'Extract evidence from the KER papers'}</button>
      {error && (
        <div role="alert" style={{
          marginTop: 8, padding: '6px 10px', background: '#f3d0c3', border: '1px solid #e8b89a',
          borderRadius: 6, color: '#8d3621', fontSize: 12.5,
        }}>{error}</div>
      )}
    </div>
  )
}
