/** The overview: OECD disclaimer only here, an editable development strategy, and the draft guard. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(), post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import axios from 'axios'
import AopOverview, { oecdDisclaimer } from '../AopOverview'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../../../aop/types'

const post = axios.post as unknown as ReturnType<typeof vi.fn>
const put = axios.put as unknown as ReturnType<typeof vi.fn>

function record(allDone = true): AopEvaluationRecord {
  const rec = JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
  rec.aop_id = '42'
  if (allDone) rec.ker_links.forEach((l) => { l.status = 'done' })
  return rec
}

function renderOverview(rec = record(), onChanged = vi.fn()) {
  render(<AopOverview record={rec} canEdit onChanged={onChanged} />)
  return onChanged
}

beforeEach(() => { post.mockReset(); put.mockReset() })

describe('the strategy controls', () => {
  it('labels the textarea and ties the disabled Draft button to its sign', () => {
    renderOverview(record(false))
    expect(screen.getByLabelText('Development strategy').tagName).toBe('TEXTAREA')
    const draft = screen.getByRole('button', { name: /Draft from KER assessments/ })
    expect((draft as HTMLButtonElement).disabled).toBe(true)
    const sign = document.getElementById(draft.getAttribute('aria-describedby')!)
    expect(sign?.textContent).toMatch(/every relationship assessed first/)
  })
})

describe('the OECD disclaimer', () => {
  it('states the status and the project once, on this page', () => {
    const rec = record()
    renderOverview(rec)
    expect(screen.getByTestId('oecd-disclaimer').textContent).toBe(
      `These assessments are based on the pathway structure of AOP 42, which has OECD status ${rec.status!.oecd_status} under project ${rec.oecd_project}.`)
    expect(screen.queryByText(/OECD project 1\.12/)).toBeNull()
  })

  it('leaves out the part the record lacks, and says nothing for an authored AOP', () => {
    const noProject = record(); noProject.oecd_project = null
    expect(oecdDisclaimer(noProject)).toMatch(/which has OECD status [^.]+\.$/)
    const noStatus = record(); noStatus.status = null
    expect(oecdDisclaimer(noStatus)).toMatch(/OECD project 1\.12\.$/)
    const neither = record(); neither.status = null; neither.oecd_project = null
    expect(oecdDisclaimer(neither)).toBe('')
    const own = record(); own.origin = 'user'; own.aop_id = 'user:abc'
    expect(oecdDisclaimer(own)).toBe('')
  })
})

describe('the page content', () => {
  it('has no coaches, references, point of contact, contributors or wiki link', () => {
    renderOverview()
    for (const word of [/Coaches/, /References/, /Point of contact/, /Contributors/, /Open in AOP-Wiki/]) {
      expect(screen.queryByText(word)).toBeNull()
    }
    expect(screen.getByRole('region', { name: 'Graphical representation' })).toBeTruthy()
    expect(screen.getByTestId('pathway-diagram').querySelector('svg')).toBeTruthy()
  })
})

describe('the development strategy', () => {
  it('saves what the author typed, then asks for the record again', async () => {
    put.mockResolvedValue({ data: {} })
    const onChanged = renderOverview()
    fireEvent.change(screen.getByLabelText('Development strategy'), { target: { value: 'My plan' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(put).toHaveBeenCalledWith(
      '/api/aop/' + record().id + '/overview', { development_strategy: 'My plan' }))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
  })

  it('cannot be drafted while a relationship is unassessed, and says why', () => {
    renderOverview(record(false))
    const button = screen.getByRole('button', { name: 'Draft from KER assessments' }) as HTMLButtonElement
    expect(button.disabled).toBe(true)
    expect(screen.getByText('Drafting needs every relationship assessed first.')).toBeTruthy()
  })

  it('drafts when all are assessed, labels it a model draft until edited', async () => {
    post.mockResolvedValue({ data: { development_strategy: 'Drafted text', development_strategy_origin: 'model_draft' } })
    renderOverview()
    expect(screen.queryByText('Drafting needs every relationship assessed first.')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Draft from KER assessments' }))
    expect(await screen.findByTestId('model-draft-label')).toBeTruthy()
    expect((screen.getByLabelText('Development strategy') as HTMLTextAreaElement).value).toBe('Drafted text')
    fireEvent.change(screen.getByLabelText('Development strategy'), { target: { value: 'Drafted text, edited' } })
    expect(screen.queryByTestId('model-draft-label')).toBeNull()
  })

  it('shows the message of a 409', async () => {
    post.mockRejectedValue({ response: { status: 409, data: { detail: 'Assess KER 1688 first.' } } })
    renderOverview()
    fireEvent.click(screen.getByRole('button', { name: 'Draft from KER assessments' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/Assess KER 1688 first/)
  })
})
