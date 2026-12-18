import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render } from '@testing-library/react'
import { act } from 'react'
import { usePolling } from '../usePolling'

function Probe({ fn }: { fn: () => void }) { usePolling(fn, 1000); return null }

function setVisibility(v: 'visible' | 'hidden') {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => v })
  document.dispatchEvent(new Event('visibilitychange'))
}

beforeEach(() => { vi.useFakeTimers(); setVisibility('visible') })
afterEach(() => { vi.useRealTimers(); setVisibility('visible') })

describe('usePolling', () => {
  it('repeats while the page is visible', () => {
    const fn = vi.fn()
    render(<Probe fn={fn} />)
    act(() => { vi.advanceTimersByTime(3000) })
    expect(fn).toHaveBeenCalledTimes(3)
  })

  it('sets no timer when the page is hidden, and refetches when it returns', () => {
    const fn = vi.fn()
    setVisibility('hidden')
    render(<Probe fn={fn} />)
    act(() => { vi.advanceTimersByTime(5000) })
    expect(fn).not.toHaveBeenCalled()
    act(() => setVisibility('visible'))
    expect(fn).toHaveBeenCalledTimes(1)
    act(() => { vi.advanceTimersByTime(1000) })
    expect(fn).toHaveBeenCalledTimes(2)
    act(() => setVisibility('hidden'))
    act(() => { vi.advanceTimersByTime(5000) })
    expect(fn).toHaveBeenCalledTimes(2)
  })

  it('clears the timer on unmount', () => {
    const fn = vi.fn()
    const { unmount } = render(<Probe fn={fn} />)
    unmount()
    act(() => { vi.advanceTimersByTime(5000) })
    expect(fn).not.toHaveBeenCalled()
    expect(vi.getTimerCount()).toBe(0)
  })
})
