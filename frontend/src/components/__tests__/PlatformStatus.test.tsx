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
import PlatformStatus, { ago } from '../PlatformStatus'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

describe('PlatformStatus', () => {
  beforeEach(() => { get.mockReset(); localStorage.clear() })

  it('says the platform is ready when nothing runs', async () => {
    get.mockResolvedValue({ data: { jobs: [] } })
    render(<PlatformStatus onOpenJob={() => {}} />)
    expect(await screen.findByText('Platform: ready')).toBeTruthy()
  })

  describe('the AOP-Wiki snapshot notice', () => {
    const latest = (over: Record<string, unknown>) => get.mockImplementation((url: string) =>
      Promise.resolve({ data: url === '/api/aopwiki/latest'
        ? { exists: true, local_release: '2026-07-01', local_release_known: true,
            latest_quarterly: '2026-10-01', outdated: true, error: null,
            checked_at: new Date().toISOString(), ...over }
        : { jobs: [] } }))

    it('says a newer release is out, with the time of the last check, and lets an administrator update', async () => {
      latest({})
      render(<PlatformStatus onOpenJob={() => {}} isAdmin />)
      fireEvent.click(await screen.findByText('Platform: ready'))
      expect(await screen.findByText(/older than the newest quarterly release, 2026-10-01/)).toBeTruthy()
      expect(screen.getByText(/Checked .* ago, then once a day/)).toBeTruthy()
      expect(screen.getByRole('button', { name: 'Update to the newest release' })).toBeTruthy()
    })

    it('shows an up-to-date snapshot without an update button, and tells others who can update', async () => {
      latest({ outdated: false, local_release: '2026-10-01' })
      const { unmount } = render(<PlatformStatus onOpenJob={() => {}} isAdmin />)
      fireEvent.click(await screen.findByText('Platform: ready'))
      expect(await screen.findByText(/is the newest quarterly release/)).toBeTruthy()
      expect(screen.queryByRole('button', { name: /Update to the newest/ })).toBeNull()
      unmount()
      latest({})
      render(<PlatformStatus onOpenJob={() => {}} />)
      fireEvent.click(await screen.findByText('Platform: ready'))
      expect(await screen.findByText('An administrator can update it.')).toBeTruthy()
      expect(screen.queryByRole('button', { name: /Update to the newest/ })).toBeNull()
    })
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

  it('shows where a running job is, from the percent and stage the server sends', async () => {
    get.mockResolvedValue({ data: { jobs: [{
      id: 'j3', kind: 'reassess', status: 'running', ker_id: '12', started_at: Date.now() / 1000 - 60,
      percent: 42, stage: 'Reading full texts', mine: true,
    }] } })
    render(<PlatformStatus onOpenJob={() => {}} />)
    fireEvent.click(await screen.findByText('Platform: 1 running'))
    expect(screen.getByTestId('job-progress-j3').textContent).toBe('Reassessment, KER 12, Reading full texts, 42%')
  })

  it('adds no progress line while the server has sent neither stage nor percent', async () => {
    get.mockResolvedValue({ data: { jobs: [{
      id: 'j4', kind: 'ker', status: 'running', started_at: Date.now() / 1000, mine: true,
    }] } })
    render(<PlatformStatus onOpenJob={() => {}} />)
    fireEvent.click(await screen.findByText('Platform: 1 running'))
    expect(screen.queryByTestId('job-progress-j4')).toBeNull()
  })

  it('leads to the assessed page once a run has finished', async () => {
    const job = { id: 'j2', kind: 'ker', status: 'done', evaluation_id: 'e1', mine: true,
                  project_id: 'p1', project_name: 'Liver AOPs', started_by: 'Me' }
    get.mockResolvedValue({ data: { jobs: [job] } })
    const open = vi.fn()
    render(<PlatformStatus onOpenJob={open} />)
    fireEvent.click(await screen.findByText('Platform: 1 finished'))
    fireEvent.click(screen.getByText('Open'))
    await waitFor(() => expect(open).toHaveBeenCalledWith(job))
  })

  it('says how long ago a check was, with units', () => {
    const t0 = Date.UTC(2026, 11, 18, 10, 0, 0)
    const at = (s: number) => ago(new Date(t0).toISOString(), t0 + s * 1000)
    expect(at(1)).toBe('1 second')
    expect(at(45)).toBe('45 seconds')
    expect(at(60)).toBe('1 minute')
    expect(at(300)).toBe('5 minutes')
    expect(at(7300)).toBe('2 hours')
    expect(ago('garbage')).toBe('')
  })

  describe('clearing notifications', () => {
    const jobs = [
      { id: 'a', kind: 'ker', ker_id: '10', status: 'error', error: 'boom', mine: true },
      { id: 'b', kind: 'ker', ker_id: '11', status: 'cancelled', mine: true },
      { id: 'c', kind: 'ker', ker_id: '12', status: 'running', started_at: Date.now() / 1000, mine: true },
    ]

    it('clears one notification and keeps the others', async () => {
      get.mockResolvedValue({ data: { jobs } })
      render(<PlatformStatus onOpenJob={() => {}} />)
      fireEvent.click(await screen.findByText(/^Platform:/))
      fireEvent.click(screen.getByLabelText('Clear notification: Relationship 10 assessment'))
      expect(screen.queryByText(/Failed: boom/)).toBeNull()
      expect(screen.getByText('Cancelled')).toBeTruthy()
      expect(localStorage.getItem('ponder.jobsDismissed')).toContain('a')
    })

    it('clears all finished, failed and cancelled entries but never a running one', async () => {
      get.mockResolvedValue({ data: { jobs } })
      render(<PlatformStatus onOpenJob={() => {}} />)
      fireEvent.click(await screen.findByText(/^Platform:/))
      fireEvent.click(screen.getByText('Clear all'))
      expect(screen.queryByText('Cancelled')).toBeNull()
      expect(screen.queryByText('Clear all')).toBeNull()
      expect(screen.getByText(/Relationship 12 assessment/)).toBeTruthy()
    })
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

  describe('Sources block', () => {
    const answer = (status: unknown) => get.mockImplementation((url: string) =>
      url === '/api/sources/status' ? (status ? Promise.resolve({ data: status }) : Promise.reject(new Error('x')))
        : Promise.resolve({ data: { jobs: [] } }))
    const open = async () => { fireEvent.click(await screen.findByText(/^Platform:/)) }
    const mk = (over: object = {}) => ({
      checked_at: '2026-12-18T10:05:00', message: '', fallback_enabled: true, assessment_possible: true,
      europe_pmc: { search: 'up', fulltext: 'up', detail: '' }, ncbi_pmc: { fulltext: 'up', detail: '' }, ...over,
    })

    it('shows three rows with a word each, the check time and no warning when all is up', async () => {
      answer(mk())
      render(<PlatformStatus onOpenJob={() => {}} />)
      await open()
      expect(await screen.findByText('Europe PMC (search)')).toBeTruthy()
      expect(screen.getByText('Europe PMC (full text)')).toBeTruthy()
      expect(screen.getByText('NCBI PMC (backup)')).toBeTruthy()
      expect(screen.getAllByText('up')).toHaveLength(2)
      expect(screen.getByText('ready')).toBeTruthy()
      expect(screen.getByText(/^Checked \d+ (second|minute|hour)s? ago\.$/)).toBeTruthy()
      expect(screen.queryByLabelText('Paper sources need attention')).toBeNull()
    })

    it('is calm, with no warning badge, when full text is unavailable and the backup is serving', async () => {
      answer(mk({ europe_pmc: { search: 'up', fulltext: 'down', detail: '' }, message: 'Using NCBI PMC.' }))
      render(<PlatformStatus onOpenJob={() => {}} />)
      await open()
      const note = await screen.findByText('Using NCBI PMC.')
      expect(note.getAttribute('role')).toBe('status')
      expect(screen.getByText('unavailable')).toBeTruthy()
      expect(screen.getByText('in use')).toBeTruthy()
      expect(screen.queryByLabelText('Paper sources need attention')).toBeNull()
    })

    it('says slow for a slow Europe PMC', async () => {
      answer(mk({ europe_pmc: { search: 'up', fulltext: 'degraded', detail: '' } }))
      render(<PlatformStatus onOpenJob={() => {}} />)
      await open()
      expect(await screen.findByText('slow')).toBeTruthy()
    })

    it('warns with the message when no assessment is possible', async () => {
      answer(mk({
        europe_pmc: { search: 'up', fulltext: 'down', detail: '' }, ncbi_pmc: { fulltext: 'down', detail: '' },
        assessment_possible: false, message: 'No full-text source is answering.',
      }))
      render(<PlatformStatus onOpenJob={() => {}} />)
      await open()
      expect((await screen.findByRole('alert')).textContent).toBe('No full-text source is answering.')
      expect(screen.getByLabelText('Paper sources need attention')).toBeTruthy()
    })

    it('says status unavailable, without a warning, when the status call fails', async () => {
      answer(null)
      render(<PlatformStatus onOpenJob={() => {}} />)
      await open()
      expect(await screen.findByText('Status unavailable.')).toBeTruthy()
      expect(screen.queryByLabelText('Paper sources need attention')).toBeNull()
    })

    it('shows a disabled fallback as disabled', async () => {
      answer(mk({ ncbi_pmc: { fulltext: 'disabled', detail: '' }, fallback_enabled: false }))
      render(<PlatformStatus onOpenJob={() => {}} />)
      await open()
      expect(await screen.findByText('off')).toBeTruthy()
    })
  })
})
