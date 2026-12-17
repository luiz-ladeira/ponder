/**
 * The claim review queue (statement engine P7): a new claim beside the existing
 * statement, confirm or keep separate, and nothing at all when the queue is empty.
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
import ClaimReviewQueue from '../ClaimReviewQueue'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

const ENTRY = {
  id: 'L1', score: 0.8, confidence: 0.9,
  new: { public_id: 'PS2', claim: 'X lowers Y in mice.', pmcid: 'PMC2', quote: 'Y fell after X.', section_xpath: 'body/sec[1]' },
  target: { public_id: 'PS1', claim: 'X reduces Y.', papers: [{ pmcid: 'PMC1', quote: 'X reduced Y.', section_xpath: 'body/sec[2]' }] },
}

describe('ClaimReviewQueue', () => {
  beforeEach(() => { get.mockReset(); post.mockReset() })

  it('shows nothing when the queue is empty', async () => {
    get.mockResolvedValue({ data: { queue: [] } })
    const { container } = render(<ClaimReviewQueue />)
    await waitFor(() => expect(get).toHaveBeenCalled())
    expect(container.textContent).toBe('')
  })

  it('lists the new claim beside the existing statement and confirms', async () => {
    get.mockResolvedValue({ data: { queue: [ENTRY] } })
    post.mockResolvedValue({ data: { ok: true } })
    render(<ClaimReviewQueue />)
    expect(await screen.findByText(/X lowers Y in mice/)).toBeTruthy()
    expect(screen.getByText(/X reduces Y/)).toBeTruthy()
    expect(screen.getByText('PMC1')).toBeTruthy()
    fireEvent.click(screen.getByText('Confirm same'))
    await waitFor(() => expect(post).toHaveBeenCalled())
    expect(post.mock.calls[0][0]).toBe('/api/claim-links/L1/confirm')
  })

  it('keeps a claim separate on reject', async () => {
    get.mockResolvedValue({ data: { queue: [ENTRY] } })
    post.mockResolvedValue({ data: { ok: true } })
    render(<ClaimReviewQueue />)
    fireEvent.click(await screen.findByText('Keep separate'))
    await waitFor(() => expect(post).toHaveBeenCalled())
    expect(post.mock.calls[0][0]).toBe('/api/claim-links/L1/reject')
  })
})
