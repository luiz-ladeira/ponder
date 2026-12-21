/**
 * The Review strategy tab: the narrative first, then the blocks in the agreed
 * order, with the limits stated at the end.
 */
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))

import { ReviewPanel } from '../EvaluationPanel'

const search = { query: 'amiodarone AND fibrosis', database: 'Europe PMC', filters: 'open access',
  date_window: '2011-2026', records_returned: 140, run_date: '2026-12-01', source: 'ponder' }

function evaluation(): any {
  return { id: 'e1', ker_id: '12', version: 1, articles_metadata: [], pmcids_retrieved: [], search_terms_used: [] }
}

function strategy(extra: Record<string, unknown> = {}): any {
  return { narrative: 'Ponder searched Europe PMC for open access papers.', searches: [search],
    counter_evidence: [{ ...search, query: 'amiodarone NOT fibrosis', records_returned: 9 }],
    added_by_reviewers: [], ...extra }
}

describe('Review strategy tab', () => {
  it('reads narrative, searches, records, counter-evidence, additions, configuration, limits', () => {
    const { container } = render(<ReviewPanel eval_={evaluation()} strategy={strategy()} statements={[]} mayAssess />)
    const first = container.firstElementChild!.firstElementChild!
    expect(first.tagName).toBe('P')
    expect(first.textContent).toBe('Ponder searched Europe PMC for open access papers.')
    const heads = Array.from(container.querySelectorAll('h3, summary')).map((h) => h.textContent)
    expect(heads).toEqual(['Searches run', 'Records at each step', 'Counter-evidence search',
      'Added by reviewers', 'Run configuration and degradations', 'Limits'])
    expect(screen.queryByText('Systematic Review Protocol')).toBeNull()
    expect(screen.getByText('amiodarone NOT fibrosis')).toBeTruthy()
    expect(screen.getByText(/no abstract screening stage/i)).toBeTruthy()
  })

  it('keeps the run configuration collapsed', () => {
    const { container } = render(<ReviewPanel eval_={evaluation()} strategy={strategy()} statements={[]} />)
    expect((container.querySelector('details') as HTMLDetailsElement).open).toBe(false)
  })

  it('says when reviewers added nothing, and offers the two actions to those who may assess', () => {
    render(<ReviewPanel eval_={evaluation()} strategy={strategy()} statements={[]} mayAssess />)
    expect(screen.getByText('No searches have been added by reviewers.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Add a search' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Add references by DOI or PMID' })).toBeTruthy()
  })

  it('shows who added what, and how far a reference was read', () => {
    render(<ReviewPanel eval_={evaluation()} statements={[]} strategy={strategy({ added_by_reviewers: [
      { kind: 'reference', value: '10.1000/xyz', who: 'Ana Reviewer', when: '2026-12-02', access: 'abstract/metadata only' },
      { kind: 'search', value: 'amiodarone AND lung', who: 'Ben Reviewer', when: '2026-12-03' }] })} />)
    expect(screen.getByText('Ana Reviewer')).toBeTruthy()
    expect(screen.getByText('abstract/metadata only')).toBeTruthy()
    expect(screen.getByText('Ben Reviewer')).toBeTruthy()
  })

  it('hides the actions from a reader who may not assess', () => {
    render(<ReviewPanel eval_={evaluation()} strategy={strategy()} statements={[]} />)
    expect(screen.queryByRole('button', { name: 'Add a search' })).toBeNull()
  })
})
