/**
 * UX-11 and the export affordances, the interface halves.
 *
 * Ponder offers no AOP-Wiki export: the menu and the export page list the
 * report, text, log and bundle, and none carries a literal `download` name for
 * a file the server names.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import { ExportPanel, ReviewCard, kerExportItems } from '../EvaluationPanel'
import ExportMenu from '../ExportMenu'
import { detailText } from '../../session'

describe('the header menu affordance', () => {
  const open = () => {
    render(<ExportMenu items={kerExportItems('e-1', '31', 2)} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
  }

  it('offers PDF, text, log and the bundle, named after the relationship', () => {
    open()
    expect(screen.getByTestId('export-pdf').getAttribute('href')).toBe('/api/evaluation/e-1/report.pdf')
    expect(screen.getByTestId('export-pdf').getAttribute('download')).toBe('KER-31-v2.pdf')
    expect(screen.getByTestId('export-txt').getAttribute('href')).toBe('/api/evaluation/e-1/report')
    expect(screen.getByTestId('export-log').getAttribute('href')).toBe('/api/evaluation/e-1/session-log')
    expect(screen.getByTestId('export-zip').getAttribute('href')).toBe('/api/evaluation/e-1/export.zip')
    expect(screen.getByText('txt, PDF, log and README')).toBeTruthy()
  })
})

describe('the export page affordance', () => {
  it('lists the report exports', () => {
    render(<ExportPanel evalId="e-1" />)
    expect(screen.getByText('Text (.txt)')).toBeDefined()
    expect(screen.getByText('Session log (.txt)')).toBeDefined()
  })

  it('leaves no sample.zip anywhere in the panel', () => {
    const { container } = render(<ExportPanel evalId="e-1" />)
    expect(container.innerHTML).not.toContain('sample.zip')
  })
})

describe('blobError detail text (EFE-03)', () => {
  it('reads the reasons of a structured detail, not [object Object]', () => {
    const t = detailText({ error: 'export_refused', reasons: ['A.', 'B.'], export_fitness: {} })
    expect(t).toBe('A. B.')
  })
  it('keeps a plain string and handles validation arrays', () => {
    expect(detailText('Nope')).toBe('Nope')
    expect(detailText([{ msg: 'bad field' }])).toBe('bad field')
    expect(detailText({ a: 1 })).toBe('')
  })
})

describe('the findings list (EFE-05, EFE-04)', () => {
  const mk = (n: number, sev: string, q = 'scope') =>
    Array.from({ length: n }, (_, i) => ({
      question: q, subject: 'x', finding: `${sev}-${i}`, quote: '', severity: sev,
    }))
  const review = (over = {}) => ({
    id: 'r', scope: 'all', model: 'm', no_findings: false,
    created_at: '2026-01-01T00:00:00Z',
    findings: [...mk(40, 'advisory'), ...mk(3, 'blocking', 'traceability')], ...over,
  })
  it('counts the severities and puts blocking findings first', () => {
    render(<ReviewCard review={review()} statements={[]} />)
    expect(screen.getByTestId('review-summary').textContent).toContain('43 findings')
    expect(screen.getByTestId('review-summary').textContent).toContain('3 blocking')
    const items = screen.getAllByRole('listitem').filter((l) => /-\d/.test(l.textContent || ''))
    expect(items[0].textContent).toContain('blocking-0')
    expect(items.length).toBe(25)
  })
  it('withholds the all-clear when calls failed', () => {
    render(<ReviewCard review={review({ findings: [], no_findings: true,
      calls_attempted: 4, calls_failed: 4 })} statements={[]} />)
    expect(screen.getByRole('alert').textContent).toContain('4 of 4')
    expect(screen.queryByText(/No findings were recorded/)).toBeNull()
  })
})
