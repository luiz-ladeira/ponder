/**
 * Cancellation, on the three surfaces that report a relationship's state.
 *
 * The backend lane makes cancel actually stop the run. This half is that a
 * cancelled relationship is told the truth about: it does not sit as pending
 * for ever, and it is not shown as failed — a run the reader stopped and a run
 * that broke are different events, and only one of them is worth reporting.
 *
 * The fourth case is a status this frontend has never heard of. It is shown as
 * unrecognised, with the word that arrived, rather than folded into pending:
 * a finished or running relationship displayed as "not assessed" is a false
 * statement about the run.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(() => new Promise(() => undefined)),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import AopPathway from '../AopPathway'
import AopRail from '../AopRail'
import AopAssessment from '../AopAssessment'
import { normaliseRecord } from '../../../aop/api'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord, type KerLinkStatus } from '../../../aop/types'
import { type NavSection } from '../../SideNav'

const put = axios.put as unknown as ReturnType<typeof vi.fn>
const SECTIONS = [{ key: 'tailored', label: 'Tailored assessment' }] as NavSection[]

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

/** The fixture with one relationship forced to a status. */
function withStatus(kerId: string, status: KerLinkStatus, raw?: string): AopEvaluationRecord {
  const rec = record()
  const link = rec.ker_links.find((l) => l.ker_id === kerId)!
  link.status = status
  link.status_raw = raw ?? status
  if (status === 'failed') link.error = 'The retrieval step returned no full texts.'
  return rec
}

beforeEach(() => { put.mockReset(); put.mockResolvedValue({ data: record() }) })

describe('the status vocabulary arrives from the backend, unguessed', () => {
  it('keeps the five words it knows', () => {
    const rec = normaliseRecord({
      ker_links: [
        { ker_id: 'a', status: 'pending' }, { ker_id: 'b', status: 'running' },
        { ker_id: 'c', status: 'done' }, { ker_id: 'd', status: 'failed' },
        { ker_id: 'e', status: 'cancelled' },
      ],
    } as unknown as AopEvaluationRecord)
    expect(rec.ker_links.map((l) => l.status))
      .toEqual(['pending', 'running', 'done', 'failed', 'cancelled'])
  })

  it('calls a word it does not know unknown, not pending, and keeps the word', () => {
    const rec = normaliseRecord({
      ker_links: [{ ker_id: 'a', status: 'queued' }, { ker_id: 'b' }],
    } as unknown as AopEvaluationRecord)
    expect(rec.ker_links[0].status).toBe('unknown')
    expect(rec.ker_links[0].status_raw).toBe('queued')
    expect(rec.ker_links[1].status).toBe('unknown')
  })
})

describe('the relationship table', () => {
  it('shows a cancelled relationship as cancelled, not as pending', () => {
    render(
      <AopPathway
        record={withStatus('1689', 'cancelled')}
        onRecordChange={() => undefined}
        onOpenKer={() => undefined}
        onEvaluateKer={() => undefined}
        canAssess
      />,
    )
    const row = screen.getByTestId('ker-row-1689')
    expect(within(row).getByText('cancelled')).toBeTruthy()
    expect(within(row).queryByText('not assessed')).toBeNull()
    expect(row.textContent).toMatch(/stopped before it finished/i)
  })

  it('tells a cancelled relationship apart from a failed one', () => {
    render(
      <AopPathway
        record={withStatus('1688', 'failed')}
        onRecordChange={() => undefined}
        onOpenKer={() => undefined}
        onEvaluateKer={() => undefined}
        canAssess
      />,
    )
    const failed = screen.getByTestId('ker-row-1688')
    const cancelled = screen.getByTestId('ker-row-1689')
    expect(within(failed).getByText('failed')).toBeTruthy()
    expect(within(cancelled).getByText('cancelled')).toBeTruthy()
    // Different words, different pills, and the failure carries its reason.
    expect(failed.textContent).toMatch(/returned no full texts/)
    expect(cancelled.textContent).not.toMatch(/returned no full texts/)
  })

  it('offers a fresh run on a cancelled relationship', () => {
    render(
      <AopPathway
        record={withStatus('1689', 'cancelled')}
        onRecordChange={() => undefined}
        onOpenKer={() => undefined}
        onEvaluateKer={() => undefined}
        canAssess
      />,
    )
    expect(within(screen.getByTestId('ker-row-1689')).getByText('Assess again')).toBeTruthy()
  })

  it('reports an unrecognised status as unrecognised, with the word that arrived', () => {
    render(
      <AopPathway
        record={withStatus('1687', 'unknown', 'queued')}
        onRecordChange={() => undefined}
        onOpenKer={() => undefined}
        onEvaluateKer={() => undefined}
        canAssess
      />,
    )
    const row = screen.getByTestId('ker-row-1687')
    expect(row.textContent).toMatch(/status not recognised: queued/)
    expect(within(row).queryByText('not assessed')).toBeNull()
  })
})

describe('the rail', () => {
  function renderRail(rec: AopEvaluationRecord, selected: string) {
    render(
      <AopRail
        record={rec}
        screen="pathway"
        onScreen={() => undefined}
        selectedKerId={selected}
        onSelectKer={() => undefined}
        kerSections={SECTIONS}
        kerSection="tailored"
        onKerSection={() => undefined}
        width={260}
        onLeave={() => undefined}
        onNewAop={() => undefined}
      />,
    )
  }

  it('does not tell the reader a cancelled relationship has not been run yet', () => {
    renderRail(withStatus('1689', 'cancelled'), '1689')
    expect(screen.getByText('cancelled')).toBeTruthy()
    expect(screen.queryByText(/not assessed yet/i)).toBeNull()
    expect(screen.getByText(/cancelled before it finished/i)).toBeTruthy()
  })

  it('says a failed relationship failed, and why', () => {
    renderRail(withStatus('1688', 'failed'), '1688')
    expect(screen.getByText(/the run failed/i).textContent)
      .toMatch(/returned no full texts/)
  })

  it('does not claim to know what an unrecognised status means', () => {
    renderRail(withStatus('1687', 'unknown', 'queued'), '1687')
    expect(screen.getByText(/does not recognise/i).textContent).toMatch(/"queued"/)
  })
})

describe('the per-relationship strip', () => {
  it('distinguishes cancelled from failed and from pending', () => {
    const rec = withStatus('1689', 'cancelled')
    const failed = rec.ker_links.find((l) => l.ker_id === '1688')!
    failed.status = 'failed'
    render(
      <AopAssessment
        record={rec}
        onJobStarted={() => undefined}
        onOpenKer={() => undefined}
        canAssess
        canExport
      />,
    )
    const strip = screen.getByLabelText('Per-relationship status')
    expect(within(strip).getByText('cancelled')).toBeTruthy()
    expect(within(strip).getByText('failed')).toBeTruthy()
    expect(within(strip).getAllByText('not assessed').length).toBeGreaterThan(0)
  })
})
