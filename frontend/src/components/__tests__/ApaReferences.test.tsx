/** The APA fields from the server are shown as given; without them the old text stays. */
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))

import StudyRecordTable from '../StudyRecordTable'
import { ReferenceList } from '../EvaluationPanel'

const apa = (n: string) => ({
  in_text: `(${n}, 2024)`, reference: `${n}, A. (2024). Title ${n}.`,
  reference_html: `${n}, A. (2024). Title ${n}. <em>Journal</em>, <em>3</em>(1), 1-9.`,
})
const article = (pmcid: string, extra: Record<string, unknown> = {}): any =>
  ({ pmcid, title: `Title ${pmcid}`, authors: ['Smith J'], year: '2024', ...extra })

describe('StudyRecordTable source column', () => {
  it('shows apa.in_text and falls back to the accession', () => {
    render(<StudyRecordTable records={[{ pmcid: 'PMC1' }, { pmcid: 'PMC2' }]}
      metaByPmcid={{ PMC1: { pmid: '1', apa: { in_text: '(Lee et al., 2024a)' } }, PMC2: { pmid: '2' } }} />)
    expect(screen.getByText('(Lee et al., 2024a)')).toBeTruthy()
    expect(screen.getByText('PMC2')).toBeTruthy()
  })
})

describe('ReferenceList', () => {
  const articles = [article('PMC1', { apa: apa('One') }), article('PMC2', { apa: apa('Two') }), article('PMC3')]

  it('lists only used references in the given order, and the unused ones with reasons', () => {
    const references = {
      used: [{ pmcid: 'PMC2', apa: apa('Two') }, { pmcid: 'PMC1', apa: apa('One') }],
      unused: [{ pmcid: 'PMC3', reason: 'no_statement', label: 'No statement drawn', detail: 'Full text had no relevant result.' }],
    }
    const { container } = render(<ReferenceList articles={articles} references={references} />)
    const items = Array.from(container.querySelectorAll('ol > li')).map((li) => li.textContent)
    expect(items).toEqual(['Two, A. (2024). Title Two. Journal, 3(1), 1-9.', 'One, A. (2024). Title One. Journal, 3(1), 1-9.'])
    expect(container.querySelectorAll('ol em').length).toBe(4)
    expect(screen.getByText('References not used (1)')).toBeTruthy()
    expect(container.querySelector('details')!.textContent).toContain('No statement drawn')
    expect(container.querySelector('details')!.textContent).toContain('Full text had no relevant result.')
  })

  it('falls back to the plain article list when the payload has no apa fields', () => {
    const { container } = render(<ReferenceList articles={[article('PMC3', { authors: ['Smith J', 'Lee K'] })]} />)
    expect(container.querySelector('ol')!.textContent).toBe('Smith J, Lee K (2024). Title PMC3')
    expect(container.querySelector('details')).toBeNull()
  })

  it('shows Not completed when nothing is used', () => {
    render(<ReferenceList articles={articles} references={{ used: [], unused: [] }} />)
    expect(screen.getByText('Not completed')).toBeTruthy()
  })
})
