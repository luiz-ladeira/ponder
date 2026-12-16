/**
 * P-14 — a run must announce itself and show the server's own failure text.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen } from '@testing-library/react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => new Promise(() => undefined)),
    post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

let stream: { onmessage?: (e: { data: string }) => void; onopen?: () => void; onerror?: () => void; close: () => void }
vi.mock('../../session', () => ({
  openStream: vi.fn(async () => {
    stream = { close: vi.fn() }
    return stream
  }),
  apiError: (_e: unknown, f: string) => f,
}))

import JobProgress from '../JobProgress'

const send = (data: string) => act(() => { stream.onmessage?.({ data }) })

describe('P-14 progress announcements', () => {
  beforeEach(() => { vi.useFakeTimers() })
  afterEach(() => { vi.useRealTimers() })

  async function mount() {
    render(<JobProgress jobId="j1" attempt={1} onDone={() => undefined} onRetry={() => undefined} />)
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
  }

  it('has a polite status region that names each step transition', async () => {
    await mount()
    const region = screen.getByTestId('job-live-region')
    expect(region.getAttribute('role')).toBe('status')
    expect(region.getAttribute('aria-live')).toBe('polite')
    send('[STEP] query running')
    expect(region.textContent).toBe('Step 2 of 5: Build query started.')
    send('[STEP] query done')
    expect(region.textContent).toBe('Step 2 of 5: Build query finished.')
  })

  it('announces a heartbeat with elapsed minutes and the current step', async () => {
    await mount()
    send('[STEP] search running')
    await act(async () => { await vi.advanceTimersByTimeAsync(120_000) })
    expect(screen.getByTestId('job-live-region').textContent)
      .toMatch(/Still running — step 3 of 5, Search PMC\. 2 minutes elapsed\./)
  })

  it('renders a terminal failure with the server text as an alert', async () => {
    await mount()
    send('[ERROR] PMC returned HTTP 503')
    const alert = screen.getByRole('alert')
    expect(alert.textContent).toContain('PMC returned HTTP 503')
  })
})
