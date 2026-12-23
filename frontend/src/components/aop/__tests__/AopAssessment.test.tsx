/**
 * The overall assessment screen: sections 4A to 4E once each, in server order,
 * the one user-triggered essentiality extraction, and the composition strip.
 *
 * The Handbook rules on ratings (one rating, in §4B only) are tested over the
 * section view in HandbookAssessment.test.tsx.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(), post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import axios from 'axios'
import AopAssessment from '../AopAssessment'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import fixtureView from '../../../fixtures/shape/aop_assessment_view.json'
import { type AopEvaluationRecord } from '../../../aop/types'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

function renderAssessment(rec: AopEvaluationRecord = record(), onJobStarted = vi.fn(), canAssess = true) {
  render(<AopAssessment record={rec} onJobStarted={onJobStarted} onOpenKer={() => undefined} canAssess={canAssess} />)
  return onJobStarted
}

beforeEach(() => {
  get.mockReset(); post.mockReset()
  get.mockResolvedValue({ data: JSON.parse(JSON.stringify(fixtureView)) })
})

describe('the sections', () => {
  it('shows 4A to 4E once each, and no second per-topic list, references or applications', async () => {
    renderAssessment()
    const sections = await screen.findAllByTestId('handbook-section')
    expect(sections.map((s) => s.getAttribute('data-section'))).toEqual(['4A', '4B', '4C', '4D', '4E'])
    expect(document.querySelector('[data-testid^="aop-topic-"]')).toBeNull()
    expect(screen.queryByRole('heading', { name: /Potential applications|References/i })).toBeNull()
  })

  it('has no export menu: exporting is on its own page', async () => {
    renderAssessment()
    await screen.findAllByTestId('handbook-section')
    expect(screen.queryByRole('button', { name: /Export/ })).toBeNull()
  })
})

describe('§4B essentiality extraction', () => {
  it('sits in section 4B and explains that it reuses the cited papers', async () => {
    renderAssessment()
    const section = (await screen.findAllByTestId('handbook-section')).find((s) => s.getAttribute('data-section') === '4B')!
    expect(within(section).getByRole('button', { name: 'Extract evidence from the KER papers' })).toBeTruthy()
    expect(section.textContent).toMatch(/already cited by the relationship assessments/)
    expect(section.textContent).toMatch(/only the papers that are not cached/)
  })

  it('runs nothing on load, and starts the job only when pressed', async () => {
    const onJobStarted = renderAssessment()
    await screen.findAllByTestId('handbook-section')
    expect(post).not.toHaveBeenCalled()
    post.mockResolvedValue({ data: { job_id: 'job-9', status: 'queued' } })
    fireEvent.click(screen.getByRole('button', { name: 'Extract evidence from the KER papers' }))
    await waitFor(() => expect(post).toHaveBeenCalledWith(`/api/aop/${record().id}/essentiality/extract`, {}))
    await waitFor(() => expect(onJobStarted).toHaveBeenCalledWith('job-9'))
  })

  it('is disabled without assessment rights', async () => {
    renderAssessment(record(), vi.fn(), false)
    await screen.findAllByTestId('handbook-section')
    expect((screen.getByRole('button', { name: 'Extract evidence from the KER papers' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('reports a refused start', async () => {
    renderAssessment()
    await screen.findAllByTestId('handbook-section')
    post.mockRejectedValue(new Error('No key set'))
    fireEvent.click(screen.getByRole('button', { name: 'Extract evidence from the KER papers' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/No key set|could not be extracted/)
  })
})

describe('the derived account says what it is composed from', () => {
  it('counts the assessed relationships, not the total', async () => {
    const rec = record()
    renderAssessment(rec)
    const done = rec.ker_links.filter((l) => l.status === 'done').length
    expect(screen.getByText(
      new RegExp(`Derived from ${done} of ${rec.ker_links.length} assessed relationship`),
    )).toBeTruthy()
    await screen.findAllByTestId('handbook-section')
  })

  it('shows each relationship in the strip as its KER button only, with no rating', async () => {
    const onOpenKer = vi.fn()
    const rec = record()
    render(<AopAssessment record={rec} onJobStarted={vi.fn()} onOpenKer={onOpenKer} canAssess />)
    const strip = screen.getByLabelText('Relationships this assessment is composed from')
    const buttons = within(strip).getAllByRole('button')
    expect(buttons).toHaveLength(rec.ker_links.length)
    buttons.forEach((b, i) => {
      expect(b.textContent).toMatch(new RegExp(`^KER ${rec.ker_links[i].ker_id}(non-adjacent)?$`))
    })
    fireEvent.click(buttons[0])
    expect(onOpenKer).toHaveBeenCalledWith(rec.ker_links[0].ker_id)
    await screen.findAllByTestId('handbook-section')
  })

  it('shows the non-adjacency note in the per-relationship strip', async () => {
    renderAssessment()
    expect(screen.getByLabelText('Relationships this assessment is composed from').textContent).toMatch(/non-adjacent in this AOP/i)
    await screen.findAllByTestId('handbook-section')
  })
})
