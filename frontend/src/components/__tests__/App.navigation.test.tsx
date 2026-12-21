/**
 * Site map steps 1-2 and item 5: the run-failure Console link shows the console, a
 * running job in the Platform menu reopens its progress page, and every run has an
 * address (#/run/<job id>) that a reload, Back or a bookmark returns to.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

// `one` is what GET /api/jobs/<id> answers for any id: null stands for a 404.
const jobs = vi.hoisted(() => ({ list: [] as unknown[], one: { status: 'running' } as Record<string, unknown> | null }))

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => {
      if (url.startsWith('/api/jobs/')) {
        return jobs.one ? Promise.resolve({ data: jobs.one }) : Promise.reject({ response: { status: 404 } })
      }
      return Promise.resolve({
        data: url === '/api/jobs' ? { jobs: jobs.list }
          : { is_configured: true, caller_key_set: true, ncbi_api_key_set: false },
      })
    }),
    post: vi.fn(() => Promise.resolve({ data: { job_id: 'job-2' } })), put: vi.fn(),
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
  default: ({ jobId, onOpenConsole, onRetry, onDone }: { jobId: string; onOpenConsole: () => void; onRetry?: () => void; onDone: (eid: string) => void }) => (
    <div>progress-{jobId}<span>{onRetry ? 'can-retry' : 'no-retry'}</span>
      <button onClick={onOpenConsole}>failure-console-link</button>
      <button onClick={() => onRetry?.()}>retry-run</button>
      <button onClick={() => onDone('ev-1')}>finish-run</button></div>),
}))
vi.mock('../EvaluationPanel', async (orig) => ({
  ...(await orig<typeof import('../EvaluationPanel')>()),
  default: ({ evalId }: { evalId: string }) => <div>ker-workspace-{evalId}</div>,
}))
vi.mock('../ItemControls', () => ({ default: () => null }))

import App from '../../App'

beforeEach(() => { window.location.hash = '#/project/p1'; jobs.list = []; jobs.one = { status: 'running' } })

describe('one layout', () => {
  it('the KER workspace panel offers no library views; the console tabs hold them', async () => {
    render(<App />)
    fireEvent.click(await screen.findByText('new-ker'))
    await screen.findByText('start-run')
    for (const name of ['KERs', 'Prompt manager', 'Settings']) {
      expect(screen.queryByRole('button', { name })).toBeNull()
    }
  })

  it.each(['database', 'statements', 'prompts', 'settings'])(
    'the old address #/%s lands on its console tab, replacing the history entry', async (old) => {
      const tab = old === 'database' ? 'ker' : old
      window.location.hash = `#/${old}`
      const before = window.history.length
      render(<App />)
      await screen.findByText('console-screen')
      expect(window.location.hash).toBe(`#/console/${tab}`)
      expect(window.history.length).toBe(before)
    })
})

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
    expect(window.location.hash).toBe('#/run/job-1')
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

describe('a run has an address', () => {
  it('starting a run writes #/run/<id>', async () => {
    render(<App />)
    fireEvent.click(await screen.findByText('new-ker'))
    fireEvent.click(await screen.findByText('start-run'))
    expect(await screen.findByText('progress-job-1')).toBeTruthy()
    expect(window.location.hash).toBe('#/run/job-1')
  })

  it('Retry opens the new run at its own address, replacing the failed one in the history', async () => {
    render(<App />)
    fireEvent.click(await screen.findByText('new-ker'))
    fireEvent.click(await screen.findByText('start-run'))
    await screen.findByText('can-retry')
    const before = window.history.length
    fireEvent.click(screen.getByText('retry-run'))
    expect(await screen.findByText('progress-job-2')).toBeTruthy()
    expect(window.location.hash).toBe('#/run/job-2')
    expect(window.history.length).toBe(before)
    expect(screen.getByText('can-retry')).toBeTruthy()
  })

  it('a run finishing while watched opens its evaluation, replacing the run in the history', async () => {
    render(<App />)
    fireEvent.click(await screen.findByText('new-ker'))
    fireEvent.click(await screen.findByText('start-run'))
    await screen.findByText('can-retry')
    const before = window.history.length
    fireEvent.click(screen.getByText('finish-run'))
    expect(await screen.findByText('ker-workspace-ev-1')).toBeTruthy()
    expect(window.location.hash).toBe('#/ker/ev-1')
    expect(window.history.length).toBe(before)
  })

  it('a reload on a running run shows its progress, with Retry not offered', async () => {
    window.location.hash = '#/run/job-7'
    render(<App />)
    expect(await screen.findByText('progress-job-7')).toBeTruthy()
    expect(screen.getByText('no-retry')).toBeTruthy()
    expect(window.location.hash).toBe('#/run/job-7')
  })

  it('the address of a finished run lands on its KER workspace, replacing the history entry', async () => {
    jobs.one = { status: 'done', evaluation_id: 'ev-9', kind: 'ker' }
    window.location.hash = '#/run/job-9'
    const before = window.history.length
    render(<App />)
    expect(await screen.findByText('ker-workspace-ev-9')).toBeTruthy()
    expect(window.location.hash).toBe('#/ker/ev-9')
    expect(window.history.length).toBe(before)
  })

  it('the address of a finished AOP run lands on its AOP workspace', async () => {
    jobs.one = { status: 'done', evaluation_id: 'ev-9', aop_eval_id: 'aop-5', kind: 'aop_ker' }
    window.location.hash = '#/run/job-9'
    render(<App />)
    await waitFor(() => expect(window.location.hash).toBe('#/aop/aop-5'))
  })

  it('a run the server does not know says so, with a link to the KERs tab', async () => {
    jobs.one = null
    window.location.hash = '#/run/gone'
    render(<App />)
    expect(await screen.findByText(/This run is no longer available/)).toBeTruthy()
    expect(screen.getByRole('link', { name: /KERs/ }).getAttribute('href')).toBe('#/console/ker')
  })

  it('a run that ended without a result says it ended and why, announced as a status', async () => {
    jobs.one = { status: 'cancelled', evaluation_id: null, kind: 'ker' }
    window.location.hash = '#/run/job-c'
    render(<App />)
    const msg = await screen.findByText(/This run ended\./)
    expect(msg.getAttribute('role')).toBe('status')
    expect(msg.textContent).toMatch(/cancelled/)
    expect(screen.queryByText(/no longer available/)).toBeNull()
    expect(screen.getByRole('link', { name: /KERs/ }).getAttribute('href')).toBe('#/console/ker')
  })

  it('a failed run shows the server\'s error text', async () => {
    jobs.one = { status: 'error', error: 'The model refused the request.', kind: 'ker' }
    window.location.hash = '#/run/job-f'
    render(<App />)
    expect(await screen.findByText('The model refused the request.')).toBeTruthy()
    expect(screen.getByText(/This run ended\./)).toBeTruthy()
  })

  it('a run address with no id lands on the KERs tab, replacing the entry', async () => {
    window.location.hash = '#/console'
    window.location.hash = '#/run'
    const grown = window.history.length
    render(<App />)
    expect(await screen.findByText(/console-screen/)).toBeTruthy()
    expect(window.location.hash).toBe('#/console/ker')
    expect(window.history.length).toBe(grown)
  })
})
