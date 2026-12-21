/**
 * How much room a lane gets, and why.
 *
 * The defect: the lanes were a fixed 52px whatever passed through them, so on
 * a real pathway the edges between the key-event cards — the whole reason for
 * stratifying the view — were bundled into a 12px strip and their labels were
 * laid over the cards.
 *
 * The fixture is the committed shape record: 10 key events over 5 occupied
 * levels of the 12-level ladder, with relationships that stay inside a level,
 * step one level, and skip three (KER 1693, Tissue → Individual).
 */
import { describe, expect, it } from 'vitest'
import { GRID, LANE_GEOMETRY, buildLanes, edgeClearance, laneLayout } from '../lanes'
import fixtureRecord from '../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../types'

const rec = JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
const layout = () => laneLayout(rec.key_events, rec.ker_links)

/** What every occupied lane used to get, regardless of its traffic. */
const OLD_LANE_HEIGHT = 52
/** The vertical room an edge leaving a lane used to have: 6px of padding each side. */
const OLD_EDGE_CLEARANCE = 12

describe('the fixture is the pathway shape this layout is designed for', () => {
  it('has at least 8 key events over 5 occupied levels', () => {
    expect(rec.key_events.length).toBeGreaterThanOrEqual(8)
    expect(layout()).toHaveLength(5)
  })

  it('includes a relationship that skips two or more lanes', () => {
    const skips = rec.ker_links.filter((l) => l.level_span >= 2)
    expect(skips.map((l) => l.ker_id)).toContain('1693')
    expect(skips.find((l) => l.ker_id === '1693')!.level_span).toBe(3)
  })
})

describe('laneLayout', () => {
  it('still collapses the empty lanes, and still offers the whole ladder for a drop', () => {
    expect(layout().map((l) => l.level))
      .toEqual(['Molecular', 'Organelle', 'Cellular', 'Tissue', 'Individual'])
    expect(laneLayout(rec.key_events, rec.ker_links, { collapseEmpty: false })).toHaveLength(12)
  })

  it('places the same key events in the same lanes as buildLanes', () => {
    const plain = buildLanes(rec.key_events)
    expect(layout().map((l) => l.events.map((e) => e.id)))
      .toEqual(plain.map((l) => l.events.map((e) => e.id)))
  })

  it('counts the relationships crossing the boundary below each lane', () => {
    // Collapsed lanes do not lose the edges passing through them: the boundary
    // below Tissue reaches Individual, across the two levels nothing occupies.
    expect(layout().map((l) => [l.level, l.crossingBelow])).toEqual([
      ['Molecular', 2], ['Organelle', 3], ['Cellular', 4], ['Tissue', 2], ['Individual', 0],
    ])
  })

  it('counts the relationships that stay inside a lane', () => {
    expect(layout().map((l) => [l.level, l.withinLevel])).toEqual([
      ['Molecular', 1], ['Organelle', 0], ['Cellular', 2], ['Tissue', 1], ['Individual', 0],
    ])
  })

  it('gives every occupied lane more room than the fixed height it had', () => {
    for (const lane of layout()) {
      expect(lane.minHeight).toBeGreaterThan(OLD_LANE_HEIGHT)
    }
  })

  it('sizes the corridor by the traffic crossing it, not by the lane', () => {
    const by = Object.fromEntries(layout().map((l) => [l.level, l]))
    // Cellular carries four crossings, Tissue two, Individual none.
    expect(by.Cellular.corridor).toBeGreaterThan(by.Tissue.corridor)
    expect(by.Tissue.corridor).toBeGreaterThan(by.Individual.corridor)
    expect(by.Individual.corridor).toBe(LANE_GEOMETRY.baseCorridor)
  })

  it('reserves headroom only where a relationship arcs inside the lane', () => {
    const by = Object.fromEntries(layout().map((l) => [l.level, l]))
    expect(by.Cellular.headroom)
      .toBe(LANE_GEOMETRY.baseHeadroom + LANE_GEOMETRY.withinLevelHeadroom)
    expect(by.Organelle.headroom).toBe(LANE_GEOMETRY.baseHeadroom)
  })

  it('grows a lane down to the lowest card, and no further', () => {
    const lowered = rec.key_events.map((k) => (
      k.id === 'ke-889' ? { ...k, grid_col: 0, grid_row: 2 } : k))
    const before = laneLayout(rec.key_events, rec.ker_links).find((l) => l.level === 'Cellular')!
    const after = laneLayout(lowered, rec.ker_links).find((l) => l.level === 'Cellular')!
    expect(before.rows).toBe(1)
    expect(after.rows).toBe(3)
    expect(after.contentHeight).toBe(3 * GRID.cellH)
    expect(after.minHeight).toBeGreaterThan(before.minHeight)
  })

  it('caps the corridor rather than growing without limit', () => {
    const crowded = Array.from({ length: 40 }, (_, i) => ({
      ...rec.ker_links[0], ker_id: `x${i}`,
      upstream_ke_id: 'ke-888', downstream_ke_id: 'ke-896b',
    }))
    const lane = laneLayout(rec.key_events, crowded).find((l) => l.level === 'Molecular')!
    expect(lane.corridor).toBe(LANE_GEOMETRY.corridorMax)
  })
})

describe('edgeClearance', () => {
  it('is the corridor below a lane plus the headroom of the one it lands in', () => {
    const lanes = layout()
    expect(edgeClearance(lanes, 2)).toBe(lanes[2].corridor + lanes[3].headroom)
  })

  it('beats the 12px every edge used to get, on every boundary', () => {
    const lanes = layout()
    const clearances = lanes.slice(0, -1).map((_, i) => edgeClearance(lanes, i))
    expect(clearances).toHaveLength(4)
    for (const c of clearances) expect(c).toBeGreaterThan(OLD_EDGE_CLEARANCE)
  })

  it('is widest where the most relationships cross', () => {
    const lanes = layout()
    const widest = lanes.slice(0, -1)
      .map((l, i) => ({ level: l.level, clearance: edgeClearance(lanes, i) }))
      .sort((a, b) => b.clearance - a.clearance)[0]
    expect(widest.level).toBe('Cellular')
  })

  it('is 0 past the last lane, where nothing is routed', () => {
    const lanes = layout()
    expect(edgeClearance(lanes, lanes.length - 1)).toBe(0)
  })
})
