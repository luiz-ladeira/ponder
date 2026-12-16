/**
 * P-12 — a failing /api/settings/status probe must not reload the page.
 *
 * The old handler called window.location.reload() two seconds after any
 * failure; the reload re-fired the probe, so a down API looped forever. This
 * pins that the page is never reloaded, that retries are bounded, and that
 * the reader is told what failed.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen } from '@testing-library/react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => Promise.reject(new Error('Network Error'))),
    post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: true, authEnabled: false, user: null, refresh: vi.fn() }),
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
}))

import axios from 'axios'
import App from '../../App'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

describe('P-12 status probe', () => {
  beforeEach(() => { vi.useFakeTimers(); get.mockClear() })
  afterEach(() => { vi.useRealTimers() })

  it('retries a bounded number of times, never reloads, then shows a card', async () => {
    const reload = vi.fn()
    const original = window.location
    Object.defineProperty(window, 'location', { configurable: true, value: { ...original, reload } })
    render(<App />)
    for (let i = 0; i < 8; i++) {
      await act(async () => { await vi.advanceTimersByTimeAsync(20_000) })
    }
    expect(reload).not.toHaveBeenCalled()
    expect(get).toHaveBeenCalledTimes(5)
    const card = screen.getByTestId('probe-error')
    expect(card.textContent).toMatch(/Cannot reach the Ponder API/)
    expect(card.textContent).toMatch(/\/api\/settings\/status/)
    expect(card.textContent).toMatch(/Network Error/)
    Object.defineProperty(window, 'location', { configurable: true, value: original })
  })
})
