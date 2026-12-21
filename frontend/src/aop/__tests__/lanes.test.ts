/**
 * The lane arithmetic, without a DOM: which lane a key event lands in, what a
 * move produces, what reaches PUT /aop/{id}/levels, and how far a relationship
 * reaches across the ladder.
 */
import { describe, expect, it } from 'vitest'
import {
  GRID, buildLanes, cellAt, freeCell, gridCells, gridColumns, kerGeometry, layoutPayload,
  levelsPayload, stepCell, stepLevel, unplacedEvents, withCell, withPlacement,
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

  it('moves the molecular initiating event and the adverse outcome like any key event', () => {
    expect(withPlacement(kes, 'mie', 'Tissue').find((k) => k.id === 'mie')!.level).toBe('Tissue')
    expect(withPlacement(kes, 'ao', 'Tissue').find((k) => k.id === 'ao')!.level).toBe('Tissue')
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
  })

  it('counts the lanes a cross-level relationship reaches over', () => {
    const g = kerGeometry(link({ ker_id: '2', upstream_ke_id: 'a', downstream_ke_id: 'c' }), kes)
    expect(g.crossesLevels).toBe(true)
    expect(g.levelSpan).toBe(3)       // Molecular -> Tissue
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

describe('the grid inside a lane', () => {
  const cell = (id: string, extra: Partial<AopKeyEvent> = {}) =>
    ke({ id, level: 'Cellular', order_index: Number(id.slice(1)), ...extra })

  it('flows cards without a position into the first free cells by order', () => {
    const cells = gridCells([cell('k5'), cell('k1'), cell('k3')])
    expect(cells.k1).toEqual({ col: 0, row: 0 })
    expect(cells.k3).toEqual({ col: 1, row: 0 })
    expect(cells.k5).toEqual({ col: 2, row: 0 })
  })

  it('starts a new row after the columns an unarranged lane uses', () => {
    const many = Array.from({ length: GRID.autoCols + 1 }, (_, i) => cell(`k${i}`))
    expect(gridCells(many)[`k${GRID.autoCols}`]).toEqual({ col: 0, row: 1 })
  })

  it('keeps a placed card where it is and flows the others around it', () => {
    const cells = gridCells([cell('k1', { grid_col: 0, grid_row: 0 }), cell('k2'), cell('k3', { grid_col: 1, grid_row: 0 })])
    expect(cells.k1).toEqual({ col: 0, row: 0 })
    expect(cells.k3).toEqual({ col: 1, row: 0 })
    expect(cells.k2).toEqual({ col: 2, row: 0 })
  })

  it('never lets two cards share a cell', () => {
    const cells = gridCells([
      cell('k1', { grid_col: 1, grid_row: 1 }), cell('k2', { grid_col: 1, grid_row: 1 }),
    ])
    expect(cells.k1).toEqual({ col: 1, row: 1 })
    expect(cells.k2).toEqual({ col: 1, row: 2 })
  })

  it('numbers lanes apart: the same cell in two lanes is two places', () => {
    const cells = gridCells([
      cell('k1', { grid_col: 0, grid_row: 0 }),
      cell('k2', { grid_col: 0, grid_row: 0, level: 'Tissue' }),
    ])
    expect(cells.k2).toEqual({ col: 0, row: 0 })
  })

  it('snaps a point to the cell under it', () => {
    expect(cellAt(0, 0)).toEqual({ col: 0, row: 0 })
    expect(cellAt(GRID.cellW * 2 + 5, GRID.cellH + 5)).toEqual({ col: 2, row: 1 })
    expect(cellAt(-40, -40)).toEqual({ col: 0, row: 0 })
  })

  it('finds the first free cell below a taken one, ignoring the card being moved', () => {
    const kes = [cell('k1', { grid_col: 0, grid_row: 0 }), cell('k2', { grid_col: 1, grid_row: 0 })]
    expect(freeCell(kes, 'Cellular', { col: 1, row: 0 }, 'k1')).toEqual({ col: 1, row: 1 })
    expect(freeCell(kes, 'Cellular', { col: 0, row: 0 }, 'k1')).toEqual({ col: 0, row: 0 })
    expect(freeCell(kes, 'Tissue', { col: 1, row: 0 }, 'k1')).toEqual({ col: 1, row: 0 })
  })

  it('draws one column past the furthest card, and at least the auto columns', () => {
    expect(gridColumns({ a: { col: 0, row: 0 } })).toBe(GRID.autoCols)
    expect(gridColumns({ a: { col: 6, row: 0 } })).toBe(8)
  })

  it('steps one cell and stops at the edge of the grid', () => {
    expect(stepCell({ col: 1, row: 1 }, 'ArrowRight')).toEqual({ col: 2, row: 1 })
    expect(stepCell({ col: 0, row: 0 }, 'ArrowLeft')).toEqual({ col: 0, row: 0 })
    expect(stepCell({ col: 0, row: 0 }, 'ArrowUp')).toEqual({ col: 0, row: 0 })
    expect(stepCell({ col: 0, row: 0 }, 'ArrowDown')).toEqual({ col: 0, row: 1 })
  })

  it('records a cell move in the lane without making the level the reader\'s', () => {
    const kes = [cell('k1')]
    const next = withCell(kes, 'k1', 'Cellular', { col: 2, row: 1 })
    expect(next[0]).toMatchObject({ grid_col: 2, grid_row: 1, level_origin: 'aopwiki' })
  })

  it('records a move to another lane as the reader\'s level', () => {
    const next = withCell([cell('k1')], 'k1', 'Tissue', { col: 0, row: 0 })
    expect(next[0]).toMatchObject({ level: 'Tissue', level_origin: 'user' })
  })

  it('sends every card of the named lanes to the layout call', () => {
    const kes = [cell('k1'), cell('k2'), cell('k3', { level: 'Tissue' })]
    expect(layoutPayload(kes, ['Cellular'])).toEqual([
      { ke_id: 'k1', col: 0, row: 0 }, { ke_id: 'k2', col: 1, row: 0 },
    ])
  })
})
