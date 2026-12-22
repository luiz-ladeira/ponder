/**
 * An evaluation id that cannot be opened (unknown, or another project) used to
 * leave "Loading…" on screen for ever; a reply for a previous id could also
 * overwrite the one now open.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import EvaluationPanel from '../EvaluationPanel'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
beforeEach(() => get.mockReset())

const props = { section: 'overview' as any }
// Only the evaluation itself is unknown; the other lookups on the page answer empty.
const missing = (url: string) => String(url).startsWith('/api/evaluation/')
  ? Promise.reject({ response: { status: 404 } }) : Promise.resolve({ data: [] })
const NOT_AVAILABLE = 'This assessment is not available.'

describe('EvaluationPanel load', () => {
  it('says the assessment is not available, with a link to the KERs tab', async () => {
    get.mockImplementation(missing)
    render(<EvaluationPanel evalId="nope" {...props} />)
    await screen.findByText(NOT_AVAILABLE)
    const link = screen.getByRole('link', { name: /KERs tab/ })
    expect(link.getAttribute('href')).toBe('#/console/ker')
    expect(screen.queryByText('Loading…')).toBeNull()
  })

  it('drops a late reply for the previous id', async () => {
    let answerOld: (v: unknown) => void = () => undefined
    get.mockImplementation((url: string) => {
      if (url === '/api/evaluation/old') return new Promise((res) => { answerOld = res })
      return missing(url)
    })
    const { rerender } = render(<EvaluationPanel evalId="old" {...props} />)
    rerender(<EvaluationPanel evalId="new" {...props} />)
    await screen.findByText(NOT_AVAILABLE)
    await act(async () => {
      answerOld({ data: { ker_id: '1', version: 1, upstream_ke: { id: '1', title: 'Up' },
        downstream_ke: { id: '2', title: 'Down' }, topic_results: {}, tailored_bh: {} } })
    })
    expect(screen.queryByText(/Up/)).toBeNull()
    expect(screen.getByText(NOT_AVAILABLE)).toBeTruthy()
  })

  it('a failure that is not a 404 says it could not load, and Try again loads it', async () => {
    let fail = true
    get.mockImplementation((url: string) => {
      if (url === '/api/evaluation/e1') {
        return fail ? Promise.reject({ response: { status: 503 } })
          : Promise.resolve({ data: { ker_id: '1', version: 1, upstream_ke: { id: '1', title: 'Up' },
              downstream_ke: { id: '2', title: 'Down' }, topic_results: {}, tailored_bh: {} } })
      }
      return Promise.resolve({ data: [] })
    })
    render(<EvaluationPanel evalId="e1" {...props} />)
    await screen.findByText('The assessment could not be loaded.')
    expect(screen.queryByText(NOT_AVAILABLE)).toBeNull()
    fail = false
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await waitFor(() => expect(screen.queryByText('The assessment could not be loaded.')).toBeNull())
  })
})
