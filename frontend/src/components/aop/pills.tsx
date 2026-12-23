/**
 * The small marks the AOP workspace repeats: a confidence rating, a KER's
 * run status, and the provenance of a biological level.
 *
 * Level provenance is a correctness requirement rather than decoration. An
 * AOP-Wiki lookup, a model's inference and a placement the reader made are
 * three different claims about where a key event sits, and an inferred level
 * must never be displayed as if it were a lookup. So each gets its own mark,
 * its own colour and its own words, and none of them is omitted.
 */
import {
  type Confidence, type EntityOrigin, type KerLinkStatus, type LevelOrigin, type TopicKind,
} from '../../aop/types'
import { NO_WIKI_PAGE_REASON } from '../../links'
import RatingMark from '../../design/RatingMark'
import { ratingState } from '../../design/ratingState'

/**
 * A confidence rating. The painting is `RatingMark`'s, so a pill here, a cell
 * in the explainer and a line in the relationship graph agree about what
 * "Low" and "Not Specified" look like. This file used to hold its own
 * green/amber/red palette with no mark or pattern, so a greyscale print could
 * not tell the states apart by anything but a small lightness difference.
 *
 * `abstention` and `assessed` let a caller that knows say "Not assessed" for a
 * call that never happened, instead of "Not Specified" for a finding that
 * there was no rating. Callers that cannot say get the finding reading.
 */
export function ConfidencePill({ rating, title, abstention, assessed }: {
  rating: Confidence | string
  title?: string
  abstention?: string | null
  assessed?: boolean
}) {
  // A word this interface does not recognise is shown as sent, on the
  // no-rating encoding, so it is reportable instead of being quietly renamed.
  const known = rating === 'High' || rating === 'Moderate' || rating === 'Low' || rating === 'Not Specified'
  return (
    <RatingMark
      state={ratingState(rating, abstention, assessed)}
      variant="pill"
      title={title}
      word={!known && rating ? String(rating) : undefined}
    />
  )
}

/**
 * One word per status, and five distinguishable colours.
 *
 * `cancelled` and `failed` are deliberately far apart: a run the reader
 * stopped and a run that broke are different events, and showing the first as
 * the second invites a bug report about a thing that worked. `cancelled` is
 * also not `pending` — the relationship was started and produced nothing, so
 * "not assessed" would hide that anything happened at all.
 *
 * `unknown` is the one this frontend writes itself, for a status word it does
 * not recognise. It says so instead of guessing, and the word that arrived is
 * shown beside it so the mismatch is reportable.
 */
const STATUS_WORDS: Record<KerLinkStatus, {
  label: string; bg: string; fg: string; border: string; explain: string
}> = {
  pending: {
    label: 'not assessed', bg: '#f0f1ee', fg: '#6b7178', border: '#e4e5e0',
    explain: 'This relationship has not been run.',
  },
  running: {
    label: 'assessing', bg: '#fbeec2', fg: '#7d6212', border: '#f0cf6a',
    explain: 'A run is in flight for this relationship.',
  },
  done: {
    label: 'assessed', bg: '#dcebd1', fg: '#35611f', border: '#8cba6e',
    explain: 'This relationship has been assessed and has a report.',
  },
  failed: {
    label: 'failed', bg: '#f7d7cb', fg: '#8d3621', border: '#eebcaa',
    explain: 'The run stopped on an error. Nothing was produced; the error is reported.',
  },
  cancelled: {
    // Neutral grey, not blue: blue is the rating ramp now (design/rating.tokens.json) and a
    // stopped run is not a rating. It was a pale blue on #2d4a66, in the ramp's own family.
    label: 'cancelled', bg: '#eceeea', fg: '#3f464c', border: '#c9ccc6',
    explain: 'The run was stopped before it finished. Nothing was produced, and nothing went '
      + 'wrong: assessing it again starts a fresh run.',
  },
  unknown: {
    label: 'status not recognised', bg: '#f3d0c3', fg: '#8d3621', border: '#e8b89a',
    explain: 'The backend sent a status this version of the interface does not know. It is not '
      + 'guessed at: report it rather than reading it as not assessed.',
  },
}

/** The status as words, for places that cannot show a pill (a button title). */
export function statusLabel(status: KerLinkStatus, raw?: string | null): string {
  const s = STATUS_WORDS[status] || STATUS_WORDS.unknown
  return status === 'unknown' && raw ? `${s.label}: ${raw}` : s.label
}

export function StatusPill({ status, raw }: {
  status: KerLinkStatus
  /** The word the backend sent, shown when it was not recognised. */
  raw?: string | null
}) {
  const s = STATUS_WORDS[status] || STATUS_WORDS.unknown
  const label = status === 'unknown' && raw ? `${s.label}: ${raw}` : s.label
  return (
    <span
      title={s.explain}
      data-status={status}
      style={{
        display: 'inline-block', fontSize: 10.5, padding: '1px 6px', borderRadius: 999,
        background: s.bg, color: s.fg, border: `1px solid ${s.border}`, whiteSpace: 'nowrap',
      }}
    >{label}</span>
  )
}

export const LEVEL_ORIGIN_WORDS: Record<LevelOrigin, { mark: string; label: string; explain: string }> = {
  aopwiki: {
    mark: '◆', label: 'AOP-Wiki',
    explain: 'Read from the biological-organization-level field of the pinned AOP-Wiki snapshot.',
  },
  inferred: {
    mark: '~', label: 'inferred',
    explain: 'No level was recorded in AOP-Wiki for this key event. This one was inferred by the '
      + 'model from the event description and has not been confirmed by anyone.',
  },
  user: {
    mark: '✎', label: 'your placement',
    explain: 'You placed this key event on this level. It is carried into the annotations of the '
      + 'reports and exports and is never silently changed.',
  },
}

/** The provenance of one key event's level. Never omitted, never abbreviated away. */
export function LevelOriginMark({ origin, level }: { origin: LevelOrigin; level: string | null }) {
  const w = LEVEL_ORIGIN_WORDS[origin] || LEVEL_ORIGIN_WORDS.inferred
  const style: Record<LevelOrigin, { bg: string; fg: string; border: string }> = {
    aopwiki:  { bg: '#eceee9', fg: '#3f464c', border: '#d7d9d3' },
    inferred: { bg: '#fbeec2', fg: '#7d6212', border: '#f0cf6a' },
    user:     { bg: '#e8eef5', fg: '#2d4a66', border: '#a9c0d6' },
  }
  const c = style[origin] || style.inferred
  return (
    <span
      title={`${level || 'No level'} — ${w.explain}`}
      style={{
        display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 10.5,
        padding: '1px 6px', borderRadius: 999, background: c.bg, color: c.fg,
        border: `1px solid ${c.border}`, whiteSpace: 'nowrap',
      }}
    >
      <span aria-hidden="true">{w.mark}</span>
      {w.label}
    </span>
  )
}

const KIND_WORDS: Record<TopicKind, string> = {
  STRUCTURAL: 'read from AOP-Wiki structure, not assessed',
  PROSE: 'reported as stated, not rated',
  SYNTHESIS: 'composed across the assessed relationships, not rated',
  RATED: 'rated against the rubric',
}

/** What kind of block this is, and which Handbook section it answers. */
export function KindTag({ kind, handbookSection, nonHandbook }: {
  kind: TopicKind
  handbookSection: string
  nonHandbook?: boolean
}) {
  return (
    <span style={{ display: 'inline-flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
      <span
        title={KIND_WORDS[kind]}
        style={{
          fontSize: 10, letterSpacing: '0.06em', fontWeight: 700, color: '#6b7178',
          border: '1px solid #e4e5e0', borderRadius: 4, padding: '1px 5px', background: '#fcfcfb',
        }}
      >{kind}</span>
      {!nonHandbook && !handbookSection && (
        <span style={{ fontSize: 10.5, color: '#6b7178' }}>AOP-Wiki structure</span>
      )}
    </span>
  )
}

/** Visually hidden, still read aloud. Used for the placement announcements. */
export const srOnly: React.CSSProperties = {
  position: 'absolute', width: 1, height: 1, padding: 0, margin: -1,
  overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap', border: 0,
}

/**
 * Whether an entity is AOP-Wiki's or this project's.
 *
 * Distinct from `LevelOriginMark`, which says where one *level* came from.
 * This says whether the key event or relationship itself exists on the wiki,
 * which is what decides the link and the benchmark.
 */
export function OriginMark({ origin }: { origin: EntityOrigin }) {
  const wiki = origin !== 'user'
  return (
    <span
      title={wiki
        ? 'An AOP-Wiki entity, read from the pinned snapshot.'
        : 'Authored in this project. It has no AOP-Wiki page, cannot be matched to '
          + 'an AOP-Wiki entry, and is excluded from the benchmark.'}
      style={{
        display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 10.5,
        padding: '1px 6px', borderRadius: 999, whiteSpace: 'nowrap',
        background: wiki ? '#eceee9' : '#e8eef5',
        color: wiki ? '#3f464c' : '#2d4a66',
        border: `1px solid ${wiki ? '#d7d9d3' : '#a9c0d6'}`,
      }}
    >
      <span aria-hidden="true">{wiki ? '◆' : '✎'}</span>
      {/* Not the bare word "AOP-Wiki": the level-provenance mark beside this
          one already says that, about a different thing. These two sit on the
          same card and must not read identically. */}
      {wiki ? 'from AOP-Wiki' : 'authored here'}
    </span>
  )
}

/**
 * An AOP-Wiki link, or the reason there is none.
 *
 * `href` empty is not a failure to compute a URL: it is the statement that
 * this thing has no AOP-Wiki page. Rendering a dead anchor there would look
 * checkable and would not be, which is the same mistake as showing an
 * inferred level as a lookup. So the absence is written out instead.
 */
export function WikiLink({ href, label, kind }: {
  href: string
  label: string
  kind: keyof typeof NO_WIKI_PAGE_REASON
}) {
  if (!href) {
    return (
      <span
        data-testid={`wiki-link-absent-${kind}`}
        title={NO_WIKI_PAGE_REASON[kind]}
        style={{ fontSize: 10.5, color: '#6b7178', whiteSpace: 'nowrap' }}
      >no AOP-Wiki page</span>
    )
  }
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      style={{ fontSize: 10.5, color: '#2d4a66', whiteSpace: 'nowrap' }}
    >
      {label}<span aria-hidden="true"> ↗</span>
    </a>
  )
}
