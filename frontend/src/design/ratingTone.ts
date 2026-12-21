/**
 * The one palette for a rating pill.
 *
 * A pill always carries the rating word, so the colour is never the only
 * signal. Not Specified, Not assessed
 * and an abstention share the grey. An overridden pill takes the colour of the
 * new rating and adds the "human override" tag beside it.
 */
import type { CSSProperties } from 'react'

export interface RatingTone { bg: string; fg: string }

const GREY: RatingTone = { bg: '#d9dbde', fg: '#3f464c' }

export const RATING_TONE: Record<string, RatingTone> = {
  High: { bg: '#dcefd0', fg: '#27501a' },
  Moderate: { bg: '#fbe9a6', fg: '#654200' },
  Low: { bg: '#f6cfc6', fg: '#7f2a18' },
  'Not Specified': GREY,
  'Not assessed': GREY,
}

/** The tone for a rating word; any other word is grey. */
export const toneOf = (rating: string | null | undefined): RatingTone =>
  RATING_TONE[rating ?? ''] ?? GREY

/** The pill's own paint: fill and text colour, no outline. */
export function pillStyle(rating: string | null | undefined): CSSProperties {
  const t = toneOf(rating)
  return {
    background: t.bg, color: t.fg,
    borderRadius: 999, fontWeight: 600, whiteSpace: 'nowrap',
  }
}
