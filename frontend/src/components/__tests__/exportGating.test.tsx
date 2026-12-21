/**
 * UX-02 and UX-11, the interface halves.
 *
 * *UX-02 accept (component half):* both AOP-Wiki affordances render disabled
 * with the reason for a partial record. The backend half — the two handlers
 * refusing with 409 and the acceptance note stamped on the page — is a
 * separate change in `app.py` and is NOT exercised here. Nothing in this file
 * is evidence that the server refuses anything.
 *
 * *UX-11 accept (component half):* neither affordance carries a literal
 * `download` value.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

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
import { ExportPanel, ReviewCard, kerExportItems } from '../EvaluationPanel'
import ExportMenu from '../ExportMenu'
import {
  explainBlockReason, reasonsToString, useAopWikiExportGate, type AopWikiExportGate,
} from '../useAopWikiExportGate'
import { detailText } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

// The text the server really sends (backend/assessment/export_fitness.py).
const SERVER_REASON =
  "No statement behind this rating has been validated by a person. Ponder's own "
  + 'interface states that human validation is required before any use of its '
  + 'outputs. Axes with zero validated statements: biological_plausibility.'
const REASONS = [explainBlockReason(SERVER_REASON)]
const REFUSED: AopWikiExportGate = {
  allowed: false, reason: reasonsToString(REASONS), reasons: REASONS, checking: false,
}
const ALLOWED: AopWikiExportGate = { allowed: true, reason: '', reasons: [], checking: false }

/** The hook, mounted on its own so its one request can be inspected. */
function GateProbe({ evalId }: { evalId: string }) {
  const gate = useAopWikiExportGate(evalId)
  return (
    <div data-testid="gate">
      {gate.checking ? 'checking' : gate.allowed ? 'allowed' : `refused: ${gate.reason}`}
    </div>
  )
}

beforeEach(() => { get.mockReset() })

describe('the flag comes from the server', () => {
  it('asks the completeness route, which nothing used to call', async () => {
    get.mockResolvedValue({ data: { may_export_aopwiki: true } })
    render(<GateProbe evalId="e-1" />)
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/evaluation/e-1/completeness'))
  })

  it('refuses when the server says the run may not be exported that way', async () => {
    get.mockResolvedValue({ data: {
      may_export_aopwiki: false,
      export_fitness: { block_reasons: [SERVER_REASON] },
    } })
    render(<GateProbe evalId="e-1" />)
    await waitFor(() => expect(screen.getByTestId('gate').textContent)
      .toContain('refused'))
    const text = screen.getByTestId('gate').textContent || ''
    // The server's reason, with the action that clears it...
    expect(text).toContain('validated by a person')
    expect(text).toContain('accept the statements')
    // ...and not the old constant, which told this user to retry unread papers.
    expect(text).not.toContain('partial')
    expect(text).not.toContain('Retry')
  })

  it('leaves the control alone when the check itself fails', async () => {
    get.mockRejectedValue(new Error('network'))
    render(<GateProbe evalId="e-1" />)
    // A status request that did not complete is not evidence that the run is
    // partial. The server refuses the export if it must.
    await waitFor(() => expect(screen.getByTestId('gate').textContent).toBe('allowed'))
  })
})

describe('the header menu affordance', () => {
  const open = (gate: AopWikiExportGate) => {
    render(<ExportMenu items={kerExportItems('e-1', '31', 2, gate)} />)
    fireEvent.click(screen.getByRole('button', { name: /Export/ }))
  }

  it('is refused, with the reason on it, for a partial run', () => {
    open(REFUSED)
    expect(screen.getByTestId('export-aopwiki').getAttribute('aria-disabled')).toBe('true')
    expect(screen.getByTestId('export-disabled-aopwiki').textContent).toContain('validated by a person')
  })

  it('is offered for a run that is not partial', () => {
    open(ALLOWED)
    expect(screen.getByTestId('export-aopwiki').getAttribute('href')).toBe('/api/evaluation/e-1/xml')
  })

  it('carries no literal download name (UX-11)', () => {
    open(ALLOWED)
    expect(screen.getByTestId('export-aopwiki').hasAttribute('download')).toBe(false)
  })

  it('offers PDF, text, log and the bundle beside it, named after the relationship', () => {
    open(REFUSED)
    expect(screen.getByTestId('export-pdf').getAttribute('href')).toBe('/api/evaluation/e-1/report.pdf')
    expect(screen.getByTestId('export-pdf').getAttribute('download')).toBe('KER-31-v2.pdf')
    expect(screen.getByTestId('export-txt').getAttribute('href')).toBe('/api/evaluation/e-1/report')
    expect(screen.getByTestId('export-log').getAttribute('href')).toBe('/api/evaluation/e-1/session-log')
    expect(screen.getByTestId('export-zip').getAttribute('href')).toBe('/api/evaluation/e-1/export.zip')
    expect(screen.getByText('txt, PDF, log and README')).toBeTruthy()
  })
})

describe('the export page affordance', () => {
  it('is refused, with the reason on it, for a partial run', () => {
    render(<ExportPanel evalId="e-1" gate={REFUSED} />)
    const refused = screen.getByTestId('aopwiki-export-refused-panel')
    expect(refused.getAttribute('aria-disabled')).toBe('true')
    expect(refused.textContent).toContain('validated by a person')
  })

  it('leaves the report exports alone, which a partial run may have', () => {
    render(<ExportPanel evalId="e-1" gate={REFUSED} />)
    expect(screen.getByText('Text (.txt)')).toBeDefined()
    expect(screen.getByText('Session log (.txt)')).toBeDefined()
  })

  it('offers the export and names no file itself when the run is complete', () => {
    const { container } = render(<ExportPanel evalId="e-1" gate={ALLOWED} />)
    const zip = container.querySelector('a[href$="/xml"]') as HTMLAnchorElement
    expect(zip).not.toBeNull()
    expect(zip.hasAttribute('download')).toBe(false)
  })

  it('leaves no sample.zip anywhere in the panel', () => {
    const { container } = render(<ExportPanel evalId="e-1" gate={ALLOWED} />)
    expect(container.innerHTML).not.toContain('sample.zip')
  })
})

describe('the server reason is shown, not a stock sentence', () => {
  it('says what to do for an unrated page', () => {
    const r = explainBlockReason('No axis carries a rating, so there is no page to export.')
    expect(r.action).toContain('Re-evaluate')
  })
  it('shows a reason it does not know without inventing an action', () => {
    const r = explainBlockReason('Something new happened.')
    expect(r.headline).toBe('Something new happened.')
    expect(r.action).toBe('')
  })
  it('lists the unblock action on the export page', () => {
    render(<ExportPanel evalId="e-1" gate={REFUSED} />)
    expect(screen.getByTestId('aopwiki-export-refused-panel').textContent)
      .toContain('To unblock')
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
