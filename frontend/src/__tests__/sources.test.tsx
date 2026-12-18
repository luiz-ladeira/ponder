/** The source status hook and the check before an assessment starts. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, renderHook, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))

import axios from 'axios'
import { FALLBACK_NOTICE, guardedStart, onSourceMessage, preflightSources, type SourceStatus } from '../sources'
import { useSourceStatus } from '../useSourceStatus'
import SourceToast from '../components/SourceToast'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

export const mk = (over: Partial<SourceStatus> = {}): SourceStatus => ({
  checked_at: '2026-12-18T10:05:00', message: '', fallback_enabled: true, assessment_possible: true,
  europe_pmc: { search: 'up', fulltext: 'up', detail: '' },
  ncbi_pmc: { fulltext: 'up', detail: '' }, ...over,
})
const FALLBACK = mk({
  europe_pmc: { search: 'up', fulltext: 'down', detail: '' },
  message: 'Europe PMC full text is down.',
})
const BOTH_DOWN = mk({
  europe_pmc: { search: 'up', fulltext: 'down', detail: '' },
  ncbi_pmc: { fulltext: 'down', detail: '' }, assessment_possible: false,
  message: 'No full-text source is answering.',
})

describe('useSourceStatus', () => {
  beforeEach(() => { get.mockReset() })
  afterEach(() => { vi.useRealTimers() })

  it('fetches once on mount and never polls while idle', async () => {
    vi.useFakeTimers()
    get.mockResolvedValue({ data: mk() })
    renderHook(() => useSourceStatus(false))
    await act(async () => { await vi.advanceTimersByTimeAsync(180000) })
    expect(get).toHaveBeenCalledTimes(1)
    expect(get.mock.calls[0][0]).toBe('/api/sources/status')
  })

  it('polls every 60 s while active and refreshes with ?refresh=1 on demand', async () => {
    vi.useFakeTimers()
    get.mockResolvedValue({ data: mk() })
    const { result } = renderHook(() => useSourceStatus(true))
    await act(async () => { await vi.advanceTimersByTimeAsync(120000) })
    expect(get).toHaveBeenCalledTimes(3)
    await act(async () => { await result.current.refresh(true) })
    expect(get.mock.calls[3][1].params).toEqual({ refresh: 1 })
  })

  it('reports a failed call as loaded with no status', async () => {
    get.mockRejectedValue(new Error('down'))
    const { result } = renderHook(() => useSourceStatus(false))
    await waitFor(() => expect(result.current.loaded).toBe(true))
    expect(result.current.status).toBeNull()
  })
})

describe('the check before an assessment starts', () => {
  beforeEach(() => { get.mockReset(); sessionStorage.clear() })

  it('blocks and shows the message when no assessment is possible', async () => {
    get.mockResolvedValue({ data: BOTH_DOWN })
    render(<SourceToast />)
    const go = vi.fn()
    await act(async () => { await guardedStart(go) })
    expect(go).not.toHaveBeenCalled()
    expect((await screen.findByRole('alert')).textContent).toContain('No full-text source is answering.')
    expect(get.mock.calls[0][1].params).toEqual({ refresh: 1 })
  })

  it('starts and shows the one-line notice when the fallback carries the downloads', async () => {
    get.mockResolvedValue({ data: FALLBACK })
    render(<SourceToast />)
    const go = vi.fn()
    await act(async () => { await guardedStart(go) })
    expect(go).toHaveBeenCalled()
    expect((await screen.findByRole('status')).textContent).toContain(FALLBACK_NOTICE)
  })

  it('says it once per browser session', async () => {
    get.mockResolvedValue({ data: FALLBACK })
    const seen: string[] = []
    const off = onSourceMessage((m) => seen.push(m.text))
    await preflightSources()
    await preflightSources()
    off()
    expect(seen).toEqual([FALLBACK_NOTICE])
  })

  it('starts without a message when everything is up', async () => {
    get.mockResolvedValue({ data: mk() })
    expect(await preflightSources()).toBeNull()
  })

  it('starts anyway when the status call fails', async () => {
    get.mockRejectedValue(new Error('network'))
    const go = vi.fn()
    await act(async () => { await guardedStart(go) })
    expect(go).toHaveBeenCalled()
  })
})
