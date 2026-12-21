/**
 * The stratified-pathway arithmetic, kept out of the component so it can be
 * tested without a DOM: which lane a key event sits in, which cell of the lane
 * grid it occupies, which lanes are drawn, what a drag or a keyboard move
 * produces, and how far a KER reaches across the ladder.
 *
 * `level_span` and `crosses_levels` arrive on every KER link from the backend,
 * but a placement the reader has just made has not reached the backend yet.
 * So the span is recomputed here from the current placement whenever both
 * endpoints have a level, and the backend's own value is used only where one
 * of them does not — otherwise a dragged key event would keep showing the span
 * it had before the drag.
 */
import {
  BIOLOGICAL_LEVELS, type AopKerLink, type AopKeyEvent, type BiologicalLevel,
} from './types'

/** Position on the ladder, or -1 when the key event has no level. */
export function laneIndex(level: BiologicalLevel | null | undefined): number {
  if (!level) return -1
  return (BIOLOGICAL_LEVELS as readonly string[]).indexOf(level)
}

export interface Lane {
  level: BiologicalLevel
  /** Index on the full ladder, not in the rendered list. */
  index: number
  events: AopKeyEvent[]
}

/**
 * The lanes to draw, in ladder order.
 *
 * Empty lanes collapse by default — an AOP from Molecular to Individual would
 * otherwise draw five empty bands for Population through Biosphere. They are
 * still returned when `collapseEmpty` is false, which is what the keyboard and
 * drag targets use: a reader must be able to move a key event INTO a lane that
 * is currently empty.
 */
export function buildLanes(
  keyEvents: AopKeyEvent[], { collapseEmpty = true }: { collapseEmpty?: boolean } = {},
): Lane[] {
  const lanes: Lane[] = BIOLOGICAL_LEVELS.map((level, index) => ({
    level, index, events: [] as AopKeyEvent[],
  }))
  for (const ke of keyEvents) {
    const i = laneIndex(ke.level)
    if (i >= 0) lanes[i].events.push(ke)
  }
  for (const lane of lanes) {
    lane.events.sort((a, b) => a.order_index - b.order_index)
  }
  return collapseEmpty ? lanes.filter((l) => l.events.length > 0) : lanes
}

/** Key events the AOP carries with no level at all, which belong on no lane. */
export function unplacedEvents(keyEvents: AopKeyEvent[]): AopKeyEvent[] {
  return keyEvents
    .filter((ke) => laneIndex(ke.level) < 0)
    .sort((a, b) => a.order_index - b.order_index)
}

/* ───────────────────────── the grid inside a lane ─────────────────────────
 *
 * A lane is a transparent grid of fixed-size cells and a key event sits in one
 * of them. A card the reader has placed has `grid_col` and `grid_row`; a card
 * with neither flows into the first free cell in `order_index` order, so an AOP
 * nobody has arranged still draws in a sensible order. Two cards never share a
 * cell: the later one drops to the next free row.
 */

export const GRID = {
  /** Size of one cell: the card plus the space an edge needs between two cards. */
  cellW: 232,
  cellH: 156,
  /** Size of a card. Fixed, so the on-screen drawing and the exported SVG agree. */
  cardW: 208,
  cardH: 128,
  /** Columns an unarranged lane flows into before it starts a new row. */
  autoCols: 4,
} as const

export interface Cell { col: number; row: number }

const cellKey = (c: Cell) => `${c.col},${c.row}`
const hasCell = (ke: AopKeyEvent) => ke.grid_col != null && ke.grid_row != null

/** The cell every key event occupies, from its stored position or by flowing. */
export function gridCells(keyEvents: AopKeyEvent[]): Record<string, Cell> {
  const byLane = new Map<string, AopKeyEvent[]>()
  for (const ke of [...keyEvents].sort((a, b) => a.order_index - b.order_index)) {
    const key = ke.level ?? ''
    byLane.set(key, [...(byLane.get(key) ?? []), ke])
  }
  const out: Record<string, Cell> = {}
  byLane.forEach((list) => {
    const taken = new Set<string>()
    for (const ke of list.filter(hasCell)) {
      const cell = { col: Math.max(0, ke.grid_col!), row: Math.max(0, ke.grid_row!) }
      while (taken.has(cellKey(cell))) cell.row += 1
      taken.add(cellKey(cell))
      out[ke.id] = cell
    }
    let i = 0
    for (const ke of list.filter((k) => !hasCell(k))) {
      let cell = { col: i % GRID.autoCols, row: Math.floor(i / GRID.autoCols) }
      while (taken.has(cellKey(cell))) {
        i += 1
        cell = { col: i % GRID.autoCols, row: Math.floor(i / GRID.autoCols) }
      }
      taken.add(cellKey(cell))
      out[ke.id] = cell
      i += 1
    }
  })
  return out
}

/** The wanted cell, or the first free one below it, in a lane without `ignoreId`. */
export function freeCell(
  keyEvents: AopKeyEvent[], level: BiologicalLevel | null, want: Cell, ignoreId: string,
): Cell {
  const others = keyEvents.filter((k) => k.id !== ignoreId && (k.level ?? null) === level)
  const taken = new Set(Object.values(gridCells(others)).map(cellKey))
  const cell = { col: Math.max(0, want.col), row: Math.max(0, want.row) }
  while (taken.has(cellKey(cell))) cell.row += 1
  return cell
}

/** The cell under a point, measured from the top-left of the lane's grid. */
export function cellAt(x: number, y: number): Cell {
  return {
    col: Math.max(0, Math.floor(x / GRID.cellW)),
    row: Math.max(0, Math.floor(y / GRID.cellH)),
  }
}

/** Columns every lane draws: enough for the furthest card, plus one to move into. */
export function gridColumns(cells: Record<string, Cell>): number {
  const furthest = Math.max(-1, ...Object.values(cells).map((c) => c.col))
  return Math.max(GRID.autoCols, furthest + 2)
}

/** A key event with its position set; a level change makes the level the reader's. */
export function withCell(
  keyEvents: AopKeyEvent[], keId: string, level: BiologicalLevel, cell: Cell,
): AopKeyEvent[] {
  return keyEvents.map((ke) => {
    if (ke.id !== keId) return ke
    const moved = ke.level !== level
    return {
      ...ke, level, grid_col: cell.col, grid_row: cell.row,
      level_origin: moved ? ('user' as const) : ke.level_origin,
    }
  })
}

/** The body of `PUT /aop/{id}/layout` for every key event on the named levels. */
export function layoutPayload(
  keyEvents: AopKeyEvent[], levels: Array<BiologicalLevel | null>,
): Array<{ ke_id: string; col: number; row: number }> {
  const cells = gridCells(keyEvents)
  return keyEvents
    .filter((ke) => levels.includes(ke.level ?? null))
    .sort((a, b) => a.order_index - b.order_index)
    .map((ke) => ({ ke_id: ke.id, col: cells[ke.id].col, row: cells[ke.id].row }))
}

/** The cell one arrow key away, never left of the first column or above the first row. */
export function stepCell(cell: Cell, key: 'ArrowLeft' | 'ArrowRight' | 'ArrowUp' | 'ArrowDown'): Cell {
  const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[key]
  return { col: Math.max(0, cell.col + d[0]), row: Math.max(0, cell.row + d[1]) }
}

export interface KerGeometry {
  upstreamLevel: BiologicalLevel | null
  downstreamLevel: BiologicalLevel | null
  /** True when the two endpoints sit on different lanes. */
  crossesLevels: boolean
  /** Lanes crossed, 0 within one lane; null when a level is missing. */
  levelSpan: number | null
}

/** Where a KER reaches, from the placement currently on screen. */
export function kerGeometry(link: AopKerLink, keyEvents: AopKeyEvent[]): KerGeometry {
  const byId = new Map(keyEvents.map((ke) => [ke.id, ke]))
  const up = byId.get(link.upstream_ke_id)?.level ?? null
  const down = byId.get(link.downstream_ke_id)?.level ?? null
  const ui = laneIndex(up)
  const di = laneIndex(down)
  if (ui < 0 || di < 0) {
    // One endpoint is unplaced, so the span cannot be derived here. The stored
    // value is used only when it asserts something — a stored 0 beside a
    // missing level is indistinguishable from "never computed", and rendering
    // it would say "within one level", which is a claim nobody made.
    const span = link.level_span > 0 ? link.level_span : null
    return {
      upstreamLevel: up, downstreamLevel: down,
      crossesLevels: !!link.crosses_levels,
      levelSpan: span,
    }
  }
  const span = Math.abs(di - ui)
  return {
    upstreamLevel: up, downstreamLevel: down,
    crossesLevels: span > 0, levelSpan: span,
  }
}

/**
 * The key events with one of them moved, marked as a user placement.
 *
 * `level_origin` becomes 'user' here and nothing else may set it back: a
 * placement the reader made must never be silently replaced by an inference.
 * Returns the same array when the move is refused (unknown id, or the level it
 * already has) so a caller can tell nothing happened.
 */
export function withPlacement(
  keyEvents: AopKeyEvent[], keId: string, level: BiologicalLevel,
): AopKeyEvent[] {
  const target = keyEvents.find((ke) => ke.id === keId)
  if (!target || target.level === level) return keyEvents
  if (laneIndex(level) < 0) return keyEvents
  return keyEvents.map((ke) => (
    ke.id === keId ? { ...ke, level, level_origin: 'user' as const } : ke
  ))
}

export interface LevelPlacement { ke_id: string; level: BiologicalLevel }

/**
 * The body of `PUT /aop/{id}/levels`.
 *
 * Only the placements the reader owns are sent. An AOP-Wiki lookup is not
 * ours to re-assert, and an inference is the backend's to revise; posting
 * either back would turn every level in the AOP into a user placement the
 * first time one key event was dragged.
 */
export function levelsPayload(keyEvents: AopKeyEvent[]): { placements: LevelPlacement[] } {
  const placements = keyEvents
    .filter((ke): ke is AopKeyEvent & { level: BiologicalLevel } =>
      ke.level_origin === 'user' && laneIndex(ke.level) >= 0)
    .sort((a, b) => a.order_index - b.order_index)
    .map((ke) => ({ ke_id: ke.id, level: ke.level }))
  return { placements }
}

/**
 * The lane a keyboard move lands on — the WCAG 2.2 equivalent of the drag.
 *
 * Steps over the FULL ladder, not the drawn lanes, so a key event can be moved
 * into a level that is currently empty; stops at both ends rather than
 * wrapping, because wrapping from Biosphere to Molecular is never what someone
 * holding an arrow key meant.
 */
export function stepLevel(
  level: BiologicalLevel | null, direction: 'up' | 'down',
): BiologicalLevel | null {
  const i = laneIndex(level)
  if (i < 0) return direction === 'down' ? BIOLOGICAL_LEVELS[0] : null
  const next = direction === 'up' ? i - 1 : i + 1
  if (next < 0 || next >= BIOLOGICAL_LEVELS.length) return null
  return BIOLOGICAL_LEVELS[next]
}

/** What a screen reader is told after a move, named rather than described. */
export function placementAnnouncement(ke: AopKeyEvent): string {
  return `${ke.short_name || ke.title} moved to ${ke.level} — your placement, not an AOP-Wiki level.`
}

/* ─────────────────────── how much room a lane needs ───────────────────────
 *
 * The lanes exist so the relationships between them can be read. Packing them
 * to a fixed 52px defeats that: a relationship that skips three lanes has its
 * curve and its label squeezed into the same strip as the one that steps to
 * the next lane, and a lane holding four cards pushes its own within-level
 * edges into a flat bundle under the card row.
 *
 * So a lane is given room in proportion to what passes through it, computed
 * here from the pathway rather than measured from the DOM, because the room
 * has to exist before the cards are laid out in it:
 *
 *   headroom  — above the cards. A within-level relationship arcs over its two
 *               cards; without headroom the arc is drawn into the lane above.
 *   content   — the grid rows, down to the lowest card in the lane.
 *   corridor  — below the cards, sized by the number of relationships crossing
 *               the boundary beneath this lane. Each one needs its own curve
 *               and its own label plate; three sharing 12px is the bundle the
 *               owner reported on AOP 17.
 *
 * Everything is a floor, not a fixed height: a long title still grows its lane.
 */

export const LANE_GEOMETRY = {
  /** A lane holding nothing, drawn only as a drop target during a drag. */
  emptyLaneHeight: 34,
  /** One row of the lane grid: the height of a cell. */
  cardRowHeight: GRID.cellH,
  /** Always-present breathing room above the cards. */
  baseHeadroom: 12,
  /** Added when a relationship arcs over cards inside this lane. */
  withinLevelHeadroom: 28,
  /** The corridor below a lane nothing crosses: the gap between two lanes. */
  baseCorridor: 28,
  /** The corridor one crossing relationship needs: its curve and its label. */
  corridorForOneEdge: 40,
  /** Each further relationship crossing the same boundary. */
  corridorPerExtraEdge: 17,
  /** Above this the lanes stop growing and the reader scrolls instead. */
  corridorMax: 130,
} as const

export interface LaneLayout extends Lane {
  /** Relationships crossing the boundary immediately below this lane. */
  crossingBelow: number
  /** Relationships with both endpoints inside this lane. */
  withinLevel: number
  headroom: number
  /** Grid rows the lane draws: the lowest card's row plus one; 0 for an empty lane. */
  rows: number
  contentHeight: number
  corridor: number
  /** The floor for the whole lane: headroom + content + corridor. */
  minHeight: number
}

/** Ladder indices of a link's endpoints, or null when either is unplaced. */
function linkSpanIndices(
  link: AopKerLink, byId: Map<string, AopKeyEvent>,
): [number, number] | null {
  const ui = laneIndex(byId.get(link.upstream_ke_id)?.level)
  const di = laneIndex(byId.get(link.downstream_ke_id)?.level)
  if (ui < 0 || di < 0) return null
  return ui <= di ? [ui, di] : [di, ui]
}

/**
 * The lanes to draw, each with the room its traffic needs.
 *
 * Empty-lane collapse is unchanged and still the default; `collapseEmpty:
 * false` still returns the whole ladder so a key event can be dropped into a
 * level nothing occupies.
 *
 * The boundary "below" a drawn lane is the whole stretch of ladder between it
 * and the next drawn lane, so collapsing empty levels does not lose the edges
 * that pass through them.
 */
export function laneLayout(
  keyEvents: AopKeyEvent[],
  kerLinks: AopKerLink[],
  { collapseEmpty = true }: { collapseEmpty?: boolean } = {},
): LaneLayout[] {
  const lanes = buildLanes(keyEvents, { collapseEmpty })
  const byId = new Map(keyEvents.map((ke) => [ke.id, ke]))
  const cells = gridCells(keyEvents)
  const spans = kerLinks
    .map((l) => linkSpanIndices(l, byId))
    .filter((s): s is [number, number] => s !== null)
  const g = LANE_GEOMETRY

  return lanes.map((lane, i) => {
    const next = lanes[i + 1]
    // Everything from this lane down to the next drawn one. For the last lane
    // there is nothing below, so nothing crosses it.
    const boundary = next ? next.index : null
    const crossingBelow = boundary === null ? 0
      : spans.filter(([lo, hi]) => lo <= lane.index && hi >= boundary).length
    const withinLevel = spans.filter(([lo, hi]) => lo === lane.index && hi === lane.index).length

    const headroom = g.baseHeadroom + (withinLevel > 0 ? g.withinLevelHeadroom : 0)
    // As many rows as the lowest card needs, so a card moved down grows the lane.
    const rows = lane.events.length === 0
      ? 0 : Math.max(...lane.events.map((e) => cells[e.id].row)) + 1
    const contentHeight = rows === 0 ? g.emptyLaneHeight : rows * g.cardRowHeight
    const corridor = crossingBelow === 0 ? g.baseCorridor : Math.min(
      g.corridorMax,
      g.corridorForOneEdge + g.corridorPerExtraEdge * (crossingBelow - 1),
    )

    return {
      ...lane,
      crossingBelow,
      withinLevel,
      headroom,
      rows,
      contentHeight,
      corridor,
      minHeight: headroom + contentHeight + corridor,
    }
  })
}

/**
 * The vertical room a relationship crossing out of lane `i` actually gets:
 * the corridor under it plus the headroom of the lane it lands in.
 *
 * Separated out because it is the number that matters for legibility and the
 * one the layout is judged on, and it is not any single lane's property.
 */
export function edgeClearance(lanes: LaneLayout[], i: number): number {
  const here = lanes[i]
  const next = lanes[i + 1]
  if (!here || !next) return 0
  return here.corridor + next.headroom
}

/* ───────────────────────── where an edge is drawn ─────────────────────────
 *
 * The edges used to run card-centre to card-centre as one bezier, which put
 * an edge straight through every card between its two ends (KER 31 dropped
 * through two Cellular cards), landed three edges on one point, and crushed a
 * within-lane edge into the 8px gap between two neighbours (KER 302 simply was
 * not there). A curve cannot be asked to avoid cards it does not know about,
 * so the edges are routed: an orthogonal path on a coarse grid in which every
 * card is an obstacle, found per edge with a penalty for bending and a larger
 * one for lying on a track another edge already uses. The corridors and the
 * headroom that `laneLayout` reserves are exactly the free channels this
 * router finds; it measures nothing the layout did not already make room for.
 *
 * Direction follows the flow. An edge that runs down leaves the bottom of its
 * source and enters the top of its target; one that runs UP leaves the top and
 * enters the bottom, so the arrowhead always points the way the edge goes.
 * Two cards in the same row are joined over their tops, into the headroom.
 * Each card side hands its edges separate ports, so no two edges share a
 * landing point.
 */

export interface Rect { left: number; right: number; top: number; bottom: number }
export interface RouteRequest { id: string; from: string; to: string }
export type Side = 'top' | 'bottom'
export type Point = [number, number]

export interface EdgeRoute {
  id: string
  /** From the source card's edge to the target card's edge, corners only. */
  points: Point[]
  exit: Side
  entry: Side
  /** False when no clear path existed and a straight run was drawn instead. */
  routed: boolean
}

export const ROUTE_GRID = {
  /** Track pitch. Two parallel edges are never closer than this. */
  step: 6,
  /** Clearance kept between a track and a card. */
  clearance: 4,
  /** The straight run left before the first bend, and into the arrowhead. */
  stubOut: 6,
  stubIn: 12,
  /** Cells of free space kept beyond the measured box on every side. */
  margin: 3,
  /** Above this many cells the grid is not built and edges are drawn straight. */
  maxCells: 320000,
} as const

const DIRS: Point[] = [[0, -1], [1, 0], [0, 1], [-1, 0]] // up, right, down, left

class MinHeap {
  private f: number[] = []
  private v: number[] = []
  get size() { return this.f.length }
  push(f: number, v: number) {
    const F = this.f, V = this.v
    let i = F.length
    F.push(f); V.push(v)
    while (i > 0) {
      const p = (i - 1) >> 1
      if (F[p] <= F[i]) break
      ;[F[p], F[i]] = [F[i], F[p]]; [V[p], V[i]] = [V[i], V[p]]
      i = p
    }
  }
  pop(): number {
    const F = this.f, V = this.v
    const top = V[0]
    const lf = F.pop()!, lv = V.pop()!
    if (F.length > 0) {
      F[0] = lf; V[0] = lv
      let i = 0
      for (;;) {
        const l = 2 * i + 1, r = l + 1
        let m = i
        if (l < F.length && F[l] < F[m]) m = l
        if (r < F.length && F[r] < F[m]) m = r
        if (m === i) break
        ;[F[m], F[i]] = [F[i], F[m]]; [V[m], V[i]] = [V[i], V[m]]
        i = m
      }
    }
    return top
  }
}

/** Drop interior points that lie on a straight run. */
function simplify(pts: Point[]): Point[] {
  const out: Point[] = []
  for (const p of pts) {
    const n = out.length
    if (n > 0 && out[n - 1][0] === p[0] && out[n - 1][1] === p[1]) continue
    if (n > 1) {
      const a = out[n - 2], b = out[n - 1]
      if ((a[0] === b[0] && b[0] === p[0]) || (a[1] === b[1] && b[1] === p[1])) out[n - 1] = p
      else out.push(p)
    } else out.push(p)
  }
  return out
}

/**
 * Route every relationship between the cards it joins.
 *
 * `cards` are rectangles in the same coordinate space as `bounds`. Requests
 * whose cards are not both measured are skipped. `gutter` is the width of the
 * lane-label column, which tracks avoid crossing because it holds text.
 */
export function routeEdges(
  cards: Record<string, Rect>,
  requests: RouteRequest[],
  bounds: { w: number; h: number },
  { gutter = 0 }: { gutter?: number } = {},
): EdgeRoute[] {
  const G = ROUTE_GRID
  const S = G.step, M = G.margin
  const usable = requests.filter((r) => cards[r.from] && cards[r.to])
  if (usable.length === 0) return []

  // --- which side each end of each edge uses, from the flow ---------------
  const plans = usable.map((req) => {
    const a = cards[req.from], b = cards[req.to]
    const dy = (b.top + b.bottom) / 2 - (a.top + a.bottom) / 2
    const half = Math.max(1, Math.min(a.bottom - a.top, b.bottom - b.top) / 2)
    const sameRow = Math.abs(dy) < half
    // Down: out of the bottom, into the top. Up: out of the top, into the
    // bottom. Same row: over the tops. The arrowhead always points the way
    // the edge goes.
    const exit: Side = !sameRow && dy > 0 ? 'bottom' : 'top'
    const entry: Side = !sameRow && dy < 0 ? 'bottom' : 'top'
    return { req, exit, entry }
  })

  // --- ports: each card side shares its width out among its edges ----------
  const groups = new Map<string, { plan: number; end: 'out' | 'in'; other: number }[]>()
  plans.forEach((p, i) => {
    const a = cards[p.req.from], b = cards[p.req.to]
    const add = (key: string, end: 'out' | 'in', other: number) => {
      const list = groups.get(key) ?? []
      list.push({ plan: i, end, other })
      groups.set(key, list)
    }
    add(`${p.req.from}|${p.exit}`, 'out', (b.left + b.right) / 2)
    add(`${p.req.to}|${p.entry}`, 'in', (a.left + a.right) / 2)
  })
  const port = new Map<string, number>() // `${plan}|out` / `${plan}|in`
  groups.forEach((list, key) => {
    const r = cards[key.split('|')[0]]
    const inset = Math.min(10, (r.right - r.left) / 4)
    const lo = r.left + inset, hi = r.right - inset
    list.sort((p, q) => p.other - q.other || p.plan - q.plan)
    let last = -Infinity
    list.forEach((e, k) => {
      let x = list.length === 1 ? (r.left + r.right) / 2 : lo + ((hi - lo) * (k + 0.5)) / list.length
      const snapped = Math.round(x / S) * S
      if (snapped >= lo && snapped <= hi) x = snapped
      if (x - last < S && last > -Infinity) x = Math.min(hi, last + S)
      last = x
      port.set(`${e.plan}|${e.end}`, x)
    })
  })

  const straight = (i: number): EdgeRoute => {
    const p = plans[i], a = cards[p.req.from], b = cards[p.req.to]
    const xo = port.get(`${i}|out`)!, xi = port.get(`${i}|in`)!
    const yo = p.exit === 'bottom' ? a.bottom : a.top
    const yi = p.entry === 'bottom' ? b.bottom : b.top
    return { id: p.req.id, points: simplify([[xo, yo], [xi, yi]]), exit: p.exit, entry: p.entry, routed: false }
  }

  const W = Math.ceil(bounds.w / S) + 1 + 2 * M
  const Hh = Math.ceil(bounds.h / S) + 1 + 2 * M
  if (!(bounds.w > 0 && bounds.h > 0) || W * Hh > G.maxCells) return plans.map((_, i) => straight(i))
  const px = (i: number) => (i - M) * S
  const py = (j: number) => (j - M) * S
  const ix = (x: number) => Math.round(x / S) + M
  const jy = (y: number) => Math.round(y / S) + M

  const blockFor = (pad: number) => {
    const blocked = new Uint8Array(W * Hh)
    for (const id of Object.keys(cards)) {
      const r = cards[id]
      for (let j = Math.max(0, jy(r.top - pad) - 1); j <= Math.min(Hh - 1, jy(r.bottom + pad) + 1); j++) {
        const y = py(j)
        if (!(y > r.top - pad && y < r.bottom + pad)) continue
        for (let i = Math.max(0, ix(r.left - pad) - 1); i <= Math.min(W - 1, ix(r.right + pad) + 1); i++) {
          const x = px(i)
          if (x > r.left - pad && x < r.right + pad) blocked[j * W + i] = 1
        }
      }
    }
    return blocked
  }
  const blockedTight = blockFor(G.clearance)
  const blockedLoose = blockFor(1)
  const occ = new Uint8Array(W * Hh) // bit 1 horizontal track, bit 2 vertical
  // The first and last cell of every edge belong to that edge alone. Without
  // this a track runs up the column another edge leaves its card by, and the
  // two read as one line.
  const owner = new Int32Array(W * Hh).fill(-1)
  const endpoints = plans.map((p, i) => {
    const a = cards[p.req.from], b = cards[p.req.to]
    const yo = p.exit === 'bottom' ? a.bottom : a.top
    const yi = p.entry === 'bottom' ? b.bottom : b.top
    const sy = p.exit === 'bottom' ? Math.ceil((yo + G.stubOut) / S) * S : Math.floor((yo - G.stubOut) / S) * S
    const gy = p.entry === 'top' ? Math.floor((yi - G.stubIn) / S) * S : Math.ceil((yi + G.stubIn) / S) * S
    const cI = (v: number) => Math.min(W - 1, Math.max(0, v))
    const cJ = (v: number) => Math.min(Hh - 1, Math.max(0, v))
    const sNode = cJ(jy(sy)) * W + cI(ix(port.get(`${i}|out`)!))
    const gNode = cJ(jy(gy)) * W + cI(ix(port.get(`${i}|in`)!))
    owner[sNode] = i; owner[gNode] = i
    return { sNode, gNode }
  })
  const dist = new Float32Array(W * Hh * 4)
  const parent = new Int32Array(W * Hh * 4)

  const search = (
    sNode: number, sDir: number, gNode: number, gDir: number, blocked: Uint8Array, me: number,
  ): number[] | null => {
    dist.fill(Infinity)
    parent.fill(-1)
    const gi = gNode % W, gj = (gNode / W) | 0
    const heap = new MinHeap()
    const s0 = sNode * 4 + sDir
    dist[s0] = 0
    heap.push(0, s0)
    let goal = -1
    let guard = 0
    while (heap.size > 0 && guard++ < 2_000_000) {
      const s = heap.pop()
      const node = (s / 4) | 0, dir = s & 3
      if (node === gNode && dir === gDir) { goal = s; break }
      const ci = node % W, cj = (node / W) | 0
      const here = dist[s]
      for (let nd = 0; nd < 4; nd++) {
        if (nd === ((dir + 2) & 3)) continue
        const ni = ci + DIRS[nd][0], nj = cj + DIRS[nd][1]
        if (ni < 0 || nj < 0 || ni >= W || nj >= Hh) continue
        const nn = nj * W + ni
        if (blocked[nn] && nn !== gNode) continue
        if (owner[nn] >= 0 && owner[nn] !== me) continue
        const horiz = nd === 1 || nd === 3
        const o = occ[nn]
        let c = 1 + (nd !== dir ? 4 : 0)
        if (o & (horiz ? 1 : 2)) c += 10
        else if (o & (horiz ? 2 : 1)) c += 6
        if (px(ni) < gutter) c += 3
        const ns = nn * 4 + nd
        const nd2 = here + c
        if (nd2 < dist[ns]) {
          dist[ns] = nd2
          parent[ns] = s
          heap.push(nd2 + Math.abs(ni - gi) + Math.abs(nj - gj), ns)
        }
      }
    }
    if (goal < 0) return null
    const nodes: number[] = []
    for (let s = goal; s >= 0; s = parent[s]) nodes.push((s / 4) | 0)
    return nodes.reverse()
  }

  // Short edges first: they have the least choice, and the long ones then
  // route around them instead of through them.
  const order = plans.map((_, i) => i).sort((p, q) => {
    const len = (i: number) => Math.abs(
      (cards[plans[i].req.from].top - cards[plans[i].req.to].top)) + Math.abs(
      (cards[plans[i].req.from].left - cards[plans[i].req.to].left))
    return len(p) - len(q) || p - q
  })
  const result: EdgeRoute[] = new Array(plans.length)
  for (const i of order) {
    const p = plans[i], a = cards[p.req.from], b = cards[p.req.to]
    const yo = p.exit === 'bottom' ? a.bottom : a.top
    const yi = p.entry === 'bottom' ? b.bottom : b.top
    const { sNode, gNode } = endpoints[i]
    const sDir = p.exit === 'bottom' ? 2 : 0, gDir = p.entry === 'top' ? 2 : 0
    const nodes = search(sNode, sDir, gNode, gDir, blockedTight, i)
      ?? search(sNode, sDir, gNode, gDir, blockedLoose, i)
    if (!nodes) { result[i] = straight(i); continue }
    for (let k = 1; k < nodes.length; k++) {
      const horiz = ((nodes[k] / W) | 0) === ((nodes[k - 1] / W) | 0)
      occ[nodes[k]] |= horiz ? 1 : 2
      occ[nodes[k - 1]] |= horiz ? 1 : 2
    }
    // The stubs run straight out of and into the card, in the column of the
    // grid cell they meet, so there is never a kink where the route begins.
    const pts: Point[] = [[px(sNode % W), yo]]
    for (const n of nodes) pts.push([px(n % W), py((n / W) | 0)])
    pts.push([px(gNode % W), yi])
    result[i] = {
      id: p.req.id, points: simplify(pts), exit: p.exit, entry: p.entry, routed: true,
    }
  }
  return result
}

export interface LabelRequest { key: string; routeId: string; w: number; h: number }

const overlaps = (a: Rect, b: Rect, pad = 0) =>
  a.left < b.right + pad && a.right > b.left - pad && a.top < b.bottom + pad && a.bottom > b.top - pad

/**
 * Where each label plate goes: on its own route, clear of the cards, of the
 * plates already placed and, where there is a choice, of the other edges.
 *
 * A plate laid over a card hides the card, and one laid over another edge
 * reads as that edge's label; both are penalised so a candidate with neither
 * wins, and the least bad is taken when none is clean. Returns the centre of
 * each plate by its request key.
 */
export function placeLabels(
  routes: EdgeRoute[], labels: LabelRequest[], cards: Rect[], bounds: { w: number; h: number },
): Record<string, Point> {
  const byId = new Map(routes.map((r) => [r.id, r]))
  const placed: Rect[] = []
  const out: Record<string, Point> = {}
  const segs = (r: EdgeRoute) => r.points.slice(1).map((p, i) => [r.points[i], p] as [Point, Point])
  for (const lab of labels) {
    const own = byId.get(lab.routeId)
    if (!own) continue
    let best: { score: number; at: Point } | null = null
    for (const [p, q] of segs(own)) {
      const len = Math.abs(q[0] - p[0]) + Math.abs(q[1] - p[1])
      if (len < 10) continue
      const horizontal = p[1] === q[1]
      for (const f of [0.5, 0.3, 0.7, 0.15, 0.85]) {
        const at: Point = [p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f]
        const box: Rect = {
          left: at[0] - lab.w / 2, right: at[0] + lab.w / 2,
          top: at[1] - lab.h / 2, bottom: at[1] + lab.h / 2,
        }
        let score = (horizontal ? (len >= lab.w ? 0 : 1) : 2) + Math.abs(f - 0.5) * 0.5 - len / 4000
        if (box.left < 0 || box.top < 0 || box.right > bounds.w || box.bottom > bounds.h) score += 20
        for (const c of cards) if (overlaps(box, c, 2)) score += 30
        for (const o of placed) if (overlaps(box, o, 2)) score += 30
        for (const r of routes) {
          if (r === own) continue
          for (const [a, b] of segs(r)) {
            const sr: Rect = {
              left: Math.min(a[0], b[0]), right: Math.max(a[0], b[0]),
              top: Math.min(a[1], b[1]), bottom: Math.max(a[1], b[1]),
            }
            if (overlaps(box, sr, 1)) score += 4
          }
        }
        if (!best || score < best.score) best = { score, at }
      }
    }
    if (!best) {
      const mid = own.points[Math.floor(own.points.length / 2)]
      best = { score: 0, at: mid }
    }
    out[lab.key] = best.at
    placed.push({
      left: best.at[0] - lab.w / 2, right: best.at[0] + lab.w / 2,
      top: best.at[1] - lab.h / 2, bottom: best.at[1] + lab.h / 2,
    })
  }
  return out
}

/** A polyline as an SVG path with softened corners. */
export function roundedPath(pts: Point[], radius = 5): string {
  if (pts.length === 0) return ''
  let d = `M ${pts[0][0]} ${pts[0][1]}`
  for (let i = 1; i < pts.length - 1; i++) {
    const p = pts[i - 1], c = pts[i], n = pts[i + 1]
    const l1 = Math.hypot(c[0] - p[0], c[1] - p[1]), l2 = Math.hypot(n[0] - c[0], n[1] - c[1])
    const r = Math.min(radius, l1 / 2, l2 / 2)
    const a: Point = [c[0] - ((c[0] - p[0]) / l1) * r, c[1] - ((c[1] - p[1]) / l1) * r]
    const b: Point = [c[0] + ((n[0] - c[0]) / l2) * r, c[1] + ((n[1] - c[1]) / l2) * r]
    d += ` L ${a[0]} ${a[1]} Q ${c[0]} ${c[1]} ${b[0]} ${b[1]}`
  }
  const last = pts[pts.length - 1]
  return `${d} L ${last[0]} ${last[1]}`
}

/** A point part-way along a polyline, by length. */
export function pointAlong(pts: Point[], f: number): Point {
  const lens = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]))
  const total = lens.reduce((s, l) => s + l, 0)
  let want = total * f
  for (let i = 0; i < lens.length; i++) {
    if (want <= lens[i] || i === lens.length - 1) {
      const t = lens[i] === 0 ? 0 : Math.min(1, want / lens[i])
      return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t]
    }
    want -= lens[i]
  }
  return pts[0]
}
