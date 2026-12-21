/**
 * The AOP assessment screen in Handbook order 4A\u20134G (NH-17), over the DOM.
 *
 * The two acceptance clauses:
 *
 *  1. there is no AOP-wide High/Moderate/Low element. Every confidence value
 *     drawn here either belongs to one relationship (it carries `data-ker`)
 *     or is \u00a74B essentiality, which the Handbook places at AOP level and
 *     which is the only AOP-level call it defines;
 *  2. every block shows the KER evaluation id and version it rests on.
 *
 * The fixture is the payload the backend actually emits: it was generated
 * from `build_assessment_view` over the Python test record, so a change to
 * the contract shows up here as a failing test rather than as a screen that
 * quietly renders nothing.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(() => new Promise(() => undefined)),
    post: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import HandbookAssessment, { type AssessmentView } from '../HandbookAssessment'
import { AnchorsProvider, type AnchorPayload } from '../../EvidencePanel'
import fixture from '../../../fixtures/shape/aop_assessment_view.json'

function view(): AssessmentView {
  return JSON.parse(JSON.stringify(fixture)) as AssessmentView
}

const RATING_WORD = /^(High|Moderate|Low|Not Specified)$/

describe('Handbook order', () => {
  it('draws sections 4A to 4E in the order \u00a74 states', () => {
    render(<HandbookAssessment view={view()} />)
    const sections = screen.getAllByTestId('handbook-section')
    expect(sections.map((s) => s.getAttribute('data-section')))
      .toEqual(['4A', '4B', '4C', '4D', '4E'])
  })

  it('puts each table under the section it belongs to', () => {
    render(<HandbookAssessment view={view()} />)
    const section = (id: string) => screen.getAllByTestId('handbook-section')
      .find((s) => s.getAttribute('data-section') === id)!
    expect(within(section('4B')).getByTestId('table-table2')).toBeTruthy()
    expect(within(section('4C')).getByTestId('table-table6')).toBeTruthy()
    expect(within(section('4D')).getByTestId('table-table7')).toBeTruthy()
  })
})

describe('Done when: no AOP-wide High/Moderate/Low element', () => {
  it('gives every rating a KER, except \u00a74B essentiality', () => {
    const { container } = render(<HandbookAssessment view={view()} />)
    const rated = Array.from(container.querySelectorAll('[data-rating]'))
    expect(rated.length).toBeGreaterThan(0)
    for (const el of rated) {
      const scoped = el.hasAttribute('data-ker')
        || el.getAttribute('data-scope') === 'essentiality-4B'
      expect(scoped).toBe(true)
    }
  })

  it('draws no rating word that belongs to no block', () => {
    const { container } = render(<HandbookAssessment view={view()} />)
    const loose = Array.from(container.querySelectorAll('span, strong, td'))
      .filter((el) => RATING_WORD.test((el.textContent ?? '').trim()))
      // A rating word is legitimate inside a scoped call element, and in the
      // cell that wraps one. What this looks for is a rating word drawn
      // somewhere that names no owner at all.
      .filter((el) => !el.hasAttribute('data-rating')
        && !el.closest('[data-rating]')
        && !el.querySelector('[data-rating]'))
    expect(loose.map((el) => el.textContent)).toEqual([])
  })

  it('states in \u00a74C that no aggregate is produced', () => {
    render(<HandbookAssessment view={view()} />)
    expect(screen.getByText(/No AOP-wide confidence value/)).toBeTruthy()
  })

  it('has exactly one essentiality call, in \u00a74B', () => {
    render(<HandbookAssessment view={view()} />)
    const calls = screen.getAllByTestId('essentiality-call')
    // The section heading states it and the table repeats it for the row;
    // both are the same \u00a74B call and neither is a second verdict.
    expect(new Set(calls.map((c) => c.getAttribute('data-rating'))).size).toBe(1)
    for (const call of calls) {
      expect(call.closest('[data-section]')?.getAttribute('data-section'))
        .toBe('4B')
    }
  })
})

describe('Done when: every block names the evaluation and version', () => {
  it('writes an evaluation id and version under every section', () => {
    render(<HandbookAssessment view={view()} />)
    for (const section of screen.getAllByTestId('handbook-section')) {
      const entries = within(section).getAllByTestId('rests-on-entry')
      expect(entries.length).toBeGreaterThan(0)
      for (const entry of entries) {
        expect(entry.getAttribute('data-evaluation')).toBeTruthy()
        expect(Number(entry.getAttribute('data-version'))).toBeGreaterThan(0)
      }
    }
  })

  it('writes the evaluation beside each call row too', () => {
    render(<HandbookAssessment view={view()} />)
    for (const row of screen.getAllByTestId('call-row')) {
      expect(row.textContent).toMatch(/evaluation e\d v\d/)
    }
  })
})

describe('a KER call is read-only here', () => {
  it('says so on every call row, and says where it is editable', () => {
    render(<HandbookAssessment view={view()} />)
    for (const row of screen.getAllByTestId('call-row')) {
      expect(row.textContent).toContain('read-only here')
    }
    expect(screen.getByText(/assessed on its own KER page/i)).toBeTruthy()
  })
})

describe('staleness and the banner', () => {
  it('flags a relationship that was re-assessed after the copy', () => {
    render(<HandbookAssessment view={view()} />)
    expect(screen.getByTestId('stale-banner').textContent)
      .toContain('KER 1688')
  })

  it('draws no stale banner when nothing is stale', () => {
    const clean = view()
    clean.stale_kers = []
    render(<HandbookAssessment view={clean} />)
    expect(screen.queryByTestId('stale-banner')).toBeNull()
  })

  it('shows the independence statement', () => {
    render(<HandbookAssessment view={view()} />)
    expect(screen.getByTestId('independence-banner').textContent)
      .toMatch(/not AOP-Wiki/)
  })
})

describe('the concordance and factor tables', () => {
  it('prints a cell value or says it was not reported, never a guess', () => {
    render(<HandbookAssessment view={view()} />)
    const cells = screen.getAllByTestId('concordance-cell')
    expect(cells.length).toBeGreaterThan(0)
    for (const cell of cells) {
      const text = (cell.textContent ?? '').trim()
      expect(text === 'not reported' || /:/.test(text)).toBe(true)
    }
  })

  it('names both relationships on a shared modulating factor', () => {
    render(<HandbookAssessment view={view()} />)
    const kerCells = screen.getAllByTestId('factor-kers').map((c) => c.textContent)
    expect(kerCells).toContain('1688, 1689')
  })
})

describe('narratives bound to the evidence', () => {
  it('carries a statement marker where the anchors name one, and plain text without anchors', () => {
    const v = view()
    const first = v.sections[0]
    first.narrative = 'The pathway holds in the species tested.'
    const anchors = {
      anchors: [{
        topic_key: first.topic_key, char_start: 0, char_end: first.narrative.length, label: '', url: '',
        pmcid: null, statement_ids: ['s1'], level: '', unresolved_reason: '', redundant: false,
        rejected_statement_ids: [], replace_span: false, marker: true,
      }],
      unanchored: {}, cards: {}, report: {},
    } as AnchorPayload
    const { unmount } = render(
      <AnchorsProvider value={anchors}><HandbookAssessment view={v} /></AnchorsProvider>)
    expect(screen.getByRole('button', { name: /Show the 1 statement/ })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /Show the 1 statement/ }))
    unmount()
    render(<HandbookAssessment view={v} />)
    expect(screen.queryByRole('button', { name: /Show the 1 statement/ })).toBeNull()
  })
})
