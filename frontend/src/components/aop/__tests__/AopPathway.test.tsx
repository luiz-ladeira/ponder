/**
 * The pathway screen: a drag and a keyboard move must produce the same
 * placement, the same PUT body, and the same visible provenance.
 *
 * The record under test is the committed shape fixture, so the layout is
 * exercised against a pathway of the size the owner actually works with
 * rather than a two-node toy.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(() => new Promise(() => undefined)),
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

/** The key event the fixture leaves movable, inferred, on Cellular. */
const MOVABLE = 'ke-889'

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

function renderPathway(over: Partial<AopEvaluationRecord> = {}) {
  const rec = { ...record(), ...over }
  const onRecordChange = vi.fn()
  render(
    <AopPathway
      record={rec}
      onRecordChange={onRecordChange}
      onOpenKer={() => undefined}
      onEvaluateKer={() => undefined}
      canAssess
    />,
  )
  return { rec, onRecordChange }
}

describe('lanes', () => {
  beforeEach(() => { put.mockReset(); put.mockResolvedValue({ data: record() }) })

  it('draws one lane per occupied level and collapses the empty ones', () => {
    renderPathway()
    // The fixture occupies Molecular, Organelle, Cellular, Tissue and Individual.
    for (const level of ['Molecular', 'Organelle', 'Cellular', 'Tissue', 'Individual']) {
      expect(screen.getByTestId(`lane-${level}`)).toBeTruthy()
    }
    // Organ and Organ System hold nothing, so they are not drawn.
    expect(screen.queryByTestId('lane-Organ')).toBeNull()
    expect(screen.queryByTestId('lane-Organ System')).toBeNull()
  })

  it('keeps a key event with no level off the ladder, in its own band', () => {
    renderPathway()
    const unplaced = screen.getByTestId('lane-unplaced')
    expect(within(unplaced).getByTestId('ke-ke-896')).toBeTruthy()
  })

  it('anchors the molecular initiating event and the adverse outcome', () => {
    renderPathway()
    expect(screen.getByTestId('ke-ke-888').getAttribute('draggable')).toBe('false')
    expect(screen.getByTestId('ke-ke-896b').getAttribute('draggable')).toBe('false')
    expect(screen.getByTestId(`ke-${MOVABLE}`).getAttribute('draggable')).toBe('true')
  })

  it('tells the reader where every level came from', () => {
    renderPathway()
    // An inferred level is labelled as inferred, never as an AOP-Wiki lookup.
    const inferred = screen.getByTestId(`ke-${MOVABLE}`)
    expect(within(inferred).getByText('inferred')).toBeTruthy()
    const lookup = screen.getByTestId('ke-ke-888')
    expect(within(lookup).getByText('AOP-Wiki')).toBeTruthy()
  })
})

describe('moving a key event', () => {
  beforeEach(() => { put.mockReset(); put.mockResolvedValue({ data: record() }) })

  it('persists a drag as a user placement', async () => {
    const { rec } = renderPathway()
    const card = screen.getByTestId(`ke-${MOVABLE}`)

    fireEvent.dragStart(card)
    // Every lane is a target while a card is in flight, including empty ones.
    fireEvent.drop(screen.getByTestId('lane-Organ'))

    await waitFor(() => expect(put).toHaveBeenCalledTimes(1))
    expect(put.mock.calls[0][0]).toBe(`/api/aop/${rec.id}/levels`)
    expect(put.mock.calls[0][1]).toEqual({
      placements: [{ ke_id: MOVABLE, level: 'Organ' }],
    })
  })

  it('sends the same placement from the keyboard', async () => {
    renderPathway()
    const card = screen.getByTestId(`ke-${MOVABLE}`)
    card.focus()
    fireEvent.keyDown(card, { key: 'ArrowDown' })

    await waitFor(() => expect(put).toHaveBeenCalledTimes(1))
    // Cellular is lane 3; one step down is Tissue.
    expect(put.mock.calls[0][1]).toEqual({
      placements: [{ ke_id: MOVABLE, level: 'Tissue' }],
    })
  })

  it('announces the move, and says it is the reader\'s own placement', async () => {
    renderPathway()
    const card = screen.getByTestId(`ke-${MOVABLE}`)
    fireEvent.keyDown(card, { key: 'ArrowUp' })
    await waitFor(() => {
      const status = screen.getByRole('status')
      expect(status.textContent).toContain('Organelle')
      expect(status.textContent).toContain('your placement')
    })
  })

  it('refuses to move an anchored key event from the keyboard', () => {
    renderPathway()
    fireEvent.keyDown(screen.getByTestId('ke-ke-888'), { key: 'ArrowDown' })
    expect(put).not.toHaveBeenCalled()
  })

  it('puts the card back and says why when the server refuses', async () => {
    put.mockRejectedValue({ response: { data: { detail: 'Placement rejected: unknown key event' } } })
    renderPathway()
    const card = screen.getByTestId(`ke-${MOVABLE}`)
    fireEvent.keyDown(card, { key: 'ArrowDown' })

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Placement rejected')
    // Back on Cellular, where it started.
    await waitFor(() => {
      const cellular = screen.getByTestId('lane-Cellular')
      expect(within(cellular).getByTestId(`ke-${MOVABLE}`)).toBeTruthy()
    })
  })
})

describe('relationships', () => {
  beforeEach(() => { put.mockReset(); put.mockResolvedValue({ data: record() }) })

  it('says how far a cross-level relationship reaches', () => {
    renderPathway()
    // KER 1693: Neuroinflammation (Tissue) -> Parkinsonian motor deficits (Individual).
    const row = screen.getByTestId('ker-row-1693')
    expect(row.textContent).toContain('Tissue')
    expect(row.textContent).toContain('Individual')
    expect(row.textContent).toContain('crosses 3 levels')
    expect(row.textContent).toContain('skips lanes')
  })

  it('shows the indirect-linkage caveat rather than hiding it', () => {
    renderPathway()
    const row = screen.getByTestId('ker-row-1694')
    expect(row.textContent).toMatch(/no rating policy for indirect linkage/i)
  })

  it('states the span is unknown when an endpoint has no level', () => {
    renderPathway()
    // KER 1695 ends on the key event the snapshot gives no level. Saying
    // "within one level" there would be a claim nobody made.
    const row = screen.getByTestId('ker-row-1695')
    expect(row.textContent).toContain('span unknown')
    expect(row.textContent).not.toContain('within one level')
  })
})
