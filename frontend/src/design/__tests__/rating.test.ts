/**
 * The rating encoding, as arithmetic. The palette is validated here, not
 * asserted in a comment: every claim in `rating.tokens.json` that a number can
 * check is checked, and the measured separations are printed so a reviewer can
 * read them rather than trust them.
 *
 * "Greyscale" is measured two ways. WCAG relative luminance Y is what the
 * contrast ratio uses; CIE L* is the perceptual lightness a greyscale print or
 * a luminance-only vision reads. A separation is claimed only where L* differs
 * by at least 15 (about the distance between two clearly different greys).
 *
 * What the numbers do NOT show is stated as a test too: the absence line colour
 * and the Moderate edge are nearly the same grey (see "absence is told apart
 * by structure"). That pair is separated by the hollow double line, by width,
 * by pips versus a dash and by the word, never by lightness.
 */
import { describe, expect, it } from 'vitest'
import {
  BAR_HEXES, DONUT_HEXES, PATHWAY_HEXES, RATING, RATING_HEXES, RATING_ORDER, RATING_ORDINAL,
  RATING_PANEL, RATING_GROUND,
} from '../tokens'
import { contrastRatio, deltaE76Under, lab, relativeLuminance, type Vision } from '../colour'
import { edgeStrokes } from '../edgeStrokes'
import { ratingState } from '../ratingState'

const VISIONS: Vision[] = ['normal', 'protan', 'deutan', 'tritan']
const fill = (id: keyof typeof RATING) => RATING[id].fill as string

function minPairDeltaE(hexes: string[]): { min: number; pair: [string, string]; vision: Vision } {
  let best = { min: Infinity, pair: ['', ''] as [string, string], vision: 'normal' as Vision }
  for (const v of VISIONS) {
    for (let i = 0; i < hexes.length; i++) {
      for (let j = i + 1; j < hexes.length; j++) {
        const d = deltaE76Under(hexes[i], hexes[j], v)
        if (d < best.min) best = { min: d, pair: [hexes[i], hexes[j]], vision: v }
      }
    }
  }
  return best
}

describe('the ordinal ramp is monotone in greyscale', () => {
  const o = RATING_ORDINAL
  it('fills descend in luminance High < Moderate < Low', () => {
    const y = o.map((s) => relativeLuminance(fill(s)))
    expect(y[0]).toBeLessThan(y[1])
    expect(y[1]).toBeLessThan(y[2])
  })

  it('edges descend in luminance High < Moderate < Low', () => {
    const y = o.map((s) => relativeLuminance(RATING[s].edge))
    expect(y[0]).toBeLessThan(y[1])
    expect(y[1]).toBeLessThan(y[2])
  })

  it('adjacent fills are at least 15 L* apart, and Low is 15 L* from the paper', () => {
    const L = o.map((s) => lab(fill(s))[0])
    const paper = lab(RATING_GROUND)[0]
    const gaps = [L[1] - L[0], L[2] - L[1], paper - L[2]]
    expect(Math.min(...gaps)).toBeGreaterThanOrEqual(15)
  })

  it('adjacent edge colours are at least 15 L* apart', () => {
    const L = o.map((s) => lab(RATING[s].edge)[0])
    expect(Math.min(L[1] - L[0], L[2] - L[1])).toBeGreaterThanOrEqual(15)
  })

  it('prints the measured separations', () => {
    const rows = o.map((s) => ({
      state: s, fillY: relativeLuminance(fill(s)).toFixed(3), fillL: lab(fill(s))[0].toFixed(1),
      edgeY: relativeLuminance(RATING[s].edge).toFixed(3), edgeL: lab(RATING[s].edge)[0].toFixed(1),
    }))
    const abs = (['no_rating', 'not_assessed'] as const).map((s) => ({
      state: s, edgeY: relativeLuminance(RATING[s].edge).toFixed(3), edgeL: lab(RATING[s].edge)[0].toFixed(1),
    }))
    const fills = minPairDeltaE(o.map(fill))
    const edges = minPairDeltaE(o.map((s) => RATING[s].edge))
    // eslint-disable-next-line no-console
    console.info('RATING MEASURED', JSON.stringify({ rows, abs, minDeltaE_fills: fills, minDeltaE_edges: edges }))
    expect(rows).toHaveLength(3)
  })
})

describe('colour-vision deficiency', () => {
  it('fills (with the paper) stay at least 15 delta-E76 apart under all four visions', () => {
    const r = minPairDeltaE([...RATING_ORDINAL.map(fill), RATING_GROUND])
    expect(r.min).toBeGreaterThanOrEqual(15)
  })

  it('edge colours stay at least 15 delta-E76 apart under all four visions', () => {
    const r = minPairDeltaE(RATING_ORDINAL.map((s) => RATING[s].edge))
    expect(r.min).toBeGreaterThanOrEqual(15)
  })
})

describe('legibility', () => {
  it('ink on fill is at least 4.5:1 for every ordinal state', () => {
    for (const s of RATING_ORDINAL) expect(contrastRatio(RATING[s].ink, fill(s))).toBeGreaterThanOrEqual(4.5)
  })

  it('absence ink and line are at least 4.5:1 on white and on the panel', () => {
    for (const s of ['no_rating', 'not_assessed', 'not_rated_by_policy'] as const) {
      for (const bg of [RATING_GROUND, RATING_PANEL]) {
        expect(contrastRatio(RATING[s].edge, bg)).toBeGreaterThanOrEqual(4.5)
        expect(contrastRatio(RATING[s].ink, bg)).toBeGreaterThanOrEqual(4.5)
      }
    }
  })

  it('every edge colour is at least 3:1 on the panel (WCAG 2.2 non-text floor)', () => {
    for (const s of RATING_ORDER) expect(contrastRatio(RATING[s].edge, RATING_PANEL)).toBeGreaterThanOrEqual(3)
  })

  it('a pale fill is perceivable only through its border, and the border passes 3:1 on white', () => {
    // Moderate and Low fills are under 3:1 on white on their own. That is why
    // RatingMark gives every mark a 1 px border in the state's edge colour.
    expect(contrastRatio(fill('low'), RATING_GROUND)).toBeLessThan(3)
    for (const s of RATING_ORDINAL) expect(contrastRatio(RATING[s].edge, RATING_GROUND)).toBeGreaterThanOrEqual(3)
  })
})

describe('redundant encoding: colour is never the only channel', () => {
  it('the three ordinal states have distinct widths, descending, and distinct pip counts', () => {
    const w = RATING_ORDINAL.map((s) => RATING[s].edgeWidth)
    expect(w[0]).toBeGreaterThan(w[1])
    expect(w[1]).toBeGreaterThan(w[2])
    const pips = RATING_ORDINAL.map((s) => (RATING[s].mark as { filled: number }).filled)
    expect(pips).toEqual([3, 2, 1])
  })

  it('every state has a unique mark', () => {
    const marks = RATING_ORDER.map((s) => JSON.stringify(RATING[s].mark))
    expect(new Set(marks).size).toBe(RATING_ORDER.length)
  })

  it('the three absence states have three different patterns, none of them solid', () => {
    const p = (['no_rating', 'not_assessed', 'not_rated_by_policy'] as const).map((s) => RATING[s].pattern)
    expect(new Set(p).size).toBe(3)
    expect(p).not.toContain('solid')
  })

  it('absence is off the ramp: no order, no fill', () => {
    for (const s of ['no_rating', 'not_assessed', 'not_rated_by_policy'] as const) {
      expect(RATING[s].order).toBeNull()
      expect(RATING[s].fill).toBeNull()
    }
    for (const s of RATING_ORDINAL) expect(RATING[s].order).not.toBeNull()
  })

  it('absence is told apart from the ramp by structure, because it is NOT separable by lightness', () => {
    // Stated plainly instead of hidden: the absence line grey and the Moderate
    // edge are within a few L* of each other. If this ever starts failing
    // because the greys moved apart, good; delete the caveat.
    const gap = Math.abs(lab(RATING.no_rating.edge)[0] - lab(RATING.moderate.edge)[0])
    expect(gap).toBeLessThan(5)
    const none = edgeStrokes('no_rating')
    const mod = edgeStrokes('moderate')
    expect(none.layers.map((l) => l.role)).toContain('hollow')
    expect(mod.layers.map((l) => l.role)).not.toContain('hollow')
    expect(none.markerKind).toBe('open')
    expect(mod.markerKind).toBe('filled')
  })
})

describe('the rating namespace shares no hex with the others', () => {
  it('is disjoint from BAR, DONUT and PATHWAY', () => {
    const others = [...BAR_HEXES, ...DONUT_HEXES, ...PATHWAY_HEXES]
    expect(RATING_HEXES.filter((h) => others.includes(h))).toEqual([])
  })
})

describe('ratingState', () => {
  it('maps the three ranks and keeps Not Specified off them', () => {
    expect(ratingState('High')).toBe('high')
    expect(ratingState('Moderate')).toBe('moderate')
    expect(ratingState('Low')).toBe('low')
    expect(ratingState('Not Specified')).toBe('no_rating')
  })

  it('reads a failed call, or an unassessed row, as not assessed', () => {
    expect(ratingState('Not Specified', 'call_failed')).toBe('not_assessed')
    expect(ratingState('Not Specified', undefined, false)).toBe('not_assessed')
    expect(ratingState('Not Specified', 'no_evidence')).toBe('no_rating')
    expect(ratingState('Not Specified', 'model_abstained')).toBe('no_rating')
    expect(ratingState(null)).toBe('not_assessed')
    expect(ratingState(undefined)).toBe('not_assessed')
  })

  it('never lands an unknown word on a rung', () => {
    expect(RATING_ORDINAL).not.toContain(ratingState('Very High'))
    expect(ratingState('high')).toBe('no_rating')
  })
})
