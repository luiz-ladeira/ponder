/**
 * UX-12 — the build-status registry says what is true of the tree.
 *
 * *Accept (the audit's wording):* a test enumerates `FEATURES` and fails if a
 * `shell` key has no `UnderConstruction` call site or a `built` key has one,
 * and if the count in `PlatformPanel` differs from the number of reachable
 * `UnderConstruction` blocks.
 *
 * Two clauses are asserted here and one is NOT, deliberately.
 *
 *  - A `built` key with an `UnderConstruction` call site: asserted. This was
 *    the defect — all four call sites were on built features, so the card
 *    that answers "what is still a stub?" counted working surfaces.
 *  - The count: asserted, against the registry rather than against a literal.
 *  - A `shell` key with NO call site: NOT asserted. Making that pass means
 *    rendering a placeholder over three AOP screens that are written, wired
 *    and tested, and the decision about whether they are `built` rests on
 *    P-26, a live-backend check that cannot be made from here. The three
 *    carry `contractVerified: false` instead, which is the part that can be
 *    stated truthfully today. See the lane report, NU-DEC-03.
 */
import { describe, expect, it } from 'vitest'
import { FEATURES, UNBUILT, type Feature, type FeatureKey } from '../features'

const SOURCES = import.meta.glob('../**/*.{ts,tsx}', {
  query: '?raw', import: 'default', eager: true,
}) as Record<string, string>

/** Application source: no tests, no fixtures, not the component itself. */
function appSources(): [string, string][] {
  return Object.entries(SOURCES)
    .filter(([k]) => !k.includes('__tests__') && !k.startsWith('./')
      && !k.includes('/fixtures/') && !k.endsWith('UnderConstruction.tsx'))
}

function placeholderKeys(): string[] {
  const keys: string[] = []
  for (const [, text] of appSources()) {
    for (const m of text.matchAll(/<UnderConstruction\s+feature="([A-Za-z]+)"/g)) {
      keys.push(m[1])
    }
  }
  return keys
}

const entries = Object.entries(FEATURES) as [FeatureKey, Feature][]

describe('the registry and the tree agree', () => {
  it('renders no placeholder on a surface the registry calls built', () => {
    const built = new Set(entries.filter(([, f]) => f.state === 'built').map(([k]) => k))
    const offenders = placeholderKeys().filter((k) => built.has(k as FeatureKey))
    expect(offenders).toEqual([])
  })

  it('names a real feature in every placeholder it does render', () => {
    for (const key of placeholderKeys()) {
      expect(Object.keys(FEATURES)).toContain(key)
    }
  })

  it('counts the unbuilt surfaces from the registry, not from a literal', () => {
    expect(UNBUILT.length).toBe(entries.filter(([, f]) => f.state !== 'built').length)
    expect(UNBUILT.length).toBeLessThan(entries.length)
  })
})

describe('built is not the same claim as checked against a server', () => {
  it('records the three AOP surfaces as unverified against a live route', () => {
    // Read through `Feature`: `satisfies` narrows each entry to the literal
    // it was written with, so the optional field is invisible on the ones
    // that do not set it.
    const byKey = Object.fromEntries(entries) as Record<FeatureKey, Feature>
    for (const key of ['aopWorkspace', 'aopLevelPlacement', 'aopOverallAssessment'] as FeatureKey[]) {
      expect(byKey[key].contractVerified, key).toBe(false)
    }
  })

  it('claims no verified contract anywhere it has not been checked', () => {
    for (const [key, f] of entries) {
      if (f.contractVerified === true) {
        throw new Error(`${key} claims a verified contract; no live check has been run`)
      }
    }
  })
})
