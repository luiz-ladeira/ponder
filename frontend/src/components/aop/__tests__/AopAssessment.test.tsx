/**
 * Two Handbook invariants that a future contributor will otherwise undo,
 * because in both cases the missing thing looks like an oversight.
 *
 *  §4B — essentiality is rated ONCE for the AOP. The per-key-event evidence
 *        table carries no rating column of any kind. Adding one would put
 *        twelve ratings on the page that the method never produced, and they
 *        would be read, cited and exported as though it had.
 *
 *  §4C — the pathway's weight of evidence is a narrative. There is no
 *        rolled-up High/Moderate/Low, and if the backend ever sends one it is
 *        not drawn: it is reported as a contract violation.
 */
import { describe, expect, it, vi } from 'vitest'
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

import AopAssessment from '../AopAssessment'
import EssentialityBlock from '../EssentialityBlock'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../../../aop/types'

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

function renderAssessment(rec: AopEvaluationRecord = record()) {
  render(
    <AopAssessment
      record={rec}
      onJobStarted={() => undefined}
      onOpenKer={() => undefined}
      canAssess
      canExport
    />,
  )
}

const RATING_WORD = /\b(High|Moderate|Low|Not Specified)\b/

describe('§4B essentiality', () => {
  it('rates the AOP once, outside the per-key-event table', () => {
    const rec = record()
    renderAssessment(rec)
    const block = screen.getByTestId('essentiality-block')
    const table = screen.getByTestId('essentiality-table')
    // The one rating is in the block...
    expect(block.textContent).toContain(rec.essentiality!.confidence)
    // ...and nowhere inside the table.
    expect(table.textContent).not.toMatch(RATING_WORD)
  })

  it('renders NO rating column in the per-key-event evidence table', () => {
    renderAssessment()
    const table = screen.getByTestId('essentiality-table')
    const headers = within(table).getAllByRole('columnheader').map((h) => h.textContent || '')
    expect(headers).toEqual([
      'Key event', 'Study type', 'What was manipulated', 'Observed impact', 'Statements',
    ])
    for (const h of headers) {
      expect(h).not.toMatch(/rating|confidence|weight of evidence|woe/i)
    }
  })

  it('carries one rationale and one uncertainties narrative, both its own', () => {
    const rec = record()
    renderAssessment(rec)
    const block = screen.getByTestId('essentiality-block')
    expect(within(block).getByText('Rationale')).toBeTruthy()
    expect(within(block).getByText('Uncertainties')).toBeTruthy()
    expect(block.textContent).toContain(rec.essentiality!.rationale.slice(0, 40))
    expect(block.textContent).toContain(rec.essentiality!.uncertainties.slice(0, 40))
  })

  it('marks a key event with no essentiality data instead of leaving it blank', () => {
    renderAssessment()
    const row = screen.getByTestId('essentiality-row-ke-889')
    expect(row.textContent).toMatch(/No essentiality data/i)
    expect(row.textContent).toMatch(/unestablished/i)
  })

  it('says so when essentiality has not been derived at all', () => {
    const rec = record()
    rec.essentiality = null
    renderAssessment(rec)
    expect(screen.queryByTestId('essentiality-table')).toBeNull()
    expect(screen.getByText(/has not been derived yet/i)).toBeTruthy()
  })

  it('still draws no rating when a row is handed one it should not have', () => {
    // Belt and braces: the row type has no rating field, so a backend that
    // sends one is sending something the contract does not define. It must not
    // reach the page by accident through a spread.
    const ess = record().essentiality!
    const smuggled = {
      ...ess,
      evidence: ess.evidence.map((e) => ({ ...e, rating: 'High', confidence: 'High' })),
    }
    render(<EssentialityBlock essentiality={smuggled} />)
    expect(screen.getByTestId('essentiality-table').textContent).not.toMatch(RATING_WORD)
  })
})

describe('§4C weight of evidence', () => {
  it('is narrative, with no rolled-up rating', () => {
    renderAssessment()
    const section = screen.getByTestId('aop-topic-aop_weight_of_evidence')
    expect(section.textContent).toContain('SYNTHESIS')
    expect(section.textContent).toContain('Handbook §4C')
    expect(section.textContent).toMatch(/No overall rating is issued/i)
  })

  it('refuses a rating the backend should not have sent, and reports it', () => {
    const rec = record()
    rec.aop_topic_results.aop_weight_of_evidence.rating = 'High'
    renderAssessment(rec)
    const section = screen.getByTestId('aop-topic-aop_weight_of_evidence')
    const alert = within(section).getByRole('alert')
    expect(alert.textContent).toMatch(/not shown/i)
    // The rating itself is not on the page as a pill.
    expect(within(section).queryByTitle(/rating/i)).toBeNull()
  })
})

describe('the derived account says what it is composed from', () => {
  it('counts the assessed relationships, not the total', () => {
    const rec = record()
    renderAssessment(rec)
    const done = rec.ker_links.filter((l) => l.status === 'done').length
    expect(screen.getByText(
      new RegExp(`Derived from ${done} of ${rec.ker_links.length} assessed relationship`),
    )).toBeTruthy()
  })

  it('shows the indirect-linkage caveat in the per-relationship strip', () => {
    renderAssessment()
    const strip = screen.getByLabelText('Per-relationship status')
    expect(strip.textContent).toMatch(/no rating policy for indirect linkage/i)
  })

  it('tags every block with its kind and its Handbook section', () => {
    renderAssessment()
    expect(screen.getByTestId('aop-topic-aop_domain_of_applicability').textContent)
      .toContain('Handbook §4A')
    expect(screen.getByTestId('aop-topic-aop_known_modulating_factors').textContent)
      .toContain('PROSE')
    expect(screen.getByTestId('aop-topic-aop_stressors').textContent)
      .toContain('AOP-Wiki structure')
  })
})
