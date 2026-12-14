/**
 * NV-01's acceptance criterion, as arithmetic.
 *
 * *Done when:* no hex is shared between the two namespaces; the minimum ΔE76
 * between a bar token and a donut token is at least 15, including under
 * protan, deutan and tritan simulation; every bar token has at least 3:1
 * contrast on white; r1 to r4 decrease in luminance.
 *
 * Each clause is one test, so a failure names the property that broke.
 */
import { describe, expect, it } from 'vitest'
import {
  BAR, BAR_HEXES, BAR_RAMP, DONUT_HEXES, PAGE_BACKGROUND, PATHWAY, PATHWAY_BACKGROUND,
  STATUS_BAR, barColour,
} from '../tokens'
import {
  contrastRatio, deltaE76, deltaE76Under, relativeLuminance, type Vision,
} from '../colour'

describe('the two namespaces are disjoint', () => {
  it('shares no hex', () => {
    const shared = BAR_HEXES.filter((h) => DONUT_HEXES.includes(h))
    expect(shared).toEqual([])
  })

  it('defines each colour once inside its own namespace', () => {
    expect(new Set(BAR_HEXES).size).toBe(BAR_HEXES.length)
    expect(new Set(DONUT_HEXES).size).toBe(DONUT_HEXES.length)
  })
})

describe('the namespaces stay apart perceptually', () => {
  const visions: Vision[] = ['normal', 'protan', 'deutan', 'tritan']

  it.each(visions)('keeps ΔE76 ≥ 15 under %s vision', (vision) => {
    let worst = Infinity
    let pair = ''
    for (const b of BAR_HEXES) {
      for (const d of DONUT_HEXES) {
        const dist = deltaE76Under(b, d, vision)
        if (dist < worst) { worst = dist; pair = `${b} vs ${d}` }
      }
    }
    expect(worst, `closest pair under ${vision}: ${pair}`).toBeGreaterThanOrEqual(15)
  })

  it('agrees with the unsimulated distance for normal vision', () => {
    expect(deltaE76Under(BAR.r1, '#8cba6e', 'normal'))
      .toBeCloseTo(deltaE76(BAR.r1, '#8cba6e'), 6)
  })
})

describe('the bar tokens are legible on the panel', () => {
  it.each(Object.entries(BAR))('%s reaches 3:1 on white', (_name, hex) => {
    expect(contrastRatio(hex, PAGE_BACKGROUND)).toBeGreaterThanOrEqual(3)
  })
})

describe('the ramp is monotone', () => {
  it('descends in luminance from r1 to r4', () => {
    const ls = BAR_RAMP.map(relativeLuminance)
    for (let i = 1; i < ls.length; i++) expect(ls[i]).toBeLessThan(ls[i - 1])
  })

  it('keeps the neutral outside the ramp', () => {
    expect(BAR_RAMP).not.toContain(BAR.neutral)
  })
})

describe('the pathway edges (NU-07)', () => {
  it.each(Object.entries(PATHWAY))('%s clears 3:1 on the pathway panel', (_name, hex) => {
    expect(contrastRatio(hex, PATHWAY_BACKGROUND)).toBeGreaterThanOrEqual(3)
  })

  it('leaves behind the grey that did not', () => {
    // The literal this namespace replaces, kept here as the measurement that
    // justifies replacing it rather than as a preference.
    expect(contrastRatio('#9aa0a6', PATHWAY_BACKGROUND)).toBeLessThan(3)
  })

  it('keeps the two edge kinds apart under every vision type', () => {
    for (const vision of ['normal', 'protan', 'deutan', 'tritan'] as Vision[]) {
      expect(deltaE76Under(PATHWAY.withinLevel, PATHWAY.crossesLevels, vision))
        .toBeGreaterThanOrEqual(15)
    }
  })
})

describe('status lookup', () => {
  it('gives every status in the release census a bar token', () => {
    for (const name of ['Not Specified', 'Under Development', 'Under Review',
      'ESCA Approved', 'WPHA/WNT Endorsed']) {
      expect(BAR_HEXES).toContain(barColour(name))
    }
  })

  it('answers both spellings of the unspecified category with the neutral', () => {
    expect(barColour('Not specified')).toBe(BAR.neutral)
    expect(barColour('Not Specified')).toBe(BAR.neutral)
  })

  it('orders the statuses by how far the AOP has got', () => {
    const order = ['Under Development', 'Under Review', 'ESCA Approved', 'WPHA/WNT Endorsed']
    const ls = order.map((s) => relativeLuminance(STATUS_BAR[s]))
    for (let i = 1; i < ls.length; i++) expect(ls[i]).toBeLessThan(ls[i - 1])
  })

  it('takes a name it does not know to the neutral rather than to a rung', () => {
    expect(barColour('Something nobody declared')).toBe(BAR.neutral)
  })
})
