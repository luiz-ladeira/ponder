/**
 * The right-hand evidence panel, on the KER page and the WoE evaluation only.
 *
 * It answers one question while the reader is reading: what is the sentence in
 * front of me resting on. The cards are the same grounded statements the rating
 * read — claim, verbatim quote, source — so the panel is not a summary of the
 * evidence but the evidence itself, in the order the narrative cites it.
 *
 * Its own scroll container, deliberately. Centring a card must not move the
 * reader's place in the narrative, which is what would happen if the page itself
 * scrolled.
 */
import axios from 'axios'
import { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { notifyStatementsChanged, onFocusEvidence } from './evidenceBus'
import { sectionLabel, stanceChip } from './StatementCard'
import { HeldBack, RejectPicker, type VoteSummary } from './RejectReason'

/**
 * Card background by validation status.
 *
 * Pending is PLAIN WHITE, deliberately. A tint is a decision, and an
 * unreviewed statement has had none made about it: colouring it would tell the
 * reader an assessment happened that did not. Only accepted and rejected get a
 * background, and both only ever arrive from an explicit click.
 */
const STATUS_BG: Record<string, string> = {
  accepted: '#d9e8cf',
  rejected: '#f3d0c3',
}

/**
 * What the bank knew about this statement before this assessment.
 *
 * A prior decision is information about the statement, not a decision about
 * THIS relationship — the same passage can be good evidence for one KER and
 * irrelevant to another — so it is displayed and the controls stay live.
 */
const BANK_LABEL: Record<string, string> = {
  accepted: 'accepted before',
  rejected: 'rejected before',
  pending: 'not yet validated',
}

export const MIN_EVIDENCE_WIDTH = 260
export const MAX_EVIDENCE_WIDTH = 640

/** Keep a dragged width inside the readable range. Mirrors clampNavWidth. */
export function clampEvidenceWidth(px: number): number {
  return Math.max(MIN_EVIDENCE_WIDTH, Math.min(MAX_EVIDENCE_WIDTH, Math.round(px)))
}

export interface AnchorPayload {
  anchors: {
    topic_key: string; char_start: number; char_end: number
    label: string; url: string; pmcid: string | null
    statement_ids: string[]; level: string; unresolved_reason: string
    /** The span is deleted from the prose, not marked: a duplicate citation. */
    redundant: boolean
    /** Statements from this paper an operator rejected. Shown, never counted. */
    rejected_statement_ids: string[]
    /** False for a claim anchor: its sentence is kept, not replaced. */
    replace_span: boolean
    /** False where a surrounding claim anchor already carries the marker. */
    marker: boolean
  }[]
  /** Per topic, the ids the rating read that no sentence cites. */
  unanchored: Record<string, string[]>
  cards: Record<string, {
    id: string; claim: string; supports: boolean; stance?: string | null
    counter_reason?: string | null; status: string
    consideration_key: string; study_type: string | null
    pmcid: string; citation: string; url: string; pmcid_url: string
    section: string; paragraph_index: number; verbatim_quote: string
    scope_verdict: string | null
    public_id: string | null
    origin: string
    reused_from_ker_id: string | null
    bank_validation_status: string | null
    mechanism_similarity: number | null
    validation?: VoteSummary | null
  }>
  report: Record<string, {
    citations_resolved: number; citations_unresolved: number
    read_the_ratings_slice: boolean
    citations_rejected: number
  }>
}

/** Fetched once per evaluation and shared by the panel and the markers. */
export function useAnchors(evalId: string | null): [AnchorPayload | null, () => void] {
  const [data, setData] = useState<AnchorPayload | null>(null)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    if (!evalId) { setData(null); return }
    let live = true
    axios.get(`/api/evaluation/${evalId}/anchors`)
      .then((r) => { if (live) setData(r.data) })
      .catch(() => { if (live) setData(null) })
    return () => { live = false }
  }, [evalId, tick])
  // Anchors are computed on read, so accepting or rejecting a statement changes
  // them. The reload is explicit rather than polled: the only thing that moves
  // them is an action taken here.
  return [data, () => setTick((n) => n + 1)]
}

/**
 * The resolved anchors, read by the narrative renderers deep inside the
 * evaluation panel. A context rather than props because the two render sites sit
 * in different sub-components several levels down, and rather than the module
 * bus because this is state with a lifetime (one evaluation), not an event.
 */
const AnchorsContext = createContext<AnchorPayload | null>(null)
export const AnchorsProvider = AnchorsContext.Provider

/** The anchors for the open evaluation, or null outside the two bound pages. */
export function useAnchorContext(): AnchorPayload | null {
  return useContext(AnchorsContext)
}

export default function EvidencePanel({
  data, evalId, width, onWidthChange, onValidated,
}: {
  data: AnchorPayload | null
  evalId: string | null
  width: number
  onWidthChange: (w: number) => void
  /** Re-read the anchors after a statement's status changed. */
  onValidated: () => void
}) {
  const scroller = useRef<HTMLDivElement>(null)
  const [flash, setFlash] = useState<string | null>(null)
  const [showWhy, setShowWhy] = useState(false)

  // ONE list, in the order the narrative cites them. Not subdivided by topic:
  // the panel answers "what is the evidence on this page", and a reader moving
  // down the prose crosses topic boundaries without caring where they fall.
  // Each statement appears once, at its first mention.
  const ordered = useMemo(() => {
    if (!data) return [] as string[]
    const seen = new Set<string>()
    const out: string[] = []
    for (const a of data.anchors) {
      for (const sid of [...a.statement_ids, ...(a.rejected_statement_ids ?? [])]) {
        if (seen.has(sid)) continue
        seen.add(sid)
        out.push(sid)
      }
    }
    return out
  }, [data])

  // Evidence the ratings read that no sentence cites. One list, after the rest.
  const orphans = useMemo(() => {
    if (!data) return [] as string[]
    const cited = new Set(ordered)
    const out: string[] = []
    for (const ids of Object.values(data.unanchored ?? {})) {
      for (const sid of ids) {
        if (cited.has(sid) || out.includes(sid)) continue
        out.push(sid)
      }
    }
    return out
  }, [data, ordered])

  // Optimistic status, so a card responds at once; the authoritative value
  // arrives with the anchor reload the server's write triggers.
  const [pending, setPending] = useState<Record<string, string>>({})
  // The optimistic values exist only until the server's answer arrives. Holding
  // them afterwards would let a stale guess outlive the fact it stood in for.
  useEffect(() => { setPending({}) }, [data])

  async function validate(
    id: string, action: 'accepted' | 'rejected' | 'pending', reasonCode?: string,
  ) {
    if (!evalId) return
    setPending((p) => ({ ...p, [id]: action }))
    try {
      await axios.post(`/api/evaluation/${evalId}/validate`, {
        statement_id: id, action,
        ...(action === 'rejected' ? { reason_code: reasonCode } : {}),
      })
      // Same endpoint the Evidence page posts to, so the write lands in
      // grounded_statements and the statement bank by the same path, and the
      // evaluation is marked stale exactly as it is there.
      notifyStatementsChanged()
      onValidated()
    } catch {
      setPending((p) => { const n = { ...p }; delete n[id]; return n })
    }
  }

  // The statements behind the citation the reader just clicked. They are lifted
  // out of the list and shown together at the top under "Selected evidence",
  // rather than scattered through it in citation order: the question being
  // asked is "what is THIS sentence resting on", and answering it with a scroll
  // position makes the reader reconstruct the group themselves.
  const [selected, setSelected] = useState<string[]>([])

  useEffect(() => onFocusEvidence(({ statementIds }) => {
    if (!statementIds.length) return
    setSelected(statementIds)
    requestAnimationFrame(() => {
      scroller.current?.scrollTo({ top: 0, behavior: 'smooth' })
    })
    setFlash(statementIds[0])
    window.setTimeout(
      () => setFlash((f) => (f === statementIds[0] ? null : f)), 1400)
  }), [])

  // Drag-to-resize from the panel's LEFT edge: dragging left widens it. Pointer
  // capture so the drag survives leaving the 5 px strip, as in the left nav.
  const startDrag = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault()
    const handle = e.currentTarget
    const x0 = e.clientX
    const w0 = width
    handle.setPointerCapture(e.pointerId)
    const move = (ev: PointerEvent) => onWidthChange(clampEvidenceWidth(w0 - (ev.clientX - x0)))
    const up = (ev: PointerEvent) => {
      handle.releasePointerCapture(ev.pointerId)
      handle.removeEventListener('pointermove', move)
      handle.removeEventListener('pointerup', up)
    }
    handle.addEventListener('pointermove', move)
    handle.addEventListener('pointerup', up)
  }

  // Three different things a reader must be able to tell apart. Saying "no
  // evidence" for all of them would misdescribe the assessment: a narrative that
  // cites nothing, a narrative whose citations could not be matched, and a
  // narrative resting on statements an operator has since rejected are three
  // separate facts.
  const emptyReason = (() => {
    const topics = Object.values(data?.report ?? {})
    if (!topics.length) {
      return 'This assessment was produced before narratives were bound to '
        + 'evidence, so it carries no anchors. Its statements are still on the '
        + 'Evidence page; only the link between sentence and source is missing.'
    }
    const cites = topics.reduce(
      (n, r) => n + r.citations_resolved + r.citations_unresolved, 0)
    if (!cites) {
      return 'No narrative on this page cites a source, so there is nothing to '
        + 'bind. That is a property of the text, not of the evidence behind it.'
    }
    const rejected = topics.reduce((n, r) => n + (r.citations_rejected || 0), 0)
    if (rejected === cites) {
      return `All ${cites} citations on this page name sources whose statements `
        + 'were rejected during validation. The prose still rests on them; the '
        + 'evidence no longer supports it. Re-evaluate the topics to re-derive '
        + 'the narratives from what is still admitted.'
    }
    return `None of the ${cites} citations on this page could be tied to a `
      + 'statement the rating read. That is not the same as the text having no '
      + "evidence behind it — it means the narrative's citations and the "
      + 'admitted statements could not be matched to each other.'
  })()

  // Selection lifts cards out of the main list rather than duplicating them,
  // so a statement is never shown twice in the panel.
  const selectedCards = useMemo(
    () => selected.filter((sid) => data?.cards[sid]), [selected, data])
  const restCards = useMemo(() => {
    const lifted = new Set(selectedCards)
    return ordered.filter((sid) => !lifted.has(sid))
  }, [ordered, selectedCards])

  // Name the clicked citation in the header when every selected card comes from
  // one paper, so the reader sees WHICH citation the group answers.
  const selectedLabel = (() => {
    const labels = new Set(selectedCards.map((sid) => data?.cards[sid]?.citation).filter(Boolean))
    return labels.size === 1 ? Array.from(labels)[0] : ''
  })()

  const unresolved = data
    ? Object.values(data.report).reduce((n, r) => n + r.citations_unresolved, 0)
    : 0
  const rejectedCount = data
    ? Object.values(data.report).reduce((n, r) => n + (r.citations_rejected || 0), 0)
    : 0

  return (
    <aside
      id="evidence-panel"
      aria-label="Evidence for the text on this page"
      style={{
        width, flex: '0 0 auto', display: 'flex', height: '100%', minHeight: 0,
        borderLeft: '1px solid #e4e5e0', background: '#fcfcfb',
      }}
    >
      <div
        onPointerDown={startDrag}
        onDoubleClick={() => onWidthChange(340)}
        title="Drag to resize · double-click to reset"
        style={{ width: 5, cursor: 'col-resize', flex: '0 0 auto', background: 'transparent' }}
      />
      <div ref={scroller} style={{ flex: 1, minWidth: 0, overflowY: 'auto', padding: '14px 14px 40px' }}>
        <h3 style={{ fontSize: 13, fontWeight: 700, color: '#1f2328', margin: '0 0 4px' }}>
          Evidence on this page
        </h3>
        <p style={{ fontSize: 11.5, color: '#6b7178', lineHeight: 1.6, margin: '0 0 12px' }}>
          The grounded statements the text above cites. Click a citation in the
          narrative to bring its evidence into view.
        </p>

        {!data && (
          <div style={{ fontSize: 12, color: '#6b7178' }}>Loading evidence…</div>
        )}

        {data && !ordered.length && !orphans.length && (
          <div style={{
            fontSize: 12, color: '#6b7178', lineHeight: 1.65, padding: '10px 12px',
            border: '1px dashed #c9ccc6', borderRadius: 8, background: 'white',
          }}>
            {emptyReason}
          </div>
        )}

        {unresolved > 0 && (
          <div style={{
            fontSize: 11.5, color: '#7d5200', background: '#f8eabe',
            border: '1px solid #f6e1a2', borderRadius: 6, padding: '5px 9px',
            marginBottom: 12, lineHeight: 1.55,
          }}>
            {/* One line by default: the banner used to put ~90px of amber text
                above the first card. The explanation is one click away. */}
            <button
              type="button"
              onClick={() => setShowWhy((v) => !v)}
              aria-expanded={showWhy}
              style={{
                all: 'unset', cursor: 'pointer', display: 'block', width: '100%',
                fontSize: 11.5, color: '#7d5200',
              }}
            >
              {showWhy ? '▾' : '▸'} {unresolved} citation{unresolved === 1 ? '' : 's'} without a card
              <span style={{ textDecoration: 'underline', marginLeft: 6 }}>
                {showWhy ? 'hide' : 'why?'}
              </span>
            </button>
            {showWhy && (
              <div style={{ marginTop: 4 }}>
                {unresolved} citation{unresolved === 1 ? '' : 's'} in this assessment
                could not be matched to a statement the rating read, so {unresolved === 1
                  ? 'it has' : 'they have'} no card here. In the text they are
                marked with a “?” — hover one for the reason.
                {rejectedCount > 0 && (
                  <> {rejectedCount} of {unresolved === rejectedCount ? 'those' : `those ${unresolved}`} name
                  a source whose statements were all rejected during validation —
                  the prose still cites evidence the assessment no longer admits.</>
                )}
              </div>
            )}
          </div>
        )}

        {/* The statements behind the citation just clicked, lifted out of the
            list and shown together inside one labelled container. The container
            is the "card behind the cards": it is what makes a group of five
            read as one answer to one question rather than as five neighbours. */}
        {selectedCards.length > 0 && (
          <section style={{
            border: '1px solid #d7d9d3', background: '#f0f1ee',
            borderRadius: 10, padding: '8px 8px 2px', marginBottom: 16,
          }}>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '2px 8px',
                          flexWrap: 'wrap', marginBottom: 7, padding: '0 3px' }}>
              <span style={{ fontSize: 11, fontWeight: 700, color: '#3f464c',
                             textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                Selected evidence
              </span>
              <span style={{ fontSize: 11, color: '#3f464c' }}>
                {selectedCards.length} statement{selectedCards.length === 1 ? '' : 's'}
                {' '}behind {selectedLabel ? <strong>{selectedLabel}</strong> : 'the citation you clicked'}
              </span>
              <button
                type="button"
                onClick={() => setSelected([])}
                title="Clear the selection and return to the full list"
                style={{
                  marginLeft: 'auto', fontSize: 11, color: '#3f464c',
                  background: 'none', border: 'none', cursor: 'pointer',
                  textDecoration: 'underline', padding: 0,
                }}
              >
                clear
              </button>
            </div>
            {selectedCards.map((sid) => (
              <Card key={`sel-${sid}`} card={data?.cards[sid]} flash={flash === sid}
                    pending={pending[sid]} onValidate={validate} />
            ))}
          </section>
        )}

        {/* Everything else on the page, in the order the narrative cites it. */}
        {restCards.map((sid) => (
          <Card key={sid} card={data?.cards[sid]} flash={flash === sid}
                pending={pending[sid]} onValidate={validate} />
        ))}

        {orphans.length > 0 && (
          <section style={{ marginTop: 18 }}>
            <div style={{
              fontSize: 11, fontWeight: 700, textTransform: 'uppercase',
              letterSpacing: '0.04em', color: '#4b5157', marginBottom: 3,
            }}>
              Not tied to a sentence
            </div>
            <p style={{ fontSize: 11, color: '#6b7178', lineHeight: 1.5,
                        margin: '0 0 8px' }}>
              The ratings read {orphans.length === 1 ? 'this statement'
                : `these ${orphans.length} statements`}, but no sentence on this
              page cites {orphans.length === 1 ? 'it' : 'them'}.
            </p>
            {orphans.map((sid) => (
              <Card key={sid} card={data?.cards[sid]} flash={flash === sid}
                    pending={pending[sid]} onValidate={validate} />
            ))}
          </section>
        )}
      </div>
    </aside>
  )
}

/** One grounded statement. Same shape as a card on the Evidence page. */
function Card({ card: c, flash, pending, onValidate }: {
  card: AnchorPayload['cards'][string] | undefined
  flash: boolean
  pending?: string
  onValidate: (id: string, action: 'accepted' | 'rejected' | 'pending', reasonCode?: string) => void
}) {
  const [rejecting, setRejecting] = useState(false)
  if (!c) return null
  const status = pending || c.status
  const rejected = status === 'rejected'
  return (
                <article
                  data-card={c.id}
                  style={{
                    border: '1px solid',
                    boxShadow: flash ? '0 0 0 3px rgba(63,70,76,0.18)' : 'none',
                    // Same status colouring as the Evidence page, so a card
                    // means the same thing in both places.
                    background: STATUS_BG[status] || 'white',
                    opacity: rejected ? 0.6 : 1,
                    borderColor: flash ? '#3f464c'
                      : status === 'accepted' ? '#a8c98a'
                      : rejected ? '#f3cdbd' : '#e4e5e0',
                    borderRadius: 8, padding: '9px 11px',
                    marginBottom: 9, transition: 'border-color .25s, box-shadow .25s',
                  }}
                >
                  <div style={{ display: 'flex', gap: 6, alignItems: 'center',
                                marginBottom: 5, flexWrap: 'wrap' }}>
                    <a
                      href={c.url || undefined}
                      target="_blank"
                      rel="noreferrer"
                      style={{ fontSize: 11.5, fontWeight: 700, color: '#3f464c',
                               textDecoration: 'none' }}
                    >
                      {c.citation}
                    </a>
                    {/* After the citation: the author and year is how the
                        source is named, and the accession is the pointer to the
                        Open Access full text the quote was verified against. */}
                    <a
                      href={c.pmcid_url || undefined}
                      target="_blank"
                      rel="noreferrer"
                      title="Open the full text this quote was taken from"
                      style={{
                        fontSize: 10.5, color: '#4b5157', background: '#f6f7f4',
                        border: '1px solid #e4e5e0', borderRadius: 4,
                        padding: '0 4px', textDecoration: 'none',
                        fontFamily: 'ui-monospace, monospace',
                      }}
                    >
                      {c.pmcid}
                    </a>
                    <span style={{
                      fontSize: 11, borderRadius: 10, padding: '1px 6px',
                      background: stanceChip(c).bg,
                      color: stanceChip(c).color,
                    }}>
                      {stanceChip(c).text}
                    </span>
                    {c.study_type && (
                      <span style={{
                        fontSize: 11, background: '#f0f1ee', color: '#1f2328',
                        padding: '1px 8px', borderRadius: 10, fontWeight: 500,
                      }}>
                        {c.study_type}
                      </span>
                    )}
                    {c.origin === 'bank' && (
                      <span
                        title={`Reused from the statement bank${c.reused_from_ker_id
                          ? ` (KER ${c.reused_from_ker_id})` : ''}${c.mechanism_similarity != null
                          ? ` · mechanism match ${(c.mechanism_similarity * 100).toFixed(0)}%` : ''}. `
                          + 'That decision was made for another relationship; '
                          + 'validate it again for this one.'}
                        style={{
                          fontSize: 11, background: '#f7eff6', color: '#8a5f86',
                          border: '1px solid #dfc4dc', padding: '1px 8px',
                          borderRadius: 10, fontWeight: 500,
                        }}
                      >
                        ♻ bank · {BANK_LABEL[c.bank_validation_status || ''] || 'not yet validated'}
                      </span>
                    )}
                    {sectionLabel(c.section) && (
                      <span
                        title={`Where in the paper the quote was found (${c.section})`}
                        style={{ fontSize: 11, color: '#4b5157' }}
                      >
                        {sectionLabel(c.section)}{c.paragraph_index != null && c.paragraph_index >= 0
                          ? ` ¶${c.paragraph_index + 1}` : ''}
                      </span>
                    )}
                    {c.public_id && (
                      <code style={{
                        fontSize: 10.5, color: '#4b5157', background: '#f6f7f4',
                        border: '1px solid #e4e5e0', borderRadius: 4,
                        padding: '0 4px', fontFamily: 'ui-monospace, monospace',
                      }}>
                        {c.public_id}
                      </code>
                    )}
                  </div>
                  <div style={{ fontSize: 12.5, color: '#1f2328', lineHeight: 1.55,
                                marginBottom: 6 }}>
                    {c.claim}
                  </div>
                  <HeldBack validation={c.validation} />
                  <blockquote style={{
                    margin: 0, paddingLeft: 9, borderLeft: '2px solid #c9ccc6',
                    fontSize: 11.5, color: '#4b5157', fontStyle: 'italic',
                    lineHeight: 1.55,
                  }}>
                    “{c.verbatim_quote}”
                  </blockquote>
                  {c.scope_verdict && c.scope_verdict !== 'on-mechanism' && (
                    <div style={{ fontSize: 10.5, color: '#7d5200', marginTop: 5 }}>
                      flagged by the scope reviewer: {c.scope_verdict.replace(/-/g, ' ')}
                    </div>
                  )}

                  {/* The same decision, and the same write, as on the Evidence
                      page: it updates the statement and the bank and marks the
                      evaluation stale. Ratings are NOT re-derived here — that
                      stays an explicit Re-assess, so a judgement never changes
                      under the reader without being asked for. */}
                  <div style={{ display: 'flex', gap: 5, alignItems: 'center',
                                marginTop: 7 }}>
                    <button
                      type="button"
                      onClick={() => onValidate(
                        c.id, status === 'accepted' ? 'pending' : 'accepted')}
                      title={status === 'accepted'
                        ? 'Undo — return to not reviewed'
                        : 'Accept this statement as evidence'}
                      style={{
                        fontSize: 10.5, fontWeight: 700, padding: '2px 8px',
                        borderRadius: 4, border: 'none', cursor: 'pointer',
                        background: status === 'accepted' ? '#35611f' : '#e4e5e0',
                        color: status === 'accepted' ? 'white' : '#4b5157',
                      }}
                    >
                      Accept
                    </button>
                    {rejecting ? (
                      <RejectPicker
                        onConfirm={(code) => { setRejecting(false); onValidate(c.id, 'rejected', code) }}
                        onCancel={() => setRejecting(false)}
                      />
                    ) : (
                      <button
                        type="button"
                        onClick={() => rejected ? onValidate(c.id, 'pending') : setRejecting(true)}
                        title={rejected
                          ? 'Undo — return to not reviewed'
                          : 'Reject this statement as evidence'}
                        style={{
                          fontSize: 10.5, fontWeight: 700, padding: '2px 8px',
                          borderRadius: 4, border: 'none', cursor: 'pointer',
                          background: rejected ? '#8d3621' : '#e4e5e0',
                          color: rejected ? 'white' : '#4b5157',
                        }}
                      >
                        Reject
                      </button>
                    )}
                    {rejected && (
                      <span style={{ fontSize: 10.5, color: '#8d3621' }}>
                        rejected — no longer counted in any rating
                      </span>
                    )}
                    {status !== 'accepted' && !rejected && (
                      <span style={{ fontSize: 10.5, color: '#4b5157' }}>
                        not yet reviewed
                      </span>
                    )}
                    {status === 'accepted' && (
                      <span style={{ fontSize: 10.5, color: '#35611f' }}>
                        accepted
                      </span>
                    )}
                  </div>
                </article>
  )
}
