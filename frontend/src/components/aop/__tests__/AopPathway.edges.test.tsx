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
import { placeLabels, routeEdges, type Rect } from '../../../aop/lanes'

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

  it('keeps a level-crossing ADJACENT relationship solid, in the one adjacent colour', () => {
    const { rec } = renderPathway()
    const crossing = rec.ker_links.find(
      (l) => l.adjacency === 'adjacent' && l.crosses_levels,
    )!
    expect(crossing.ker_id).toBe('1685')
    const path = edgeFor(crossing.ker_id)
    expect(path.getAttribute('stroke-dasharray')).toBeNull()
    expect(path.getAttribute('stroke')).toBe(PATHWAY.adjacent)
  })

  it('uses the same adjacent colour inside a lane', () => {
    renderPathway()
    expect(edgeFor('1684').getAttribute('stroke')).toBe(PATHWAY.adjacent)
  })

  it('draws a non-adjacent relationship in grey', () => {
    renderPathway()
    expect(edgeFor('1694').getAttribute('stroke')).toBe(PATHWAY.nonAdjacent)
  })

  it('draws every edge at one width, and has no heavier-line legend item', () => {
    renderPathway()
    const widths = new Set(edgePaths().map((p) => p.getAttribute('stroke-width')))
    expect(widths.size).toBe(1)
    expect(screen.queryByText(/Heavier line/)).toBeNull()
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
    expect(legend.textContent).toContain('Adjacent')
    expect(legend.textContent).not.toContain('Heavier line')
    expect(legend.textContent).not.toContain('crossing levels')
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

/* The routing. A card layout shaped like KER 31 and KER 302: a source in the
   top lane, two cards in a row in the middle lane with a card between them and
   the target in the lane below, and a within-lane pair. */
describe('the routes keep clear of the cards', () => {
  const cards: Record<string, Rect> = {
    mie: { left: 120, right: 420, top: 8, bottom: 90 },
    c1: { left: 120, right: 420, top: 200, bottom: 290 },
    c2: { left: 444, right: 744, top: 200, bottom: 290 },
    c3: { left: 120, right: 420, top: 312, bottom: 400 },
    tissue: { left: 120, right: 420, top: 520, bottom: 610 },
  }
  const reqs = [
    { id: 'down', from: 'mie', to: 'tissue' },
    { id: 'up', from: 'tissue', to: 'c3' },
    { id: 'within', from: 'c1', to: 'c2' },
  ]
  const routes = () => routeEdges(cards, reqs, { w: 900, h: 700 }, { gutter: 112 })
  const segs = (pts: [number, number][]) => pts.slice(1).map((p, i) => [pts[i], p])
  const cuts = (a: [number, number], b: [number, number], r: Rect) => {
    const l = Math.min(a[0], b[0]), rr = Math.max(a[0], b[0])
    const t = Math.min(a[1], b[1]), bt = Math.max(a[1], b[1])
    return l < r.right && rr > r.left && t < r.bottom && bt > r.top
  }

  it('routes every relationship, none by the straight fallback', () => {
    const rs = routes()
    expect(rs.map((r) => r.id).sort()).toEqual(['down', 'up', 'within'])
    for (const r of rs) expect(r.routed, r.id).toBe(true)
  })

  it('never runs through a card other than its own two ends', () => {
    for (const r of routes()) {
      const req = reqs.find((q) => q.id === r.id)!
      for (const [a, b] of segs(r.points)) {
        for (const [name, rect] of Object.entries(cards)) {
          if (name === req.from || name === req.to) continue
          expect(cuts(a as [number, number], b as [number, number], rect), `${r.id} through ${name}`)
            .toBe(false)
        }
      }
    }
  })

  it('points the arrowhead the way the edge flows', () => {
    const by = Object.fromEntries(routes().map((r) => [r.id, r]))
    expect([by.down.exit, by.down.entry]).toEqual(['bottom', 'top'])
    expect([by.up.exit, by.up.entry]).toEqual(['top', 'bottom'])
    expect([by.within.exit, by.within.entry]).toEqual(['top', 'top'])
  })

  it('gives a within-lane edge a visible length, not a stub between two cards', () => {
    const w = routes().find((r) => r.id === 'within')!
    const xs = w.points.map((p) => p[0])
    expect(Math.max(...xs) - Math.min(...xs)).toBeGreaterThan(100)
    // and it arcs over the tops, into the headroom
    expect(Math.min(...w.points.map((p) => p[1]))).toBeLessThan(cards.c1.top)
  })

  it('lands each edge on its own port', () => {
    const rs = routeEdges(cards, [
      { id: 'a', from: 'mie', to: 'tissue' }, { id: 'b', from: 'c1', to: 'tissue' },
    ], { w: 900, h: 700 })
    const ends = rs.map((r) => r.points[r.points.length - 1][0])
    expect(new Set(ends).size).toBe(2)
  })

  it('keeps every plate off the cards and off the other plates', () => {
    const rs = routes()
    const labels = rs.map((r) => ({ key: r.id, routeId: r.id, w: 80, h: 18 }))
    const at = placeLabels(rs, labels, Object.values(cards), { w: 900, h: 700 })
    const boxes = labels.map((l) => ({
      left: at[l.key][0] - 40, right: at[l.key][0] + 40,
      top: at[l.key][1] - 9, bottom: at[l.key][1] + 9,
    }))
    for (const b of boxes) {
      for (const c of Object.values(cards)) {
        expect(b.left < c.right && b.right > c.left && b.top < c.bottom && b.bottom > c.top).toBe(false)
      }
    }
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j]
      expect(a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top).toBe(false)
    }
  })
})

describe('every relationship has a plate, and an empty AOP says so', () => {
  it('draws a plate naming each relationship', () => {
    const { rec } = renderPathway()
    for (const l of rec.ker_links) {
      expect(screen.getByTestId(`ker-plate-${l.ker_id}`).textContent).toContain(`KER ${l.ker_id}`)
    }
  })

  it('shows a message instead of a legend and an empty table', () => {
    renderPathway({ key_events: [], ker_links: [] })
    expect(screen.getByTestId('pathway-empty').textContent).toContain('no key events')
    expect(screen.queryByLabelText('How to read the pathway diagram')).toBeNull()
  })
})
