/** An AOP sends the reader here with a KER id and its own assessment id. */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))
vi.mock('../../sources', () => ({ preflightSources: vi.fn(async () => null) }))

import axios from 'axios'
import KerEntry from '../KerEntry'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

describe('KerEntry prefill', () => {
  beforeEach(() => {
    get.mockReset(); post.mockReset()
    get.mockImplementation((url: string) => Promise.resolve({
      data: url === '/api/topics' ? { topics: [] } : url.startsWith('/api/ker/') ? { ker_id: '7', upstream_ke: {}, downstream_ke: {} } : [],
    }))
    post.mockImplementation((url: string) => Promise.resolve({
      data: url === '/api/search-strategy' ? { main_query: 'q', topic_queries: {} } : { job_id: 'j1' },
    }))
  })

  it('fills in and previews the KER, and sends aop_eval_id with the run', async () => {
    const onJobStarted = vi.fn()
    render(<KerEntry prefilledKerId="7" aopEvalId="aop-1" onJobStarted={onJobStarted} onExisting={() => undefined} />)
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/ker/7'))
    expect((screen.getByDisplayValue('7') as HTMLInputElement).value).toBe('7')
    fireEvent.click(await screen.findByRole('button', { name: /Confirm & Build Search Strategy/ }))
    fireEvent.click(await screen.findByRole('button', { name: /Confirm & Run Assessment/ }))
    await waitFor(() => expect(post).toHaveBeenCalled())
    const sent = post.mock.calls.find((c) => c[0] === '/api/evaluate')
    expect(sent?.[1].aop_eval_id).toBe('aop-1')
    expect(sent?.[1].ker_id).toBe('7')
  })
})
