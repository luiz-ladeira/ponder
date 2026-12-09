/**
 * The stratified-pathway arithmetic, kept out of the component so it can be
 * tested without a DOM: which lane a key event sits in, which lanes are drawn,
 * what a drag or a keyboard move produces, and how far a KER reaches across
 * the ladder.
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

/**
 * Whether a key event is anchored to its lane.
 *
 * A molecular initiating event and an adverse outcome are defined by where
 * they sit: the MIE is the molecular interaction that starts the pathway and
 * the AO is the regulatory endpoint it ends at. Dragging either one to another
 * lane would not be a correction, it would be a different AOP. Intermediate
 * key events are the ones whose level is genuinely uncertain, and they move.
 */
export function isPinned(ke: AopKeyEvent): boolean {
  return ke.role === 'MIE' || ke.role === 'AO'
}

export interface KerGeometry {
  upstreamLevel: BiologicalLevel | null
  downstreamLevel: BiologicalLevel | null
  /** True when the two endpoints sit on different lanes. */
  crossesLevels: boolean
  /** Lanes crossed, 0 within one lane; null when a level is missing. */
  levelSpan: number | null
  /** True when the link skips two or more lanes, which is worth noticing. */
  skipsLanes: boolean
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
      skipsLanes: (span ?? 0) >= 2,
    }
  }
  const span = Math.abs(di - ui)
  return {
    upstreamLevel: up, downstreamLevel: down,
    crossesLevels: span > 0, levelSpan: span, skipsLanes: span >= 2,
  }
}

/**
 * The key events with one of them moved, marked as a user placement.
 *
 * `level_origin` becomes 'user' here and nothing else may set it back: a
 * placement the reader made must never be silently replaced by an inference.
 * Returns the same array when the move is refused (pinned event, unknown id,
 * or the level it already has) so a caller can tell nothing happened.
 */
export function withPlacement(
  keyEvents: AopKeyEvent[], keId: string, level: BiologicalLevel,
): AopKeyEvent[] {
  const target = keyEvents.find((ke) => ke.id === keId)
  if (!target || isPinned(target) || target.level === level) return keyEvents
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
 *   content   — the card rows themselves. Cards wrap, so a lane with more
 *               cards than fit on one row is as tall as the rows it needs.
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
  /** One row of key-event cards: role line, title, level control. */
  cardRowHeight: 78,
  /** Cards of the 300px maximum that fit beside the lane label at 1280px. */
  cardsPerRow: 3,
  /** Always-present breathing room above the cards. */
  baseHeadroom: 8,
  /** Added when a relationship arcs over cards inside this lane. */
  withinLevelHeadroom: 28,
  /** The corridor below a lane nothing crosses. */
  baseCorridor: 10,
  /** The corridor one crossing relationship needs: its curve and its label. */
  corridorForOneEdge: 26,
  /** Each further relationship crossing the same boundary. */
  corridorPerExtraEdge: 17,
  /** Above this the lanes stop growing and the reader scrolls instead. */
  corridorMax: 120,
} as const

export interface LaneLayout extends Lane {
  /** Relationships crossing the boundary immediately below this lane. */
  crossingBelow: number
  /** Relationships with both endpoints inside this lane. */
  withinLevel: number
  headroom: number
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
    const rows = lane.events.length === 0
      ? 0 : Math.ceil(lane.events.length / g.cardsPerRow)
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
