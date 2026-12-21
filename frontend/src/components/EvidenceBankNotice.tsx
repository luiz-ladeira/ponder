/**
 * NP-04: what is never private, said where the decision is made.
 *
 * Every grounded statement and its validation records enter the shared bank
 * and are readable by every approved user, whatever the visibility of the
 * project they came from. The second paragraph is the one a shorter notice
 * would drop. What is disclosed is which papers were read and which
 * mechanisms were looked at, the shape of the work as well as its output.
 * Somebody deciding whether to mark a project private is deciding about that
 * and has to be told before they choose.
 *
 * One component, so the places that show it cannot come to say different
 * things. It appears inside VisibilityChoice, which the new-project form and
 * the project edit dialog both use. The privacy notice (NS-12) is a document
 * and names the bank in its own words.
 */

const MUTED = '#6b7178'

export const EVIDENCE_BANK_NOTICE_TESTID = 'evidence-bank-notice'

/** The sentences, exported so a test can assert the notice is this text and not a paraphrase. */
export const EVIDENCE_BANK_NOTICE = {
  heading: 'What stays shared with either choice',
  shared: 'Statements extracted and validated in this project are added to the Evidence bank. '
    + 'Every approved user can read them.',
  consequence: 'The bank shows each statement with its verbatim quote and the identifier of '
    + 'its paper. A private project therefore still discloses which papers it read and which '
    + 'mechanisms it looked at. It never discloses the name of the project, the name of an '
    + 'assessment, or anything authored inside the project.',
} as const

export default function EvidenceBankNotice() {
  return (
    <div
      role="note"
      data-testid={EVIDENCE_BANK_NOTICE_TESTID}
      style={{
        border: '1px solid #e4e5e0', borderLeft: '3px solid #3f464c', borderRadius: 8,
        background: '#fcfcfb', padding: '11px 13px',
        fontSize: 12, color: '#3f464c', lineHeight: 1.6, maxWidth: 620,
      }}
    >
      <div style={{ fontWeight: 650, marginBottom: 5 }}>{EVIDENCE_BANK_NOTICE.heading}</div>
      <p style={{ margin: 0 }}>{EVIDENCE_BANK_NOTICE.shared}</p>
      <p style={{ margin: '6px 0 0', color: MUTED }}>{EVIDENCE_BANK_NOTICE.consequence}</p>
    </div>
  )
}
