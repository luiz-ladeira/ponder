/**
 * The lane arithmetic, without a DOM: which lane a key event lands in, what a
 * move produces, what reaches PUT /aop/{id}/levels, and how far a relationship
 * reaches across the ladder.
 */
import { describe, expect, it } from 'vitest'
import {
  buildLanes, isPinned, kerGeometry, levelsPayload, stepLevel, unplacedEvents, withPlacement,
} from '../lanes'
import { type AopKerLink, type AopKeyEvent } from '../types'

const ke = (over: Partial<AopKeyEvent> & { id: string }): AopKeyEvent => ({
  title: over.id, short_name: null, role: 'KE', level: 'Cellular', level_origin: 'aopwiki',
  organ_term: null, cell_term: null, order_index: 0, origin: 'aopwiki', ...over,
})

const link = (over: Partial<AopKerLink> & { ker_id: string }): AopKerLink => ({
  evaluation_id: null, order_index: 0, adjacency: 'adjacent', status: 'pending',
  upstream_ke_id: 'a', downstream_ke_id: 'b', crosses_levels: false, level_span: 0,
  title: null, ratings: null, non_adjacent_caveat: null, origin: 'aopwiki', ...over,
})

describe('buildLanes', () => {
  const kes = [
    ke({ id: 'mie', role: 'MIE', level: 'Molecular', order_index: 0 }),
    ke({ id: 'k1', level: 'Cellular', order_index: 1 }),
    ke({ id: 'k2', level: 'Cellular', order_index: 2 }),
    ke({ id: 'ao', role: 'AO', level: 'Individual', order_index: 3 }),
    ke({ id: 'loose', level: null, order_index: 4 }),
  ]

  it('collapses empty lanes by default', () => {
    expect(buildLanes(kes).map((l) => l.level))
      .toEqual(['Molecular', 'Cellular', 'Individual'])
  })

  it('keeps the whole ladder when asked, so an empty level is a drop target', () => {
    const lanes = buildLanes(kes, { collapseEmpty: false })
    expect(lanes).toHaveLength(12)
    expect(lanes[0].level).toBe('Molecular')
    expect(lanes[11].level).toBe('Biosphere')
    expect(lanes.find((l) => l.level === 'Tissue')!.events).toEqual([])
  })

  it('orders a lane by the pathway order, not by arrival', () => {
    const lanes = buildLanes([kes[2], kes[1]])
    expect(lanes[0].events.map((e) => e.id)).toEqual(['k1', 'k2'])
  })

  it('leaves a key event with no level off the ladder entirely', () => {
    expect(buildLanes(kes).flatMap((l) => l.events).map((e) => e.id)).not.toContain('loose')
    expect(unplacedEvents(kes).map((e) => e.id)).toEqual(['loose'])
  })
})

describe('placement', () => {
  const kes = [
    ke({ id: 'mie', role: 'MIE', level: 'Molecular' }),
    ke({ id: 'k1', level: 'Cellular', level_origin: 'inferred', order_index: 1 }),
    ke({ id: 'ao', role: 'AO', level: 'Individual', order_index: 2 }),
  ]

  it('anchors the molecular initiating event and the adverse outcome', () => {
    expect(isPinned(kes[0])).toBe(true)
    expect(isPinned(kes[2])).toBe(true)
    expect(isPinned(kes[1])).toBe(false)
    expect(withPlacement(kes, 'mie', 'Tissue')).toBe(kes)
    expect(withPlacement(kes, 'ao', 'Tissue')).toBe(kes)
  })

  it('records a move as the user\'s, overwriting an inference', () => {
    const next = withPlacement(kes, 'k1', 'Tissue')
    const moved = next.find((k) => k.id === 'k1')!
    expect(moved.level).toBe('Tissue')
    expect(moved.level_origin).toBe('user')
    // and leaves everything else exactly as it was
    expect(next.find((k) => k.id === 'mie')).toEqual(kes[0])
  })

  it('is a no-op for an unknown id or the level it already has', () => {
    expect(withPlacement(kes, 'nope', 'Tissue')).toBe(kes)
    expect(withPlacement(kes, 'k1', 'Cellular')).toBe(kes)
  })

  it('sends only the placements the reader owns', () => {
    const next = withPlacement(kes, 'k1', 'Tissue')
    expect(levelsPayload(next)).toEqual({ placements: [{ ke_id: 'k1', level: 'Tissue' }] })
    // nothing of the reader's yet means nothing to persist
    expect(levelsPayload(kes)).toEqual({ placements: [] })
  })
})

describe('stepLevel — the keyboard equivalent of the drag', () => {
  it('walks the full ladder, including levels nothing occupies', () => {
    expect(stepLevel('Cellular', 'up')).toBe('Organelle')
    expect(stepLevel('Cellular', 'down')).toBe('Tissue')
  })

  it('stops at the ends instead of wrapping', () => {
    expect(stepLevel('Molecular', 'up')).toBeNull()
    expect(stepLevel('Biosphere', 'down')).toBeNull()
  })

  it('puts an unplaced key event on the first level', () => {
    expect(stepLevel(null, 'down')).toBe('Molecular')
    expect(stepLevel(null, 'up')).toBeNull()
  })
})

describe('kerGeometry', () => {
  const kes = [
    ke({ id: 'a', level: 'Molecular' }),
    ke({ id: 'b', level: 'Molecular' }),
    ke({ id: 'c', level: 'Tissue' }),
    ke({ id: 'd', level: null }),
  ]

  it('is within one level when both ends share a lane', () => {
    const g = kerGeometry(link({ ker_id: '1', upstream_ke_id: 'a', downstream_ke_id: 'b' }), kes)
    expect(g.crossesLevels).toBe(false)
    expect(g.levelSpan).toBe(0)
    expect(g.skipsLanes).toBe(false)
  })

  it('counts the lanes a cross-level relationship reaches over', () => {
    const g = kerGeometry(link({ ker_id: '2', upstream_ke_id: 'a', downstream_ke_id: 'c' }), kes)
    expect(g.crossesLevels).toBe(true)
    expect(g.levelSpan).toBe(3)       // Molecular -> Tissue
    expect(g.skipsLanes).toBe(true)
  })

  it('recomputes the span from the placement on screen, not from the stored value', () => {
    const stale = link({
      ker_id: '3', upstream_ke_id: 'a', downstream_ke_id: 'c',
      crosses_levels: false, level_span: 0,
    })
    expect(kerGeometry(stale, kes).levelSpan).toBe(3)
  })

  it('falls back to the stored value rather than claiming zero when a level is missing', () => {
    const g = kerGeometry(link({
      ker_id: '4', upstream_ke_id: 'a', downstream_ke_id: 'd',
      crosses_levels: true, level_span: 2,
    }), kes)
    expect(g.levelSpan).toBe(2)
    expect(g.crossesLevels).toBe(true)
  })
})
