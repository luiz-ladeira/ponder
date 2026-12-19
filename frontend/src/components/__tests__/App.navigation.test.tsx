/**
 * Site map steps 1-2: the run-failure Console link shows the console, and a
 * running job in the Platform menu reopens its progress page.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'

const jobs = vi.hoisted(() => ({ list: [] as unknown[] }))

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => Promise.resolve({
      data: url === '/api/jobs' ? { jobs: jobs.list }
        : { is_configured: true, caller_key_set: true, ncbi_api_key_set: false },
    })),
    post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: true, authEnabled: false, user: null,
    refresh: () => {}, rights: 'full', may: () => true, setProject: () => {} }),
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
}))
vi.mock('../Console', () => ({
  default: ({ page }: { page?: React.ReactNode }) => <div>console-screen{page}</div>,
}))
vi.mock('../ProjectSettings', () => ({ default: () => <div>settings-screen</div> }))
vi.mock('../ProjectConsole', () => ({ default: ({ onNewKer }: { onNewKer: () => void }) => (
    <button onClick={onNewKer}>new-ker</button>),
}))
vi.mock('../KerEntry', () => ({
  default: ({ onJobStarted }: { onJobStarted: (id: string, p?: Record<string, unknown>) => void }) => (
    <button onClick={() => onJobStarted('job-1', { ker_id: "12" })}>start-run</button>),
}))
vi.mock('../JobProgress', () => ({
  default: ({ jobId, onOpenConsole, onRetry }: { jobId: string; onOpenConsole: () => void; onRetry?: () => void }) => (
    <div>progress-{jobId}<span>{onRetry ? 'can-retry' : 'no-retry'}</span>
      <button onClick={onOpenConsole}>failure-console-link</button></div>),
}))

import App from '../../App'

beforeEach(() => { window.location.hash = '#/project/p1'; jobs.list = [] })

describe('run pages', () => {
  it('the console link in a failed run shows the console', async () => {
    render(<App />)
    fireEvent.click(await screen.findByText('new-ker'))
    fireEvent.click(await screen.findByText('start-run'))
    fireEvent.click(await screen.findByText('failure-console-link'))
    expect(await screen.findByText('console-screen')).toBeTruthy()
  })

  it('a running job is reopened from the Platform menu on its progress page', async () => {
    jobs.list = [{ id: 'job-1', kind: 'ker', status: 'running', started_at: Date.now() / 1000 - 30,
      mine: true, project_id: null, ker_id: '12', started_by: 'Me' }]
    render(<App />)
    fireEvent.click(await screen.findByText('new-ker'))   // the entry page, the run started earlier
    fireEvent.click(await screen.findByText('Platform: 1 running'))
    fireEvent.click(screen.getByRole('button', { name: /^Open / }))
    expect(await screen.findByText('progress-job-1')).toBeTruthy()
    // Opened this way the run's request is not known, so Retry is not offered.
    expect(screen.getByText('no-retry')).toBeTruthy()
  })

  it('a run started here can be retried', async () => {
    render(<App />)
    fireEvent.click(await screen.findByText('new-ker'))
    fireEvent.click(await screen.findByText('start-run'))
    expect(await screen.findByText('can-retry')).toBeTruthy()
  })
})
