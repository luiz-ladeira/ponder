/**
 * After a cancel the page must learn the run has ended: the stream stays open,
 * the job state is read, and `onCancelled` is called once.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

const stream = vi.hoisted(() => ({ close: vi.fn(), es: null as null | { onmessage?: (e: { data: string }) => void; onopen?: () => void; onerror?: () => void; close: () => void } }))
vi.mock('../../session', () => ({
  openStream: vi.fn(async () => {
    stream.es = { close: stream.close }
    return stream.es
  }),
  apiError: (_e: unknown, fallback: string) => fallback,
}))

import axios from 'axios'
import JobProgress from '../JobProgress'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

describe('JobProgress cancelled', () => {
  beforeEach(() => {
    get.mockReset(); post.mockReset(); stream.close.mockReset(); stream.es = null
    get.mockImplementation((url: string) =>
      Promise.resolve({ data: url.includes('/api/jobs/') ? { status: 'cancelled' } : {} }))
    post.mockResolvedValue({ data: { ok: true } })
  })

  it('shows cancelled and calls onCancelled once after a successful cancel, keeping the stream open', async () => {
    const onCancelled = vi.fn()
    render(<JobProgress jobId="job-9" attempt={1} onDone={() => undefined} onCancelled={onCancelled} />)
    await waitFor(() => expect(stream.es).not.toBeNull())
    fireEvent.click(screen.getByRole('button', { name: /^cancel/i }))
    await waitFor(() => expect(screen.getByText(/Session killed/)).toBeTruthy())
    expect(onCancelled).toHaveBeenCalledTimes(1)
    // The late [CANCELLED] event must not call it a second time.
    stream.es!.onmessage?.({ data: '[CANCELLED]' })
    expect(onCancelled).toHaveBeenCalledTimes(1)
  })

  it('does not close the stream between the cancel request and the answer', async () => {
    get.mockImplementation(() => new Promise(() => undefined))
    render(<JobProgress jobId="job-9" attempt={1} onDone={() => undefined} />)
    await waitFor(() => expect(stream.es).not.toBeNull())
    fireEvent.click(screen.getByRole('button', { name: /^cancel/i }))
    await waitFor(() => expect(post).toHaveBeenCalled())
    expect(stream.close).not.toHaveBeenCalled()
  })

  it('reads [CANCELLED] from the stream', async () => {
    get.mockImplementation(() => new Promise(() => undefined))
    const onCancelled = vi.fn()
    render(<JobProgress jobId="job-9" attempt={1} onDone={() => undefined} onCancelled={onCancelled} />)
    await waitFor(() => expect(stream.es).not.toBeNull())
    stream.es!.onmessage?.({ data: '[CANCELLED]' })
    await waitFor(() => expect(onCancelled).toHaveBeenCalledTimes(1))
  })

  it('keeps one stream when the parent re-renders with new callbacks', async () => {
    const { openStream } = await import('../../session')
    get.mockImplementation(() => new Promise(() => undefined))
    const { rerender } = render(<JobProgress jobId="job-9" attempt={1} onDone={() => undefined} />)
    await waitFor(() => expect(stream.es).not.toBeNull())
    const calls = (openStream as unknown as ReturnType<typeof vi.fn>).mock.calls.length
    rerender(<JobProgress jobId="job-9" attempt={1} onDone={() => undefined} onCancelled={() => undefined} />)
    expect((openStream as unknown as ReturnType<typeof vi.fn>).mock.calls.length).toBe(calls)
  })

  it('stops the spinner of the stage that was running', async () => {
    get.mockImplementation(() => new Promise(() => undefined))
    const { container } = render(<JobProgress jobId="job-9" attempt={1} onDone={() => undefined} />)
    await waitFor(() => expect(stream.es).not.toBeNull())
    stream.es!.onmessage?.({ data: '[STEP] search running' })
    await waitFor(() => expect(container.querySelector('[class*="spinnerSm"]')).not.toBeNull())
    stream.es!.onmessage?.({ data: '[CANCELLED]' })
    await waitFor(() => expect(screen.getByText(/Session killed/)).toBeTruthy())
    expect(container.querySelector('[class*="spinnerSm"]')).toBeNull()
  })
})
