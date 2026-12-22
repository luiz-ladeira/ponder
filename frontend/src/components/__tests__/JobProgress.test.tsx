/**
 * P-14 — a run must announce itself and show the server's own failure text.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'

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
    const region = screen.getByTestId('progress-live-region')
    expect(region.getAttribute('role')).toBe('status')
    expect(region.getAttribute('aria-live')).toBe('polite')
    send('[STEP] query running')
    expect(region.textContent).toBe('Step 2 of 5: Build query started.')
    send('[STEP] query done')
    expect(region.textContent).toBe('Step 2 of 5: Build query finished.')
  })

  it('announces a dropped connection', async () => {
    await mount()
    act(() => { stream.onerror?.() })
    expect(screen.getAllByRole('status').some((el) => /reconnecting/.test(el.textContent || ''))).toBe(true)
  })

  it('announces a heartbeat with elapsed minutes and the current step', async () => {
    await mount()
    send('[STEP] search running')
    await act(async () => { await vi.advanceTimersByTimeAsync(120_000) })
    expect(screen.getByTestId('progress-live-region').textContent)
      .toMatch(/Still running — step 3 of 5, Search PMC\. 2 minutes elapsed\./)
  })

  it('renders a terminal failure with the server text as an alert', async () => {
    await mount()
    send('[ERROR] PMC returned HTTP 503')
    const alert = screen.getByRole('alert')
    expect(alert.textContent).toContain('PMC returned HTTP 503')
  })

  it('the key-failure console link shows the console screen, not just the address', async () => {
    const onOpenConsole = vi.fn()
    render(<JobProgress jobId="j1" attempt={1} onDone={() => undefined} onRetry={() => undefined}
                        onOpenConsole={onOpenConsole} />)
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
    send('[ERROR] 401 invalid api key')
    fireEvent.click(screen.getByText('Open the console to update the key'))
    expect(onOpenConsole).toHaveBeenCalledTimes(1)
  })

  it('the key-failure console link hands the click over: the address is not also set by the browser', async () => {
    render(<JobProgress jobId="j1" attempt={1} onDone={() => undefined} onRetry={() => undefined}
                        onOpenConsole={() => undefined} />)
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
    send('[ERROR] 401 invalid api key')
    expect(fireEvent.click(screen.getByText('Open the console to update the key'))).toBe(false)
  })

  it('the key-failure link leads to Settings, and a ctrl-click is left to the browser', async () => {
    const onOpenConsole = vi.fn()
    render(<JobProgress jobId="j1" attempt={1} onDone={() => undefined} onRetry={() => undefined}
                        onOpenConsole={onOpenConsole} />)
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
    send('[ERROR] 401 invalid api key')
    const link = screen.getByText('Open the console to update the key')
    expect(link.getAttribute('href')).toBe('#/console/settings')
    expect(fireEvent.click(link, { ctrlKey: true })).toBe(true)
    expect(onOpenConsole).not.toHaveBeenCalled()
  })

  it('a run reopened without its settings cannot be retried, and says why', async () => {
    render(<JobProgress jobId="j1" attempt={1} onDone={() => undefined} />)
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
    send('[ERROR] PMC returned HTTP 503')
    const retry = screen.getByRole('button', { name: /try again/i }) as HTMLButtonElement
    expect(retry.disabled).toBe(true)
    const reason = screen.getByText(/page was reloaded/)
    expect(retry.getAttribute('aria-describedby')).toBe(reason.id)
  })
})
