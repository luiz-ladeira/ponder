import { useState } from 'react'

/** The reasons the server accepts for a rejection (backend vote_tally.REJECT_REASONS). */
export const REJECT_REASONS: { code: string; label: string }[] = [
  { code: 'quote_does_not_support', label: 'The quote does not support the claim' },
  { code: 'wrong_direction', label: 'Wrong direction' },
  { code: 'wrong_study_type', label: 'Wrong study type' },
  { code: 'wrong_key_events', label: 'Wrong key events' },
  { code: 'too_vague', label: 'Too vague' },
  { code: 'other', label: 'Other' },
]

export function reasonLabel(code?: string | null): string {
  return REJECT_REASONS.find((r) => r.code === code)?.label || ''
}

/** The vote summary the API returns on a statement (backend _vote_summary). */
export interface VoteSummary {
  accepted: number
  rejected: number
  total: number
  verdict: string
  overridden: boolean
  split?: boolean
  /** Present only for named voters inside the originating project. */
  votes?: { action: string; by: string; rationale?: string; reason_code?: string }[]
}

// Mirror backend vote_tally.MIN_VOTERS_TO_REINSTATE and REINSTATE_SHARE.
export const MIN_VOTERS_TO_REINSTATE = 3
export const REINSTATE_SHARE = 2 / 3

/**
 * The plain sentence for a statement the vote holds back, or '' when it is not
 * held back. A rejection with no accepts holds a statement back; it comes back
 * only when at least three people have voted and two thirds of them accepted.
 */
export function heldBackSentence(v?: VoteSummary | null): string {
  if (!v || v.rejected < 1 || v.verdict === 'accepted') return ''
  if (v.overridden) return 'Held back: an administrator has ruled on this statement'
  const n = (k: number, w: string) => `${k} ${w}${k === 1 ? '' : 's'}`
  return `Held back: ${n(v.rejected, 'rejection')}, needs ${MIN_VOTERS_TO_REINSTATE} votes at two thirds accepting`
}

/** Reasons given by named voters, shown only when the API sent the voter list. */
export function namedReasons(v?: VoteSummary | null): string[] {
  return (v?.votes || [])
    .filter((x) => x.action === 'rejected' && x.reason_code)
    .map((x) => `${x.by}: ${reasonLabel(x.reason_code) || x.reason_code}`)
}

/** A required pick-list shown when a reviewer presses Reject. */
export function RejectPicker({ onConfirm, onCancel }: {
  onConfirm: (reasonCode: string) => void
  onCancel: () => void
}) {
  const [code, setCode] = useState('')
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12 }}>
      <select
        aria-label="Reason for rejecting"
        value={code}
        onChange={(e) => setCode(e.target.value)}
        style={{ fontSize: 12, padding: '2px 4px', maxWidth: 220 }}
      >
        <option value="">Choose a reason</option>
        {REJECT_REASONS.map((r) => <option key={r.code} value={r.code}>{r.label}</option>)}
      </select>
      <div style={{ display: 'flex', gap: 4 }}>
        <button
          type="button"
          disabled={!code}
          onClick={() => onConfirm(code)}
          style={{ fontSize: 12, padding: '2px 8px', borderRadius: 4, border: 'none',
                   background: code ? '#8d3621' : '#e4e5e0', color: code ? 'white' : '#9aa0a6',
                   cursor: code ? 'pointer' : 'not-allowed' }}
        >Confirm rejection</button>
        <button
          type="button"
          onClick={onCancel}
          style={{ fontSize: 12, padding: '2px 8px', borderRadius: 4, border: 'none',
                   background: '#e4e5e0', color: '#4b5157', cursor: 'pointer' }}
        >Cancel</button>
      </div>
    </div>
  )
}

/** The held-back sentence, with named reasons when the caller may see them. */
export function HeldBack({ validation }: { validation?: VoteSummary | null }) {
  const text = heldBackSentence(validation)
  if (!text) return null
  const reasons = namedReasons(validation)
  return (
    <p style={{ fontSize: 11.5, color: '#8d3621', margin: '4px 0 0' }}>
      {text}
      {reasons.length > 0 && <> ({reasons.join('; ')})</>}
    </p>
  )
}
