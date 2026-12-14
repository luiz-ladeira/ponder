/**
 * Colour arithmetic, so a palette claim is a test and not an opinion.
 *
 * Everything here is pure and takes `#rrggbb`. It exists because the three
 * properties the token module promises — a contrast floor against the page, a
 * perceptual distance between two namespaces, and a monotone ramp — are
 * numbers, and a number nobody computes drifts the first time a hex is nudged.
 *
 * The dichromat simulation is Viénot, Brettel & Mollon (1999): the LMS
 * reduction used by most palette checkers. It is one model among several and
 * it is named here rather than left implicit, because a ΔE measured under a
 * different model is a different number.
 */

export type Hex = string

function channels(hex: Hex): [number, number, number] {
  const h = hex.replace('#', '')
  if (!/^[0-9a-fA-F]{6}$/.test(h)) throw new Error(`not a #rrggbb colour: ${hex}`)
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255) as [number, number, number]
}

/** sRGB transfer function, inverted: gamma-encoded channel to linear light. */
function toLinear(c: number): number {
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
}

function linearRgb(hex: Hex): [number, number, number] {
  const [r, g, b] = channels(hex)
  return [toLinear(r), toLinear(g), toLinear(b)]
}

/** WCAG relative luminance. */
export function relativeLuminance(hex: Hex): number {
  const [r, g, b] = linearRgb(hex)
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/** WCAG contrast ratio, 1 to 21. Order of the two arguments does not matter. */
export function contrastRatio(a: Hex, b: Hex): number {
  const la = relativeLuminance(a)
  const lb = relativeLuminance(b)
  const hi = Math.max(la, lb)
  const lo = Math.min(la, lb)
  return (hi + 0.05) / (lo + 0.05)
}

const RGB_TO_XYZ = [
  [0.4124564, 0.3575761, 0.1804375],
  [0.2126729, 0.7151522, 0.0721750],
  [0.0193339, 0.1191920, 0.9503041],
]
const D65: [number, number, number] = [0.95047, 1.0, 1.08883]

function matmul(m: number[][], v: number[]): [number, number, number] {
  return [
    m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
    m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
    m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
  ]
}

/** CIELAB of a linear-light sRGB triple, D65. */
function labOfLinear(rgb: [number, number, number]): [number, number, number] {
  const xyz = matmul(RGB_TO_XYZ, rgb)
  const f = xyz.map((c, i) => {
    const t = c / D65[i]
    return t > (6 / 29) ** 3 ? Math.cbrt(t) : t / (3 * (6 / 29) ** 2) + 4 / 29
  })
  return [116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])]
}

export function lab(hex: Hex): [number, number, number] {
  return labOfLinear(linearRgb(hex))
}

/** CIE76 colour difference. Roughly: below 2.3 is a just-noticeable step. */
export function deltaE76(a: Hex, b: Hex): number {
  const [l1, a1, b1] = lab(a)
  const [l2, a2, b2] = lab(b)
  return Math.hypot(l1 - l2, a1 - a2, b1 - b2)
}

export type Vision = 'normal' | 'protan' | 'deutan' | 'tritan'

const RGB_TO_LMS = [
  [17.8824, 43.5161, 4.11935],
  [3.45565, 27.1554, 3.86714],
  [0.0299566, 0.184309, 1.46709],
]
// Inverse of the above, written out so the module needs no linear algebra.
const LMS_TO_RGB = [
  [0.080944448, -0.130504409, 0.116721066],
  [-0.010248534, 0.054019327, -0.113614708],
  [-0.000365297, -0.004121615, 0.693511405],
]
const REDUCE: Record<Exclude<Vision, 'normal'>, number[][]> = {
  protan: [[0, 2.02344, -2.52581], [0, 1, 0], [0, 0, 1]],
  deutan: [[1, 0, 0], [0.494207, 0, 1.24827], [0, 0, 1]],
  tritan: [[1, 0, 0], [0, 1, 0], [-0.395913, 0.801109, 0]],
}

/** CIELAB of a colour as a dichromat sees it (Viénot et al. 1999). */
export function labUnder(hex: Hex, vision: Vision): [number, number, number] {
  if (vision === 'normal') return lab(hex)
  const scaled = linearRgb(hex).map((c) => c * 255) as [number, number, number]
  const lms = matmul(RGB_TO_LMS, scaled)
  const reduced = matmul(REDUCE[vision], lms)
  const back = matmul(LMS_TO_RGB, reduced).map((c) => Math.min(1, Math.max(0, c / 255)))
  return labOfLinear(back as [number, number, number])
}

/** CIE76 difference between two colours as a given vision type sees them. */
export function deltaE76Under(a: Hex, b: Hex, vision: Vision): number {
  const [l1, a1, b1] = labUnder(a, vision)
  const [l2, a2, b2] = labUnder(b, vision)
  return Math.hypot(l1 - l2, a1 - a2, b1 - b2)
}
