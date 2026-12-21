/** The evidence page groups statements by relationship; validation goes to the owning assessment. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(), post: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import axios from 'axios'
import AopEvidence from '../AopEvidence'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

const row = (id: string, extra: Record<string, unknown>) => ({
  id, claim: `Claim ${id}`, status: 'pending', supports: true, stance: 'supports',
  span: { pmcid: 'PMC1', verbatim_quote: 'quote', section_xpath: '' }, ...extra,
})
const ROWS = [
  row('s1', { evaluation_id: 'e1', ker_id: '10', owner: 'ker' }),
  row('s2', { evaluation_id: 'e2', ker_id: '11', owner: 'ker' }),
  row('s3', { evaluation_id: null, ker_id: '', owner: 'aop' }),
]

beforeEach(() => {
  get.mockReset(); post.mockReset()
  get.mockResolvedValue({ data: ROWS })
  post.mockResolvedValue({ data: {} })
})

describe('AopEvidence', () => {
  it('groups statements by relationship and puts the AOP own ones last', async () => {
    render(<AopEvidence aopEvalId="a1" canValidate />)
    await screen.findByTestId('evidence-group-10')
    expect(get).toHaveBeenCalledWith('/api/aop/a1/statements')
    const groups = screen.getAllByTestId(/^evidence-group-/).map((g) => g.getAttribute('data-testid'))
    expect(groups).toEqual(['evidence-group-10', 'evidence-group-11', 'evidence-group-aop'])
  })

  it('posts a decision to the evaluation that owns the statement', async () => {
    render(<AopEvidence aopEvalId="a1" canValidate />)
    const group = await screen.findByTestId('evidence-group-11')
    fireEvent.click(within(group).getByRole('button', { name: 'Accept' }))
    await waitFor(() => expect(post).toHaveBeenCalledWith('/api/evaluation/e2/validate',
      { statement_id: 's2', action: 'accepted' }))
  })

  it('shows an AOP own statement read-only with a note', async () => {
    render(<AopEvidence aopEvalId="a1" canValidate />)
    const group = await screen.findByTestId('evidence-group-aop')
    expect(within(group).queryByRole('button', { name: 'Accept' })).toBeNull()
    expect(group.textContent).toMatch(/to read only/)
  })

  it('offers no decision buttons without the right to validate', async () => {
    render(<AopEvidence aopEvalId="a1" canValidate={false} />)
    await screen.findByTestId('evidence-group-10')
    expect(screen.queryByRole('button', { name: 'Accept' })).toBeNull()
  })

  it('says so when there are no statements', async () => {
    get.mockResolvedValue({ data: [] })
    render(<AopEvidence aopEvalId="a1" canValidate />)
    expect(await screen.findByText(/No statements yet/)).toBeTruthy()
  })
})
