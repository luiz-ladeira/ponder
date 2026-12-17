/**
 * The console's AOP tab (NU-06).
 *
 * The clauses: the row count equals the API's, and Open lands on that
 * record's assessment screen. Plus the one property the task names in its
 * action — a status chip that is not colour-only.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'

const get = vi.fn()

vi.mock('axios', () => {
  const instance = {
    get: (...args: unknown[]) => get(...args),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import AopAssessmentsPanel, { progressLabel, readinessLabel, readinessState } from '../AopAssessmentsPanel'

const ROWS = [
  { id: 'aop-eval-1', aop_id: '42', title: 'CYP17 inhibition leading to infertility',
    version: 1, created_at: '2026-12-01T10:00:00Z', n_kers: 6, n_done: 4,
    export_ready: false, export_blockers: ['2 relationship(s) are not assessed (1688, 1689).'] },
  { id: 'aop-eval-2', aop_id: '150', title: 'Thyroid peroxidase inhibition',
    version: 2, created_at: '2026-11-02T10:00:00Z', n_kers: 3, n_done: 3,
    project_id: 'pj-2', project_name: 'Thyroid project',
    export_ready: true, export_blockers: [] },
  { id: 'aop-eval-3', aop_id: 'user:ab12', title: 'A pathway drafted here',
    version: 1, created_at: '2026-10-03T10:00:00Z', n_kers: 0, n_done: 0,
    origin: 'user', export_ready: false, export_blockers: ['It has no relationships.'] },
]

describe('the row count equals the API\u2019s', () => {
  it('draws one row per record the API returned', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    expect(screen.getAllByTestId('aop-row')).toHaveLength(ROWS.length)
    expect(screen.getByTestId('aop-row-count').textContent)
      .toContain(`${ROWS.length} assessments in ${ROWS.length} AOPs`)
  })

  it('fetches the list when it is not supplied', async () => {
    get.mockResolvedValueOnce({ data: ROWS })
    render(<AopAssessmentsPanel />)
    expect(await screen.findAllByTestId('aop-row')).toHaveLength(3)
    expect(get).toHaveBeenCalledWith('/api/aops')
  })

  it('says how many of how many are shown when a filter hides rows', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    fireEvent.change(screen.getByLabelText('Filter AOPs'),
      { target: { value: 'thyroid' } })
    expect(screen.getAllByTestId('aop-row')).toHaveLength(1)
    expect(screen.getByTestId('aop-row-count').textContent).toContain('1 of 3')
  })

  it('sorts without losing or inventing a row', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    fireEvent.click(screen.getByText('AOP number'))
    expect(screen.getAllByTestId('aop-row')).toHaveLength(3)
    fireEvent.click(screen.getByText('Table'))
    fireEvent.click(screen.getByText('Project'))
    expect(screen.getAllByTestId('aop-row')).toHaveLength(3)
  })
})

describe('Open lands on that record\u2019s assessment screen', () => {
  it('links to #/aop/<id>, one per row', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    fireEvent.click(screen.getByText('Table'))
    const links = screen.getAllByText('Open')
    expect(links.map((a) => a.getAttribute('href'))).toEqual([
      '#/aop/aop-eval-1', '#/aop/aop-eval-2', '#/aop/aop-eval-3',
    ])
  })

  it('hands the id to the caller as well, for a console that keeps state', () => {
    const opened: string[] = []
    render(<AopAssessmentsPanel rows={ROWS}
                                onOpen={(row) => opened.push(`${row.id}@${row.project_id}`)} />)
    fireEvent.click(screen.getByText('Table'))
    fireEvent.click(screen.getAllByText('Open')[1])
    expect(opened).toEqual(['aop-eval-2@pj-2'])
  })
})

describe('the status chip is not colour-only', () => {
  it('writes the progress in the chip', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    const rows = screen.getAllByTestId('aop-row')
    expect(within(rows[0]).getByText('4/6 assessed')).toBeTruthy()
    expect(within(rows[1]).getByText('all 3 assessed')).toBeTruthy()
    expect(within(rows[2]).getByText('no relationships')).toBeTruthy()
  })

  it('writes the export readiness in the chip', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    const rows = screen.getAllByTestId('aop-row')
    expect(within(rows[0]).getByText('not export ready')).toBeTruthy()
    expect(within(rows[1]).getByText('export ready')).toBeTruthy()
  })

  it('states what it means when the API did not say', () => {
    const row = { ...ROWS[0], export_ready: undefined }
    expect(readinessLabel(row as never)).toBe('readiness not reported')
    expect(progressLabel({ ...ROWS[0], n_done: 0 })).toBe('0/6 assessed')
  })
})

describe('readiness when the list route sends no verdict', () => {
  const base = { ...ROWS[0], export_ready: undefined, export_blockers: undefined } as never
  it('derives the blocker the counts prove', () => {
    const r = readinessState({ ...(base as object), n_kers: 6, n_done: 4 } as never)
    expect(r.label).toBe('not export ready')
    expect(r.blockers[0]).toMatch(/2 relationship/)
  })
  it('does not claim ready when only the counts pass', () => {
    const r = readinessState({ ...(base as object), n_kers: 3, n_done: 3 } as never)
    expect(r.label).not.toBe('export ready')
  })
})

describe('an authored AOP is not printed as an AOP-Wiki number', () => {
  it('says it was authored here', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    expect(screen.getByText('Authored here')).toBeTruthy()
    expect(screen.queryByText('AOP user:ab12')).toBeNull()
  })
})

describe('the same row actions as the KER tab', () => {
  it('offers Open, PDF, TXT and Log on every version, and Edit to an administrator only', () => {
    const { unmount } = render(<AopAssessmentsPanel rows={ROWS} />)
    fireEvent.click(screen.getByText('Table'))
    const row = screen.getAllByTestId('aop-row')[0]
    for (const label of ['Open', 'PDF', 'TXT', 'Log']) expect(within(row).getByText(label)).toBeTruthy()
    expect(within(row).queryByText('Edit')).toBeNull()
    expect(within(row).getByText('PDF').getAttribute('href')).toBe('/api/aop/aop-eval-1/report?format=html')
    expect(within(row).getByText('Log').getAttribute('href')).toBe('/api/aop/aop-eval-1/session-log')
    unmount()
    render(<AopAssessmentsPanel rows={ROWS} isAdmin projects={[{ id: 'pj-2', name: 'Thyroid project' }]} />)
    fireEvent.click(screen.getByText('Table'))
    expect(within(screen.getAllByTestId('aop-row')[0]).getByText('Edit')).toBeTruthy()
  })

  it('has the KER tab\u2019s cards: folded by default, opened by the header', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    expect(screen.queryByText('PDF')).toBeNull()
    fireEvent.click(screen.getAllByRole('button', { name: /AOP 42/ })[0])
    expect(screen.getByText('PDF')).toBeTruthy()
  })
})

describe('the page has the elements of the KER page', () => {
  it('has the title, the summary line, the search and the view switch', () => {
    render(<AopAssessmentsPanel rows={ROWS} />)
    expect(screen.getByText('Adverse Outcome Pathways')).toBeTruthy()
    expect(screen.getByLabelText('Filter AOPs')).toBeTruthy()
    expect(screen.getByText('Cards')).toBeTruthy()
    expect(screen.getByText('Order by')).toBeTruthy()
  })
})
