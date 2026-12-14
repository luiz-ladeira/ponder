/**
 * NU-07 and NU-08 — the drawing conventions and the keyboard path.
 *
 * *NU-07 done when:* every `path[data-ker-id]` has `marker-end`; adjacent
 * edges have no dasharray; non-adjacent edges have one; a level-crossing
 * adjacent edge is solid.
 *
 * *NU-08 done when:* Tab reaches every edge, Enter opens its KER, hover dims
 * the others, and the legend is present. The arrow keys keep their level-move
 * meaning.
 *
 * The committed shape fixture carries the case that matters: KER 1685 is
 * adjacent AND crosses a level, which under the old rule was drawn dashed and
 * therefore said "non-adjacent" to anyone reading the key.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(() => new Promise(() => undefined)),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import AopPathway from '../AopPathway'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../../../aop/types'
import { PATHWAY } from '../../../design/tokens'

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

function renderPathway(over: Partial<AopEvaluationRecord> = {}) {
  const onOpenKer = vi.fn()
  const rec = { ...record(), ...over }
  const view = render(
    <AopPathway
      record={rec}
      onRecordChange={() => undefined}
      onOpenKer={onOpenKer}
      onEvaluateKer={() => undefined}
      canAssess
    />,
  )
  return { rec, onOpenKer, view }
}

const edgePaths = () => Array.from(document.querySelectorAll('path[data-ker-id]'))
const edgeFor = (kerId: string) =>
  document.querySelector(`path[data-ker-id="${kerId}"]`) as SVGPathElement

beforeEach(() => { /* nothing to reset: the pathway reads only its props */ })

describe('every relationship is directed', () => {
  it('draws one edge per relationship in the record', () => {
    const { rec } = renderPathway()
    expect(edgePaths().length).toBe(rec.ker_links.length)
  })

  it('gives every edge an arrowhead', () => {
    renderPathway()
    for (const p of edgePaths()) {
      expect(p.getAttribute('marker-end'), p.getAttribute('data-ker-id') || '')
        .toMatch(/^url\(#ker-arrow-/)
    }
  })

  it('draws no two-headed arrow', () => {
    renderPathway()
    expect(document.querySelectorAll('path[marker-start]').length).toBe(0)
  })
})

describe('the dash means adjacency, and nothing else', () => {
  it('draws every adjacent relationship solid', () => {
    const { rec } = renderPathway()
    for (const link of rec.ker_links.filter((l) => l.adjacency === 'adjacent')) {
      expect(edgeFor(link.ker_id).getAttribute('stroke-dasharray'), `KER ${link.ker_id}`)
        .toBeNull()
    }
  })

  it('draws every non-adjacent relationship dashed', () => {
    const { rec } = renderPathway()
    const nonAdjacent = rec.ker_links.filter((l) => l.adjacency === 'non-adjacent')
    expect(nonAdjacent.length).toBeGreaterThan(0)
    for (const link of nonAdjacent) {
      expect(edgeFor(link.ker_id).getAttribute('stroke-dasharray')).toBeTruthy()
    }
  })

  it('keeps a level-crossing ADJACENT relationship solid', () => {
    const { rec } = renderPathway()
    const crossing = rec.ker_links.find(
      (l) => l.adjacency === 'adjacent' && l.crosses_levels,
    )!
    expect(crossing.ker_id).toBe('1685')
    const path = edgeFor(crossing.ker_id)
    expect(path.getAttribute('stroke-dasharray')).toBeNull()
    // The crossing is said by colour and by the lanes it runs between.
    expect(path.getAttribute('stroke')).toBe(PATHWAY.crossesLevels)
  })

  it('uses the within-level colour inside a lane', () => {
    renderPathway()
    expect(edgeFor('1684').getAttribute('stroke')).toBe(PATHWAY.withinLevel)
  })
})

describe('the feedback glyph', () => {
  it('appears only on a relationship whose record declares a loop', () => {
    const rec = record()
    renderPathway()
    expect(screen.queryByTestId('ker-edge-1687')!.querySelector('circle')).toBeNull()
    document.body.innerHTML = ''
    const looped = {
      ...rec,
      ker_links: rec.ker_links.map((l) => (
        l.ker_id === '1687' ? { ...l, feedback_loop: true } : l)),
    }
    renderPathway(looped)
    expect(screen.getByTestId('ker-edge-1687').querySelector('circle')).not.toBeNull()
    expect(screen.getByTestId('ker-edge-1687').getAttribute('aria-label'))
      .toContain('closes a feedback loop')
  })
})

describe('the keyboard reaches the diagram', () => {
  it('puts every edge in the tab order', () => {
    const { rec } = renderPathway()
    for (const link of rec.ker_links) {
      expect(screen.getByTestId(`ker-edge-${link.ker_id}`).getAttribute('tabindex'))
        .toBe('0')
    }
  })

  it('reaches an edge by tabbing and opens it with Enter', async () => {
    const user = userEvent.setup()
    const { onOpenKer } = renderPathway()
    const edge = screen.getByTestId('ker-edge-1684')
    edge.focus()
    expect(document.activeElement).toBe(edge)
    await user.keyboard('{Enter}')
    expect(onOpenKer).toHaveBeenCalledWith('1684')
  })

  it('opens it with Space as well', async () => {
    const user = userEvent.setup()
    const { onOpenKer } = renderPathway()
    screen.getByTestId('ker-edge-1694').focus()
    await user.keyboard(' ')
    expect(onOpenKer).toHaveBeenCalledWith('1694')
  })

  it('leaves the arrow keys to the key event cards', async () => {
    const user = userEvent.setup()
    const { onOpenKer } = renderPathway()
    screen.getByTestId('ker-edge-1684').focus()
    await user.keyboard('{ArrowDown}{ArrowUp}')
    expect(onOpenKer).not.toHaveBeenCalled()
  })

  it('names the edge for a reader who cannot see the arrowhead', () => {
    renderPathway()
    const label = screen.getByTestId('ker-edge-1694').getAttribute('aria-label') || ''
    expect(label).toContain('Relationship 1694')
    expect(label).toContain('non-adjacent')
    expect(label).toMatch(/from .+ to .+/)
  })
})

describe('highlighting one relationship', () => {
  it('dims the others while one is under the pointer', () => {
    renderPathway()
    const one = screen.getByTestId('ker-edge-1684')
    const other = screen.getByTestId('ker-edge-1685')
    expect(one.getAttribute('opacity')).toBe('1')
    fireEvent.mouseEnter(one)
    expect(one.getAttribute('opacity')).toBe('1')
    expect(Number(other.getAttribute('opacity'))).toBeLessThan(1)
    fireEvent.mouseLeave(one)
    expect(other.getAttribute('opacity')).toBe('1')
  })

  it('does the same for focus, so the keyboard reader sees what the pointer does', () => {
    renderPathway()
    const one = screen.getByTestId('ker-edge-1684')
    const other = screen.getByTestId('ker-edge-1685')
    fireEvent.focus(one)
    expect(Number(other.getAttribute('opacity'))).toBeLessThan(1)
    fireEvent.blur(one)
    expect(other.getAttribute('opacity')).toBe('1')
  })
})

describe('the legend and the toggle', () => {
  it('says what each mark means', () => {
    renderPathway()
    const legend = screen.getByLabelText('How to read the pathway diagram')
    expect(legend.textContent).toContain('Adjacent, within one level')
    expect(legend.textContent).toContain('Adjacent, crossing levels')
    expect(legend.textContent).toContain('Non-adjacent')
    expect(legend.textContent).toContain('Closes a feedback loop')
  })

  it('hides the non-adjacent edges from the diagram and keeps their rows', async () => {
    const user = userEvent.setup()
    const { rec } = renderPathway()
    const nonAdjacent = rec.ker_links.filter((l) => l.adjacency === 'non-adjacent')
    await user.click(screen.getByRole('checkbox', {
      name: /Hide the 1 non-adjacent relationship in the diagram/,
    }))
    for (const link of nonAdjacent) {
      expect(document.querySelector(`path[data-ker-id="${link.ker_id}"]`)).toBeNull()
      expect(screen.getByTestId(`ker-row-${link.ker_id}`)).toBeDefined()
    }
    expect(edgePaths().length).toBe(rec.ker_links.length - nonAdjacent.length)
  })
})
