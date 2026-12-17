/**
 * The Platform button: ready, running (by a colleague, with the project) and
 * finished (with a way to the assessed page).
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
import PlatformStatus from '../PlatformStatus'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

describe('PlatformStatus', () => {
  beforeEach(() => { get.mockReset(); localStorage.clear() })

  it('says the platform is ready when nothing runs', async () => {
    get.mockResolvedValue({ data: { jobs: [] } })
    render(<PlatformStatus onOpenJob={() => {}} />)
    expect(await screen.findByText('Platform: ready')).toBeTruthy()
  })

  it('names the colleague and the project of a running assessment', async () => {
    get.mockResolvedValue({ data: { jobs: [{
      id: 'j1', kind: 'reassess', status: 'running', started_at: Date.now() / 1000 - 120,
      started_by: 'Anna', project_name: 'Liver AOPs', mine: false, project_id: 'p1',
    }] } })
    render(<PlatformStatus onOpenJob={() => {}} />)
    fireEvent.click(await screen.findByText('Platform: 1 running'))
    expect(screen.getByText(/Anna is running: reassessment, for Liver AOPs/)).toBeTruthy()
  })

  it('leads to the assessed page once a run has finished', async () => {
    const job = { id: 'j2', kind: 'ker', status: 'done', evaluation_id: 'e1', mine: true,
                  project_id: 'p1', project_name: 'Liver AOPs', started_by: 'Me' }
    get.mockResolvedValue({ data: { jobs: [job] } })
    const open = vi.fn()
    render(<PlatformStatus onOpenJob={open} />)
    fireEvent.click(await screen.findByText('Platform: 1 finished'))
    fireEvent.click(screen.getByText('Open assessment'))
    await waitFor(() => expect(open).toHaveBeenCalledWith(job))
  })

  it('reports when the server does not answer', async () => {
    get.mockRejectedValue(new Error('timeout'))
    render(<PlatformStatus onOpenJob={() => {}} />)
    expect(await screen.findByText('Platform: not responding')).toBeTruthy()
  })

  it('shows the average time of completed assessments', async () => {
    get.mockResolvedValue({ data: { jobs: [], avg_seconds: 900, n_timed: 3 } })
    render(<PlatformStatus onOpenJob={() => {}} />)
    fireEvent.click(await screen.findByText('Platform: ready'))
    expect(screen.getByText(/Average time per completed assessment: 15 min \(3 assessments\)/)).toBeTruthy()
  })
})
