/**
 * The pathway screen: key events sit in cells of a transparent grid per lane,
 * and a drag, a keyboard move and the Edit panel all go through the same
 * server calls.
 *
 * The record under test is the committed shape fixture, so the layout is
 * exercised against a pathway of the size the owner actually works with
 * rather than a two-node toy.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { cleanup, createEvent, fireEvent, render, screen, waitFor, within } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import AopPathway from '../AopPathway'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../../../aop/types'

const put = axios.put as unknown as ReturnType<typeof vi.fn>
const get = axios.get as unknown as ReturnType<typeof vi.fn>

/** A key event in the middle of Cellular, which the grid flows into cell (0, 0). */
const MOVABLE = 'ke-889'

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

function renderPathway(mutate: (r: AopEvaluationRecord) => void = () => undefined) {
  const rec = record()
  mutate(rec)
  const onRecordChange = vi.fn()
  const onOpenKer = vi.fn()
  const onEvaluateKer = vi.fn()
  render(
    <AopPathway
      record={rec}
      onRecordChange={onRecordChange}
      onOpenKer={onOpenKer}
      onEvaluateKer={onEvaluateKer}
      canAssess
    />,
  )
  return { rec, onRecordChange, onOpenKer, onEvaluateKer }
}

/** Drop on a lane at a point of its grid. jsdom has no layout, so the origin is (0, 0). */
function dropAt(lane: HTMLElement, x: number, y: number) {
  const ev = createEvent.drop(lane)
  Object.defineProperty(ev, 'clientX', { value: x })
  Object.defineProperty(ev, 'clientY', { value: y })
  fireEvent(lane, ev)
}

const putUrls = () => put.mock.calls.map((c) => c[0] as string)

beforeEach(() => {
  put.mockReset(); get.mockReset()
  put.mockResolvedValue({ data: record() })
  get.mockResolvedValue({ data: record() })
  window.location.hash = ''
})

describe('lanes', () => {
  it('draws one lane per occupied level and collapses the empty ones', () => {
    renderPathway()
    for (const level of ['Molecular', 'Organelle', 'Cellular', 'Tissue', 'Individual']) {
      expect(screen.getByTestId(`lane-${level}`)).toBeTruthy()
    }
    expect(screen.queryByTestId('lane-Organ')).toBeNull()
    expect(screen.queryByTestId('lane-Organ System')).toBeNull()
  })

  it('keeps a key event with no level off the ladder, in its own band', () => {
    renderPathway()
    const unplaced = screen.getByTestId('lane-unplaced')
    expect(within(unplaced).getByTestId('ke-ke-896')).toBeTruthy()
    expect(unplaced.textContent).toContain('not on the ladder')
  })

  it('names a lane by its level alone', () => {
    renderPathway()
    const text = screen.getByTestId('lane-Cellular').textContent || ''
    expect(text).not.toMatch(/level \d+ of 12/)
    expect(text).not.toMatch(/cross(es)? below/)
  })

  it('draws a transparent grid of dotted cells in a lane', () => {
    renderPathway()
    const cells = within(screen.getByTestId('lane-grid-Cellular')).getAllByTestId('grid-cell')
    expect(cells.length).toBeGreaterThan(0)
    expect(cells[0].getAttribute('aria-hidden')).toBe('true')
    expect(cells[0].style.border).toContain('dotted')
  })

  it('places a card at the cell the record gives it and flows the others in order', () => {
    renderPathway((r) => {
      const ke = r.key_events.find((k) => k.id === MOVABLE)!
      ke.grid_col = 3
      ke.grid_row = 2
    })
    const card = screen.getByTestId(`ke-${MOVABLE}`)
    expect(card.getAttribute('data-col')).toBe('3')
    expect(card.getAttribute('data-row')).toBe('2')
    expect(screen.getByTestId('ke-ke-1489').getAttribute('data-col')).toBe('0')
    expect(screen.getByTestId('ke-ke-890').getAttribute('data-col')).toBe('1')
  })

  it('tells the reader where every level came from', () => {
    renderPathway()
    const inferred = screen.getByTestId(`ke-${MOVABLE}`)
    expect(within(inferred).getByText('inferred')).toBeTruthy()
    const lookup = screen.getByTestId('ke-ke-888')
    // One origin pill: the AOP-Wiki level mark would repeat 'from AOP-Wiki'.
    expect(within(lookup).queryByText('AOP-Wiki')).toBeNull()
    expect(within(lookup).getByText('from AOP-Wiki')).toBeTruthy()
  })

  it('explains the new behaviour in its introduction', () => {
    renderPathway()
    const text = document.body.textContent || ''
    expect(text).toContain('Drag a key event inside its lane to arrange it')
    expect(text).toContain('arrow keys')
    expect(text).not.toMatch(/anchored/i)
  })
})

describe('the key event card', () => {
  it('has no coloured left border, no level drop-down and no anchor', () => {
    renderPathway()
    for (const id of ['ke-888', 'ke-896b', MOVABLE]) {
      const card = screen.getByTestId(`ke-${id}`)
      expect(card.style.borderLeftColor).toBe(card.style.borderTopColor)
      expect(within(card).queryByRole('combobox')).toBeNull()
      expect(card.textContent).not.toMatch(/anchored/i)
      // The MIE and the AO move like any key event.
      expect(card.getAttribute('draggable')).toBe('true')
    }
  })

  it('opens the annotation panel from its Edit button', () => {
    renderPathway()
    expect(screen.queryByTestId('ke-annotation-panel')).toBeNull()
    const card = screen.getByTestId(`ke-${MOVABLE}`)
    fireEvent.click(within(card).getByRole('button', { name: /Edit annotations for/ }))
    expect(screen.getByTestId('ke-annotation-panel')).toBeTruthy()
  })

  it('opens the KE page in Ponder from its Open KE page button', () => {
    renderPathway()
    const card = screen.getByTestId(`ke-${MOVABLE}`)
    fireEvent.click(within(card).getByRole('button', { name: /Open KE workspace/ }))
    expect(window.location.hash).toBe('#/ke/889')
  })

  it('says User-created KE where the AOP-Wiki link would be', () => {
    renderPathway((r) => {
      const ke = r.key_events.find((k) => k.id === MOVABLE)!
      ke.origin = 'user'
      ke.aopwiki_ke_id = null
    })
    const card = screen.getByTestId(`ke-${MOVABLE}`)
    expect(within(card).getByTestId('user-created-ke').textContent).toBe('User-created KE')
    expect(within(card).queryByRole('link')).toBeNull()
  })
})

describe('the legend and the lanes', () => {
  it('names non-adjacent relationships only when the AOP has them', () => {
    renderPathway((r) => { r.ker_links.forEach((l) => { l.adjacency = 'adjacent' }) })
    expect(screen.queryByText('Non-adjacent')).toBeNull()
    expect(screen.queryByText(/non-adjacent relationship/)).toBeNull()
    cleanup()
    renderPathway((r) => { r.ker_links[0].adjacency = 'non-adjacent' })
    expect(screen.getByText('Non-adjacent')).toBeTruthy()
    expect(screen.getByText(/Hide the \d+ non-adjacent relationship/)).toBeTruthy()
  })

  it('keeps the occupied lanes the same height while a card is dragged', () => {
    renderPathway()
    const heights = () => screen.getAllByTestId(/^lane-(?!grid)/)
      .filter((l) => l.querySelector('[data-testid^="ke-"]'))
      .map((l) => l.getAttribute('data-lane-min-height'))
    const before = heights()
    fireEvent.dragStart(screen.getByTestId(`ke-${MOVABLE}`))
    expect(heights()).toEqual(before)
    // An empty lane is a compact strip, not a lane with a corridor.
    expect(Number(screen.getByTestId('lane-Organ').getAttribute('data-lane-min-height')))
      .toBeLessThanOrEqual(46)
  })
})

describe('moving a key event', () => {
  it('saves a move inside a lane through the layout call only', async () => {
    const { rec, onRecordChange } = renderPathway()
    fireEvent.dragStart(screen.getByTestId(`ke-${MOVABLE}`))
    // Cellular has headroom 40: two cells across and one row down.
    dropAt(screen.getByTestId('lane-Cellular'), 2 * 232 + 20, 40 + 156 + 10)

    await waitFor(() => expect(onRecordChange).toHaveBeenCalled())
    expect(putUrls()).toEqual([`/api/aop/${rec.id}/layout`])
    const { positions } = put.mock.calls[0][1]
    expect(positions).toContainEqual({ ke_id: MOVABLE, col: 2, row: 1 })
    expect(screen.getByTestId(`ke-${MOVABLE}`).getAttribute('data-row')).toBe('1')
  })

  it('saves the level and then the cell when dropped into another lane', async () => {
    const { rec, onRecordChange } = renderPathway()
    fireEvent.dragStart(screen.getByTestId(`ke-${MOVABLE}`))
    dropAt(screen.getByTestId('lane-Tissue'), 3 * 232 + 20, 20)

    await waitFor(() => expect(onRecordChange).toHaveBeenCalled())
    expect(putUrls()).toEqual([`/api/aop/${rec.id}/levels`, `/api/aop/${rec.id}/layout`])
    expect(put.mock.calls[0][1]).toEqual({
      placements: [{ ke_id: MOVABLE, level: 'Tissue' }],
    })
    expect(put.mock.calls[1][1].positions)
      .toContainEqual({ ke_id: MOVABLE, col: 3, row: 0 })
  })

  it('moves the focused card by one cell with the arrow keys', async () => {
    const { rec, onRecordChange } = renderPathway()
    const card = screen.getByTestId(`ke-${MOVABLE}`)
    card.focus()
    fireEvent.keyDown(card, { key: 'ArrowDown' })

    await waitFor(() => expect(onRecordChange).toHaveBeenCalled())
    expect(putUrls()).toEqual([`/api/aop/${rec.id}/layout`])
    expect(put.mock.calls[0][1].positions).toContainEqual({ ke_id: MOVABLE, col: 0, row: 1 })
  })

  it('drops to the next free row when the cell it asks for is taken', async () => {
    const { onRecordChange } = renderPathway()
    // ke-1489 sits in (1, 0); moving right from (0, 0) lands on it.
    fireEvent.keyDown(screen.getByTestId(`ke-${MOVABLE}`), { key: 'ArrowRight' })
    await waitFor(() => expect(onRecordChange).toHaveBeenCalled())
    expect(put.mock.calls[0][1].positions).toContainEqual({ ke_id: MOVABLE, col: 1, row: 1 })
  })

  it('moves to the adjacent level with Shift and an arrow, as the reader\'s placement', async () => {
    const { rec, onRecordChange } = renderPathway()
    fireEvent.keyDown(screen.getByTestId(`ke-${MOVABLE}`), { key: 'ArrowDown', shiftKey: true })

    await waitFor(() => expect(onRecordChange).toHaveBeenCalled())
    expect(putUrls()).toEqual([`/api/aop/${rec.id}/levels`, `/api/aop/${rec.id}/layout`])
    expect(put.mock.calls[0][1]).toEqual({
      placements: [{ ke_id: MOVABLE, level: 'Tissue' }],
    })
  })

  it('lets the molecular initiating event move between levels', async () => {
    const { onRecordChange } = renderPathway()
    fireEvent.keyDown(screen.getByTestId('ke-ke-888'), { key: 'ArrowDown', shiftKey: true })
    await waitFor(() => expect(onRecordChange).toHaveBeenCalled())
    expect(put.mock.calls[0][1]).toEqual({
      placements: [{ ke_id: 'ke-888', level: 'Organelle' }],
    })
  })

  it('announces the move, and says it is the reader\'s own placement', async () => {
    renderPathway()
    fireEvent.keyDown(screen.getByTestId(`ke-${MOVABLE}`), { key: 'ArrowUp', shiftKey: true })
    await waitFor(() => {
      const status = screen.getByRole('status')
      expect(status.textContent).toContain('Organelle')
      expect(status.textContent).toContain('your placement')
    })
  })

  it('puts the card back and says why when the server refuses', async () => {
    put.mockRejectedValue({ response: { data: { detail: 'Placement rejected: unknown key event' } } })
    renderPathway()
    fireEvent.keyDown(screen.getByTestId(`ke-${MOVABLE}`), { key: 'ArrowDown' })

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Placement rejected')
    await waitFor(() => {
      expect(screen.getByTestId(`ke-${MOVABLE}`).getAttribute('data-row')).toBe('0')
    })
  })
})

describe('relationships', () => {
  it('says how far a cross-level relationship reaches', () => {
    renderPathway()
    const row = screen.getByTestId('ker-row-1693')
    expect(row.textContent).toContain('Tissue')
    expect(row.textContent).toContain('Individual')
    expect(row.textContent).toContain('crosses 3 levels')
    expect(row.textContent).not.toContain('skips lanes')
  })

  it('shows the non-adjacency note rather than hiding it', () => {
    renderPathway()
    expect(screen.getByTestId('ker-row-1694').textContent).toMatch(/non-adjacent in this AOP/i)
  })

  it('states the span is unknown when an endpoint has no level', () => {
    renderPathway()
    const row = screen.getByTestId('ker-row-1695')
    expect(row.textContent).toContain('span unknown')
    expect(row.textContent).not.toContain('within one level')
  })

  it('puts the three rating pills in one row', () => {
    renderPathway()
    const ratings = screen.getByTestId('ratings-1684')
    expect(ratings.style.flexDirection).toBe('row')
    expect(ratings.style.flexWrap).toBe('nowrap')
    expect(ratings.children.length).toBe(3)
  })

  it('offers Open when the relationship has an assessment, and Assess when it has none', () => {
    const { onOpenKer, onEvaluateKer } = renderPathway()
    const assessed = screen.getByTestId('ker-row-1684')
    expect(within(assessed).queryByRole('button', { name: 'Assess' })).toBeNull()
    fireEvent.click(within(assessed).getByRole('button', { name: 'Open' }))
    expect(onOpenKer).toHaveBeenCalledWith('1684')

    const pending = screen.getByTestId('ker-row-1687')
    expect(within(pending).queryByRole('button', { name: 'Open' })).toBeNull()
    fireEvent.click(within(pending).getByRole('button', { name: 'Assess' }))
    expect(onEvaluateKer).toHaveBeenCalledWith('1687')
  })

  it('offers Open only when the only assessment is an existing one from outside the AOP', () => {
    renderPathway((r) => {
      r.ker_links.find((l) => l.ker_id === '1687')!.existing_evaluation_id = 'ev-elsewhere'
    })
    const row = screen.getByTestId('ker-row-1687')
    expect(within(row).getByRole('button', { name: 'Open' })).toBeTruthy()
    expect(within(row).queryByRole('button', { name: /Assess/ })).toBeNull()
  })
})
