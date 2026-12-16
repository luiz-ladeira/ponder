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
import { render, screen, waitFor } from '@testing-library/react'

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
import { AopWikiMenuItem, ExportPanel, ReviewCard } from '../EvaluationPanel'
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
  it('is refused, with the reason on it, for a partial run', () => {
    render(<AopWikiMenuItem evalId="e-1" gate={REFUSED} onChoose={() => undefined} />)
    const refused = screen.getByTestId('aopwiki-export-refused')
    expect(refused.getAttribute('aria-disabled')).toBe('true')
    expect(refused.textContent).toContain('validated by a person')
    expect(screen.queryByTestId('aopwiki-export-link')).toBeNull()
  })

  it('is offered for a run that is not partial', () => {
    render(<AopWikiMenuItem evalId="e-1" gate={ALLOWED} onChoose={() => undefined} />)
    expect(screen.getByTestId('aopwiki-export-link').getAttribute('href'))
      .toBe('/api/evaluation/e-1/aopwiki.zip')
  })

  it('carries no literal download name (UX-11)', () => {
    render(<AopWikiMenuItem evalId="e-1" gate={ALLOWED} onChoose={() => undefined} />)
    expect(screen.getByTestId('aopwiki-export-link').hasAttribute('download')).toBe(false)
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
    expect(screen.getByText('Plain text report (.txt)')).toBeDefined()
    expect(screen.getByText('Session log (.txt)')).toBeDefined()
  })

  it('offers the export and names no file itself when the run is complete', () => {
    const { container } = render(<ExportPanel evalId="e-1" gate={ALLOWED} />)
    const zip = container.querySelector('a[href$="/aopwiki.zip"]') as HTMLAnchorElement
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
