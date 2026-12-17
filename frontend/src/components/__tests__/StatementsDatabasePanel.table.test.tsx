/**
 * The statements database, TABLE view: one definition per column, so every
 * heading sorts, every paper's quote is followed by that paper's link, and a
 * Sources column counts the papers.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'

const get = vi.fn()

vi.mock('axios', () => ({
  default: { get: (...a: unknown[]) => get(...a), post: vi.fn() },
}))

import StatementsDatabasePanel from '../StatementsDatabasePanel'

const base = {
  evaluation_id: 'e1', upstream_title: 'U', downstream_title: 'D', consideration: 'x',
  supports: true, validation_status: 'pending', created_at: '2026-12-01',
}
const ROWS = [
  { ...base, statement_id: 'a', ker_id: '30', public_id: 'PS2', claim: 'Beta claim',
    study_type: 'Primary research', pmcid: 'PMC1', quote: 'Quote one.', n_papers: 1 },
  { ...base, statement_id: 'b', ker_id: '10', public_id: 'PS1', claim: 'Alpha claim',
    stance: 'contradicts', supports: false, validation_status: 'accepted',
    study_type: null, pmcid: 'PMC2', quote: 'First quote.', n_papers: 4,
    papers: [
      { pmcid: 'PMC2', quote: 'First quote.' },
      { pmcid: 'PMC3', quote: 'Second quote.' },
      { pmcid: 'PMC4', quote: 'Third quote.' },
      { pmcid: 'PMC5', quote: 'Fourth quote.' },
    ] },
]

async function openTable() {
  get.mockImplementation((url: string) => Promise.resolve({
    data: url.endsWith('/stats')
      ? { total: 2, validated: 1, unvalidated: 1, rejected: 0, distinct_kers: 2 }
      : ROWS,
  }))
  render(<StatementsDatabasePanel onClose={() => {}} embedded />)
  await screen.findByText('Table')
  fireEvent.click(screen.getByText('Table'))
  await screen.findByText('Alpha claim')
}

const claimOrder = () =>
  screen.getAllByRole('row').slice(1).map((r) => /Alpha|Beta/.exec(r.textContent || '')?.[0])

describe('statements table', () => {
  it('shows each paper quote followed at once by its own link, folding long lists', async () => {
    await openTable()
    const cells = screen.getAllByTestId('paper-quote')
    // Row 'b' has four papers: three show, the rest sit behind "show all 4".
    const quotes = cells.map((c) => c.textContent || '')
    expect(quotes.some((q) => q.includes('First quote.') && q.includes('PMC2 ↗'))).toBe(true)
    expect(quotes.some((q) => q.includes('Third quote.') && q.includes('PMC4 ↗'))).toBe(true)
    expect(screen.queryByText(/Fourth quote/)).toBeNull()
    fireEvent.click(screen.getByText('show all 4'))
    const fourth = screen.getByText(/Fourth quote/).closest('[data-testid="paper-quote"]') as HTMLElement
    const link = within(fourth).getByText('PMC5 ↗') as HTMLAnchorElement
    expect(link.getAttribute('href')).toBe('https://europepmc.org/article/PMC/5')
    // The link follows the quote in document order.
    expect(fourth.querySelector('blockquote')!.compareDocumentPosition(link)
      & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('has a Sources column with the number of papers', async () => {
    await openTable()
    expect(screen.getByText('4 papers')).toBeTruthy()
    expect(screen.getByText('1 paper')).toBeTruthy()
  })

  it('marks a paper with no design record as pending, with the plain-language tooltip', async () => {
    await openTable()
    const mark = screen.getByText('study design pending')
    expect(mark.getAttribute('title')).toMatch(/has not been assigned yet/)
  })

  it('sorts on every column, and a second click reverses it', async () => {
    await openTable()
    const headings = ['Code', 'Stance', 'Claim and quotations', 'Sources', 'Study design', 'Relationships', 'Status']
    // Expected first row when ascending, from the fixture: Beta/Alpha.
    const ascFirst: Record<string, string> = {
      'Code': 'Alpha',                  // PS1 before PS2
      'Stance': 'Beta',                 // supporting before contradicting
      'Claim and quotations': 'Alpha',
      'Sources': 'Beta',                // 1 paper before 4
      'Study design': 'Alpha',          // empty before 'Primary research'
      'Relationships': 'Alpha',         // KER 10 before KER 30
      'Status': 'Beta',                 // 'unvalidated' before 'validated'
    }
    for (const h of headings) {
      const btn = screen.getByRole('button', { name: new RegExp(`^${h}`) })
      fireEvent.click(btn)
      expect(claimOrder()[0], `${h} ascending`).toBe(ascFirst[h])
      fireEvent.click(btn)
      expect(claimOrder()[0], `${h} descending`).not.toBe(ascFirst[h])
      await waitFor(() => expect(btn.closest('th')!.getAttribute('aria-sort')).toBe('descending'))
    }
  })
})
