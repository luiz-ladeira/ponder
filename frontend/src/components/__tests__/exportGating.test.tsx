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
import { AopWikiMenuItem, ExportPanel } from '../EvaluationPanel'
import {
  PARTIAL_EXPORT_REASON, useAopWikiExportGate, type AopWikiExportGate,
} from '../useAopWikiExportGate'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

const REFUSED: AopWikiExportGate = {
  allowed: false, reason: PARTIAL_EXPORT_REASON, checking: false,
}
const ALLOWED: AopWikiExportGate = { allowed: true, reason: '', checking: false }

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
    get.mockResolvedValue({ data: { may_export_aopwiki: false } })
    render(<GateProbe evalId="e-1" />)
    await waitFor(() => expect(screen.getByTestId('gate').textContent)
      .toContain('refused'))
    expect(screen.getByTestId('gate').textContent).toContain('accept the run')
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
    expect(refused.textContent).toContain('This run is partial')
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
    expect(refused.textContent).toContain('This run is partial')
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
