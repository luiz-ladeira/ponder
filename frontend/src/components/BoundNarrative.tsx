/**
 * A narrative with its citations rendered as citations and bound to the evidence.
 *
 * Two jobs, both driven by the same character ranges the backend resolver
 * returns, so what the marker points at and what the link names can never drift
 * apart:
 *
 *  1. Every citation reads "Surname et al. YEAR", hyperlinked to its PubMed
 *     record. Where the prose printed a bare accession, the accession is
 *     replaced — an accession names a database row, not an author, and a reader
 *     cannot tell whose work is being cited from one.
 *  2. Each bound citation carries a marker that centres the matching cards in
 *     the evidence panel.
 *
 * Nothing is invented here. Where the resolver could not tie a citation to a
 * source, the prose's own token is shown back with the reason on hover, because
 * silently dropping it would leave the page claiming a citation it cannot
 * substantiate.
 */
import { focusEvidence } from './evidenceBus'
import type { AnchorPayload } from './EvidencePanel'

type Anchor = AnchorPayload['anchors'][number]
type Cards = AnchorPayload['cards']

/**
 * A marker's colour, from the validation state of the statements it points at.
 *
 * The point is to make review progress legible in the body text: a reader
 * scanning the narrative should see which sentences rest on evidence they have
 * already judged without opening the panel. Mixed is its own colour rather than
 * rounding to accepted or rejected, because a claim resting on one accepted and
 * one rejected statement is in a different state from either.
 */
function markerTone(ids: string[], cards: Cards | undefined) {
  const seen = ids.map((i) => cards?.[i]?.status).filter(Boolean) as string[]
  const acc = seen.filter((s) => s === 'accepted').length
  const rej = seen.filter((s) => s === 'rejected').length
  if (!seen.length || (!acc && !rej)) {
    return { bg: '#f0f1ee', border: '#d7d9d3', fg: '#3f464c', note: 'not yet reviewed' }
  }
  if (acc === seen.length) {
    return { bg: '#d9e8cf', border: '#c8deba', fg: '#35611f', note: 'accepted' }
  }
  if (rej === seen.length) {
    return { bg: '#f3d0c3', border: '#f3cdbd', fg: '#8d3621', note: 'rejected' }
  }
  return {
    bg: '#f8eabe', border: '#f6e1a2', fg: '#7d5200',
    note: `${acc} accepted, ${rej} rejected, ${seen.length - acc - rej} not reviewed`,
  }
}

/**
 * ONE button per citation, carrying the number of statements behind it.
 *
 * A button per statement was tried and is unreadable: a citation resting on 21
 * statements produced 21 superscripts and buried the sentence. The count is the
 * useful number in the text; the statements themselves belong in the panel,
 * which is where clicking this sends them.
 *
 * Its colour is the review state of the whole group — green when every
 * statement behind the citation has been accepted, red when all rejected, amber
 * while the group is split — so the body text still shows how far the review
 * has got without opening anything.
 */
function StatementPills({ ids, topicKey, cards }: {
  ids: string[]; topicKey: string; cards?: Cards
}) {
  if (!ids.length) return null
  const tone = markerTone(ids, cards)
  const n = ids.length
  return (
    <button
      type="button"
      aria-label={`Show the ${n} statement${n === 1 ? '' : 's'} behind this citation (${tone.note})`}
      aria-controls="evidence-panel"
      title={`${n} statement${n === 1 ? '' : 's'} · ${tone.note} — click to group them in the evidence panel`}
      onClick={() => focusEvidence({ statementIds: ids, topicKey })}
      style={{
        all: 'unset', cursor: 'pointer', verticalAlign: 'super',
        // 11px floor: at 0.68em the digits were 8.8px. Padding and a minimum
        // width enlarge the hit area; line-height 1 keeps the line height.
        fontSize: 'max(11px, 0.68em)', fontWeight: 700, color: tone.fg,
        display: 'inline-block', minWidth: 18, textAlign: 'center',
        boxSizing: 'border-box',
        background: tone.bg, border: `1px solid ${tone.border}`,
        borderRadius: 4, padding: '2px 4px', marginLeft: 2, lineHeight: 1,
      }}
    >
      {n}
    </button>
  )
}

export default function BoundNarrative({
  text, topicKey, anchors, cards, style,
}: {
  text: string
  topicKey: string
  anchors: Anchor[] | undefined
  /** Statement cards, read only for each marker's validation colour. */
  cards?: Cards
  style?: React.CSSProperties
}) {
  const all = (anchors ?? []).filter((a) => a.topic_key === topicKey)

  // Two kinds of anchor over one string. A citation anchor REPLACES its token
  // with the rendered citation; a claim anchor spans a whole sentence that must
  // survive untouched and only gains a marker at its end. They nest, so the
  // walk is over a single ordered list of positions rather than over either
  // kind on its own.
  type Event =
    | { at: number; kind: 'citation'; a: Anchor; group: Anchor[] }
    | { at: number; kind: 'claim'; a: Anchor; group?: undefined }
  // Two statements from the same paper, or two papers the prose cites under one
  // author and year, should read as ONE citation with its markers side by side.
  // Printing "Zhang et al. 2026 Zhang et al. 2026" names the source twice for
  // what a reader sees as a single reference.
  const citations = all
    .filter((a) => a.replace_span && a.char_end <= text.length)
    .sort((x, y) => x.char_start - y.char_start)
  const merged: { head: Anchor; group: Anchor[] }[] = []
  citations.forEach((a) => {
    const last = merged[merged.length - 1]
    // Only when they are adjacent in the prose, separated by nothing but a
    // citation separator — otherwise two mentions a paragraph apart would
    // collapse into one and the second sentence would lose its citation.
    const gap = last ? text.slice(last.group[last.group.length - 1].char_end,
                                 a.char_start) : ''
    if (last && !last.head.redundant && !a.redundant
        && last.head.label && a.label === last.head.label
        && /^[\s;,]*$/.test(gap)) {
      last.group.push(a)
      return
    }
    merged.push({ head: a, group: [a] })
  })

  const events: Event[] = [
    ...merged.map(({ head, group }): Event => ({
      at: head.char_start, kind: 'citation', a: head, group })),
    ...all.filter((a) => !a.replace_span && a.char_end <= text.length)
      .map((a): Event => ({ at: a.char_end, kind: 'claim', a })),
  ].sort((x, y) => x.at - y.at || (x.kind === 'claim' ? -1 : 1))

  const parts: React.ReactNode[] = []
  let pos = 0
  events.forEach((ev, i) => {
    if (ev.at < pos) return          // overlapping or stale range: skip it
    if (ev.at > pos) parts.push(text.slice(pos, ev.at))
    pos = ev.at

    if (ev.kind === 'claim') {
      parts.push(<ClaimMarker key={`c${i}`} anchor={ev.a} topicKey={topicKey}
                              cards={cards} />)
      return
    }

    const a = ev.a
    const group = ev.group ?? [a]
    pos = group[group.length - 1].char_end
    if (a.redundant) return          // the accession and its separator are deleted

    const label = a.label || text.slice(a.char_start, a.char_end)
    parts.push(a.url
      ? <a key={`l${i}`} href={a.url} target="_blank" rel="noreferrer"
           style={{ color: '#3f464c', textDecoration: 'none' }}>{label}</a>
      : <span key={`l${i}`}>{label}</span>)

    // A citation inside a claim-bound narrative links but does not mark: the
    // claim around it already says what the sentence rests on.
    if (!a.marker) return

    // One button for the whole merged group. Two anchors that render the same
    // label are one citation to a reader, so they get one control.
    const groupIds = Array.from(new Set(group.flatMap((g) => g.statement_ids)))
    if (groupIds.length) {
      parts.push(
        <StatementPills key={`m${i}`} ids={groupIds} topicKey={topicKey}
                        cards={cards} />,
      )
    }
    group.forEach((g, j) => {
      const n = g.statement_ids.length
      if (n > 0) {
        // already covered by the single group button above
      } else {
        // No card to open, so no button: a control that does nothing when
        // pressed is worse than a mark that explains itself.
        parts.push(
          <span
            key={`m${i}-${j}`}
            title={g.unresolved_reason || 'No admitted statement matches this citation.'}
            aria-label={`${label}: not tied to evidence in this assessment`}
            style={{
              verticalAlign: 'super', fontSize: 'max(11px, 0.68em)', fontWeight: 700,
              color: '#7d5200', background: '#f8eabe', border: '1px solid #f6e1a2',
              borderRadius: 4, padding: '0 3px', marginLeft: 2, cursor: 'help',
            }}
          >
            ?
          </span>,
        )
      }
    })
  })
  parts.push(text.slice(pos))

  return <p style={style}>{parts}</p>
}

/**
 * The marker for one claim: "this sentence rests on these statements".
 *
 * Distinguished from a citation marker on purpose. A citation marker means a
 * paper is cited nearby; this one means the rating named the evidence for this
 * claim, which is a stronger statement and should not look identical.
 */
function ClaimMarker({ anchor: a, topicKey, cards }: {
  anchor: Anchor; topicKey: string; cards?: Cards
}) {
  const n = a.statement_ids.length
  if (n === 0) {
    return (
      <span
        title={a.unresolved_reason}
        aria-label="This claim rests on no statement in the evidence"
        style={{
          verticalAlign: 'super', fontSize: 'max(11px, 0.68em)', fontWeight: 700,
          color: '#4b5157', background: '#f6f7f4', border: '1px dashed #d7d9d3',
          borderRadius: 4, padding: '0 3px', marginLeft: 2, cursor: 'help',
        }}
      >
        ∅
      </span>
    )
  }
  return <StatementPills ids={a.statement_ids} topicKey={topicKey} cards={cards} />
}
