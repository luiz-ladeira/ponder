/**
 * P-11 — a refused cancel must recover.
 *
 * The defect was not that cancelling could fail; it was that failing was
 * invisible and terminal. The request went out through a bare window fetch
 * with no bearer token, the 401 was swallowed by an empty catch, and the
 * button stayed disabled at 'Cancelling…' while the run carried on spending
 * the caller's API credit.
 *
 * So this pins the two halves of the fix that can be pinned without a server:
 * the request goes through the authenticated axios client, and a refusal
 * leaves the reader with the server's own words and a button they can press
 * again. Whether the backend then actually marks the job `cancelled` is a live
 * check; it is not something a component test can claim.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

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
import JobProgress from '../JobProgress'

const post = axios.post as unknown as ReturnType<typeof vi.fn>

function renderJob() {
  return render(
    <JobProgress jobId="job-7" attempt={1} onDone={() => undefined} onRetry={() => undefined} />,
  )
}

describe('P-11 cancel', () => {
  beforeEach(() => { post.mockReset() })

  it('cancels through the authenticated client, not a bare fetch', async () => {
    post.mockResolvedValue({ data: { status: 'cancelled' } })
    renderJob()
    fireEvent.click(screen.getByRole('button', { name: /kill session/i }))
    await waitFor(() => expect(post).toHaveBeenCalledWith('/api/jobs/job-7/cancel'))
  })

  it("shows the server's refusal and re-enables the button", async () => {
    post.mockRejectedValue({ response: { status: 401, data: { detail: 'Not authenticated' } } })
    renderJob()
    const button = screen.getByRole('button', { name: /kill session/i })
    fireEvent.click(button)

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Not authenticated')

    // The whole point of the item: it does not latch.
    await waitFor(() => {
      const again = screen.getByRole('button', { name: /kill session/i }) as HTMLButtonElement
      expect(again.disabled).toBe(false)
    })
    expect(screen.queryByText(/Cancelling…/)).toBeNull()
  })

  it('falls back to its own words when the server sends none', async () => {
    post.mockRejectedValue(new Error('Network Error'))
    renderJob()
    fireEvent.click(screen.getByRole('button', { name: /kill session/i }))
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toMatch(/Network Error|could not be stopped/)
    const button = screen.getByRole('button', { name: /kill session/i }) as HTMLButtonElement
    expect(button.disabled).toBe(false)
  })
})
