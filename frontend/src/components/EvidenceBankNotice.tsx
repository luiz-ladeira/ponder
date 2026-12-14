/**
 * NP-04 — what is never private, said where the decision is made.
 *
 * Phase 2 settled the behaviour: every grounded statement and its validation
 * records enter the shared bank and are readable by every approved user,
 * whatever the visibility of the project they came from. Phase 2 also left
 * the telling to the interface, which is this file.
 *
 * The second sentence is the one that matters and the one a shorter notice
 * would drop. A reader who is told "statements are shared" hears something
 * about sentences. What is actually disclosed is which papers were read and
 * which mechanisms were looked at — the shape of the work, not only its
 * output. Somebody deciding whether to mark a project private is deciding
 * about that, and has to be told so before they choose, not after.
 *
 * One component, used in every place the decision appears, so the three
 * places cannot come to say three different things:
 *
 *   - the project-creation form;
 *   - the visibility control on a project and on each component (NU-10,
 *     which is not built yet — the component is exported ready for it);
 *   - the privacy notice (NS-12), which is a document and names the bank in
 *     its own words.
 */

const MUTED = '#6b7178'

export const EVIDENCE_BANK_NOTICE_TESTID = 'evidence-bank-notice'

/**
 * The sentences themselves, exported so a test can assert that the notice in
 * one place is the notice in the other and not a paraphrase of it.
 */
export const EVIDENCE_BANK_NOTICE = {
  heading: 'What stays shared, whatever you choose here',
  shared: 'Statements extracted and validated in this project become shared evidence in '
    + 'the Evidence bank, visible to all users.',
  consequence: 'The papers a private project reads and the mechanisms it looks at therefore '
    + 'become visible through the bank, together with the verbatim quote and its '
    + 'identifier. The names of the project, of the assessment and of anything authored '
    + 'inside it are not.',
} as const

export default function EvidenceBankNotice({ compact = false }: {
  /** One paragraph instead of two, for a control with little room. */
  compact?: boolean
}) {
  return (
    <aside
      data-testid={EVIDENCE_BANK_NOTICE_TESTID}
      style={{
        border: '1px solid #e4e5e0', borderLeft: '3px solid #3f464c', borderRadius: 8,
        background: '#fcfcfb', padding: compact ? '8px 11px' : '11px 13px',
        fontSize: 12, color: '#3f464c', lineHeight: 1.6, maxWidth: 620,
      }}
    >
      {!compact && (
        <div style={{ fontWeight: 650, marginBottom: 5 }}>
          {EVIDENCE_BANK_NOTICE.heading}
        </div>
      )}
      <p style={{ margin: 0 }}>{EVIDENCE_BANK_NOTICE.shared}</p>
      <p style={{ margin: '6px 0 0', color: MUTED }}>
        {EVIDENCE_BANK_NOTICE.consequence}
      </p>
    </aside>
  )
}
