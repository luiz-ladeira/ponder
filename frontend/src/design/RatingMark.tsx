/**
 * The single painting rule for a rating.
 *
 * Anything that shows a High, Moderate, Low, Not Specified, Not assessed or
 * Not rated by policy goes through here, so that one state always looks like
 * one thing. Before this there were five private palettes (the pill, the
 * landing chain, the explainer, the report and the AOP-Wiki page), one of which
 * claimed to be Okabe-Ito while holding green, amber and red, and two of which
 * printed Low and Not Specified one luminance step apart.
 *
 * Redundant encoding is the requirement, not a nicety: fill, a 1 px border in
 * the state's own edge colour, pips or a mark glyph, a pattern for the absence
 * states, and the word. Remove the colour and every state is still distinct;
 * the border is there because the Moderate and Low fills alone are under 3:1
 * against white.
 *
 * The accessible name is always the word. The glyph is `aria-hidden`.
 */
import type { CSSProperties, ReactElement } from 'react'
import { RATING, type RatingMarkSpec, type RatingStateId } from './tokens'
import { pillStyle } from './ratingTone'

const PIP_R = 2.4
const PIP_STEP = 7

/** Pixel width of a glyph, so a caller can lay out the word beside it. */
export function glyphWidth(mark: RatingMarkSpec): number {
  return mark.kind === 'pips' ? PIP_STEP * 2 + PIP_R * 2 : PIP_R * 2 + 2
}

/**
 * The mark as SVG elements, origin at its top-left, 8 px tall. Geometry only,
 * so it renders identically inline in HTML and inside an exported figure, and
 * is made of shapes rather than font characters so it survives a rasteriser
 * with no fonts.
 */
export function RatingGlyph({ state, x = 0, y = 0 }: {
  state: RatingStateId; x?: number; y?: number
}): ReactElement {
  const t = RATING[state]
  const ink = t.ink
  const cy = 4
  const m = t.mark
  let body: ReactElement
  if (m.kind === 'pips') {
    body = (
      <>
        {[0, 1, 2].map((i) => (
          <circle
            key={i} cx={PIP_R + i * PIP_STEP} cy={cy} r={PIP_R}
            fill={i < m.filled ? ink : 'none'} stroke={ink} strokeWidth={1}
          />
        ))}
      </>
    )
  } else if (m.kind === 'dash') {
    body = <line x1={0} y1={cy} x2={PIP_R * 2 + 2} y2={cy} stroke={ink} strokeWidth={2} />
  } else if (m.kind === 'null-circle') {
    body = (
      <>
        <circle cx={PIP_R + 1} cy={cy} r={PIP_R} fill="none" stroke={ink} strokeWidth={1} />
        <line x1={0} y1={cy + PIP_R + 0.5} x2={PIP_R * 2 + 2} y2={cy - PIP_R - 0.5}
              stroke={ink} strokeWidth={1} />
      </>
    )
  } else {
    body = (
      <>
        <circle cx={PIP_R + 1} cy={cy} r={PIP_R} fill="none" stroke={ink} strokeWidth={1} />
        <line x1={0} y1={cy} x2={PIP_R * 2 + 2} y2={cy} stroke={ink} strokeWidth={1} />
      </>
    )
  }
  return <g transform={`translate(${x} ${y})`} data-glyph={m.kind} aria-hidden="true">{body}</g>
}

/** CSS background for a state: its fill, or the hatch that stands in for one. */
function backgroundOf(state: RatingStateId): CSSProperties {
  const t = RATING[state]
  if (t.fill) return { background: t.fill }
  const line = `${t.edge} 0 1px, transparent 1px 5px`
  if (t.pattern === 'hatch') {
    return { backgroundImage: `repeating-linear-gradient(45deg, ${line})` }
  }
  if (t.pattern === 'crosshatch') {
    return {
      backgroundImage:
        `repeating-linear-gradient(45deg, ${line}), repeating-linear-gradient(-45deg, ${line})`,
    }
  }
  return {}
}

export type RatingMarkVariant = 'pill' | 'cell' | 'swatch'

export default function RatingMark({
  state, variant = 'pill', word, title, showWord = true,
}: {
  state: RatingStateId
  variant?: RatingMarkVariant
  /** Overrides the word, e.g. to keep the backend's own spelling. Defaults to the state's label. */
  word?: string
  title?: string
  /** A swatch may omit the word where a neighbouring label carries it. */
  showWord?: boolean
}) {
  const t = RATING[state]
  const label = word ?? t.label
  const sizes: Record<RatingMarkVariant, CSSProperties> = {
    pill: { fontSize: 11, padding: '1px 7px', borderRadius: 999 },
    cell: { fontSize: 12, padding: '3px 10px', borderRadius: 4 },
    swatch: { fontSize: 11, padding: '1px 6px', borderRadius: 3 },
  }
  // A pill is the plain coloured word (ratingTone); the pips and patterns
  // belong to the figures and cells, where there is no room for a word.
  if (variant === 'pill') {
    return (
      <span title={title} data-state={state} data-rating-mark="pill"
        aria-label={showWord ? undefined : label}
        style={{ display: 'inline-flex', alignItems: 'center', fontSize: 11,
                 padding: '1px 8px', ...pillStyle(t.label) }}>
        {showWord && label}
      </span>
    )
  }
  const hatched = t.pattern === 'hatch' || t.pattern === 'crosshatch'
  const wordEl = (
    <span style={hatched ? { background: '#ffffff', padding: '0 3px', borderRadius: 2 } : undefined}>
      {label}
    </span>
  )
  return (
    <span
      title={title}
      data-state={state}
      data-rating-mark={variant}
      aria-label={showWord ? undefined : label}
      style={{
        display: 'inline-flex', alignItems: 'center', gap: 5, fontWeight: 600, whiteSpace: 'nowrap',
        color: t.ink, border: `1px ${t.pattern === 'dotted' ? 'dotted' : 'solid'} ${t.edge}`,
        ...backgroundOf(state), ...sizes[variant],
      }}
    >
      <svg width={glyphWidth(t.mark)} height={8} viewBox={`0 0 ${glyphWidth(t.mark)} 8`}
           aria-hidden="true" focusable="false">
        <RatingGlyph state={state} />
      </svg>
      {showWord && wordEl}
    </span>
  )
}
