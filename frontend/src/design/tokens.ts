/**
 * NV-01 — the colour tokens, in two namespaces that never share a hex.
 *
 * Before this module the same semantic had several definitions: the green
 * `#8cba6e` meant "completed" in a donut, "molecular" on the canvas, "all
 * fields present" in a card and "high" in a rating pill, and a fix applied to
 * one of them left the others as they were. A token layer is the only way a
 * palette claim stays true, which is why the colour literals are counted here
 * rather than tidied away.
 *
 * Two namespaces, deliberately far apart in CIELAB:
 *
 *  - DONUT — the part-to-whole rings of the AOP-Wiki explorer. Unchanged, so
 *    a reader returning to the explorer sees the chart they remember.
 *  - BAR — the ordinal ramp for the release bars and for the OECD status of
 *    an AOP on the canvas. Violet, monotone in luminance, each step at or
 *    above 3:1 against the white panel.
 *
 * The distance between them is the point. A bar and a ring sitting on the
 * same screen say different kinds of thing — a count over time and a share of
 * a whole — and a reader who sees the same green in both reads a connection
 * that is not there.
 *
 * What is NOT in here: the rating ramp (VZ-05) and the alevel/klevel bar
 * series. The second is owner decision OD-01 B — the assessment-level bars
 * keep their donut colours, because those bars and the donut above them are
 * the same categories counted the same way, and separating them would break a
 * correspondence the reader uses.
 *
 * `design/__tests__/tokens.test.ts` asserts every property claimed above.
 */

/** Part-to-whole rings. Unchanged from the explorer's original palette. */
export const DONUT = {
  /** Completed, fully described, fully assessed. */
  done: '#8cba6e',
  /** Partly reported. */
  partial: '#f0cf6a',
  /** Nothing reported. */
  absent: '#eebcaa',
  /** Nothing declared, so nothing could be reported. */
  undeclared: '#c9ccc6',
} as const

/**
 * The ordinal ramp. `neutral` is outside the order: it is the category that
 * states no position ("Not specified"), and giving it a rung would rank an
 * absence. r1 to r4 descend in luminance as the thing they count advances.
 */
export const BAR = {
  neutral: '#7a8087',
  r1: '#9c85ca',
  r2: '#7f67b5',
  r3: '#624c9a',
  r4: '#463575',
} as const

export type DonutToken = keyof typeof DONUT
export type BarToken = keyof typeof BAR

export const DONUT_HEXES = Object.values(DONUT) as string[]
export const BAR_HEXES = Object.values(BAR) as string[]
/** The rungs, weakest first. `neutral` is not one of them. */
export const BAR_RAMP: string[] = [BAR.r1, BAR.r2, BAR.r3, BAR.r4]

/**
 * OECD status to a bar token — NV-02 for the status release bars and NV-06
 * for the canvas, from one definition rather than two that drift.
 *
 * Both spellings of the unspecified category are listed because the data
 * carries both: the release census says "Not Specified" and the AOP nodes say
 * "Not specified", and a lookup that misses returns a colour nobody chose.
 *
 * "ESCA Approved" appears in the release census and in no node, so the canvas
 * never asks for it. It holds r3 anyway, so that the day a node carries it the
 * bars and the canvas already agree.
 */
export const STATUS_BAR: Record<string, string> = {
  'Not specified': BAR.neutral,
  'Not Specified': BAR.neutral,
  'Under Development': BAR.r1,
  'Under Review': BAR.r2,
  'ESCA Approved': BAR.r3,
  'WPHA/WNT Endorsed': BAR.r4,
}

/**
 * The bar colour for a series, by name, with the series' own colour ignored.
 *
 * NV-02: the release JSON carries a `col` per series, which is a second
 * palette shipped as data. A series this map does not know keeps nothing from
 * it and falls back to the neutral, which is visibly wrong rather than
 * quietly wrong.
 */
export function barColour(seriesName: string): string {
  return STATUS_BAR[seriesName] || BAR.neutral
}

/** True when a hex belongs to the bar namespace. */
export function isBarHex(hex: string): boolean {
  return BAR_HEXES.includes(hex.toLowerCase())
}

/** True when a hex belongs to the donut namespace. */
export function isDonutHex(hex: string): boolean {
  return DONUT_HEXES.includes(hex.toLowerCase())
}

/**
 * The separator drawn between two stacked bar segments (NV-02).
 *
 * One device, named once: a 1 px white rule, so two adjacent rungs of a ramp
 * that differ only in luminance still read as two segments.
 */
export const BAR_SEGMENT_SEPARATOR = { colour: '#ffffff', width: 1 } as const

/** The page the bar tokens are measured against. */
export const PAGE_BACKGROUND = '#ffffff'

/**
 * The pathway diagram's edges (NU-07).
 *
 * A third namespace, because this surface answers a different question from
 * both of the others: not how much of something there is, but what kind of
 * claim an arrow makes. It is listed here so the hexes are counted with the
 * rest and measured by the same test.
 *
 * `withinLevel` replaces `#9aa0a6`, which sits at 2.6:1 against the panel and
 * is below the 3:1 floor WCAG 2.2 sets for a non-text graphic. An edge the
 * reader cannot see is not a diagram.
 *
 * Colour here carries the level relation and nothing else. Adjacency is
 * carried by the dash pattern, and the two are deliberately separate: an edge
 * that is dashed because it crosses levels and an edge that is dashed because
 * it is non-adjacent are indistinguishable, and one of those is a claim about
 * evidence.
 */
export const PATHWAY = {
  /** Upstream and downstream sit in the same lane. */
  withinLevel: '#6b7178',
  /** The edge spans lanes. The geometry says so too; this reinforces it. */
  crossesLevels: '#8a6d1b',
} as const

export const PATHWAY_HEXES = Object.values(PATHWAY) as string[]

/** The panel the pathway is drawn on, which its edges are measured against. */
export const PATHWAY_BACKGROUND = '#fcfcfb'
