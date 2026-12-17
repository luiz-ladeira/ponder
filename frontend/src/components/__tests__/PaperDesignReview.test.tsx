/**
 * The study-design review list (statement engine P4): the sentence beside three
 * dropdowns, and a one-click confirmation that sends only what was changed.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import PaperDesignReview from '../PaperDesignReview'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

const OPTIONS = {
  record_type: [{ code: 'PRI', label: 'Primary research' }, { code: 'SYS', label: 'Systematic review' }],
  system: [{ code: 'HUM', label: 'Human' }, { code: 'UNC', label: 'Unclear' }],
  design: [{ code: 'COH', label: 'Cohort' }, { code: 'NA', label: 'Not applicable' }],
}
const PAPER = {
  pmcid: 'PMC10', record_type: 'PRI', system: 'UNC', design: 'NA',
  design_status: 'unverified', design_quote: 'Participants were followed for ten years.',
}

describe('PaperDesignReview', () => {
  beforeEach(() => { get.mockReset(); post.mockReset() })

  it('shows nothing when no paper needs a check', async () => {
    get.mockResolvedValue({ data: { papers: [], options: OPTIONS } })
    const { container } = render(<PaperDesignReview />)
    await waitFor(() => expect(get).toHaveBeenCalled())
    expect(container.textContent).toBe('')
  })

  it('lists the sentence beside three dropdowns and confirms with one click', async () => {
    get.mockResolvedValue({ data: { papers: [PAPER], options: OPTIONS } })
    post.mockResolvedValue({ data: { ok: true } })
    render(<PaperDesignReview />)
    expect(await screen.findByText('Participants were followed for ten years.')).toBeTruthy()
    expect(screen.getAllByRole('combobox')).toHaveLength(3)
    fireEvent.change(screen.getByLabelText('System studied'), { target: { value: 'HUM' } })
    fireEvent.change(screen.getByLabelText('Design'), { target: { value: 'COH' } })
    fireEvent.click(screen.getByText('Confirm'))
    await waitFor(() => expect(post).toHaveBeenCalled())
    expect(post.mock.calls[0][0]).toBe('/api/admin/papers/PMC10/confirm')
    expect(post.mock.calls[0][1]).toEqual({ system: 'HUM', design: 'COH' })
  })

  it('a plain click confirms the row as shown', async () => {
    get.mockResolvedValue({ data: { papers: [PAPER], options: OPTIONS } })
    post.mockResolvedValue({ data: { ok: true } })
    render(<PaperDesignReview />)
    fireEvent.click(await screen.findByText('Confirm'))
    await waitFor(() => expect(post).toHaveBeenCalled())
    expect(post.mock.calls[0][1]).toEqual({})
  })
})
