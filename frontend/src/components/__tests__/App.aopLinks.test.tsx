/**
 * Site map step 6: the AOP workspace, the KE workspace and the KER workspace
 * link to each other. The AOP and the screen are in the address, a relationship
 * opens in the KER workspace, and Back returns. The AOP workspace here is the real one.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const RECORD = {
  id: 'aop-1', aop_id: '42', title: 'First AOP', short_name: 'First', version: 1,
  key_events: [
    { id: '1', aopwiki_ke_id: '1', title: 'Event one', role: 'MIE', origin: 'aopwiki', order_index: 0 },
    { id: 'user:x', title: 'Authored event', role: 'KE', origin: 'user', order_index: 1 },
  ],
  ker_links: [
    { ker_id: '7', evaluation_id: 'e7', status: 'done', title: 'One to two', order_index: 0 },
    { ker_id: '8', evaluation_id: null, status: 'pending', title: 'Two to three', order_index: 1 },
  ],
}

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => Promise.resolve({ data:
      url === '/api/aop/aop-1' ? RECORD
      : url === '/api/aops' ? [{ id: 'aop-1', aop_id: '42', title: 'First AOP', version: 1, n_kers: 1, n_done: 1,
                                 project_id: 'p1', project_ids: ['p1'] }]
      : url === '/api/admin/overview' ? { users: [], projects: [], evaluations: [] }
      : { key_ready: true, ncbi_api_key_set: false } })),
    post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: true, authEnabled: false, user: null, projects: [],
    refresh: () => {}, rights: 'full', may: () => true, setProject: () => {} }),
  getActiveProject: () => 'p1',
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(() => new Promise(() => undefined)),
}))
vi.mock('../PlatformStatus', () => ({ default: () => <span>platform</span> }))
vi.mock('../AccountMenu', () => ({ default: () => <span>account</span> }))
vi.mock('../EvaluationPanel', async (orig) => ({
  ...(await orig<typeof import('../EvaluationPanel')>()),
  default: ({ evalId }: { evalId: string }) => <div>ker-workspace-{evalId}</div>,
}))
vi.mock('../EvidencePanel', async (orig) => ({
  ...(await orig<typeof import('../EvidencePanel')>()),
  default: () => <div>evidence-panel</div>,
}))
vi.mock('../aop/AopPathway', () => ({
  default: ({ onOpenKer, onEvaluateKer }: { onOpenKer: (id: string) => void; onEvaluateKer: (id: string) => void }) => (
    <div>pathway-screen
      <button onClick={() => onOpenKer('7')}>open-ker-7</button>
      <button onClick={() => onEvaluateKer('8')}>assess-ker-8</button>
    </div>),
}))
vi.mock('../aop/AopAssessment', () => ({ default: () => <div>assessment-screen</div> }))
vi.mock('../KerEntry', () => ({ default: () => <div>ker-entry</div> }))
vi.mock('../KeTab', () => ({
  default: () => null,
  KE_SECTIONS: [],
  KePage: ({ keId }: { keId: string }) => <div>ke-workspace-{keId}</div>,
}))

import App from '../../App'

beforeEach(() => { window.location.hash = ''; sessionStorage.clear() })

describe('the real AOP workspace reads the address', () => {
  it('opens on the overview, and shows the screen the address names', async () => {
    window.location.hash = '#/aop/aop-1'
    const { unmount } = render(<App />)
    expect(await screen.findByRole('heading', { name: 'First AOP' })).toBeTruthy()
    expect(screen.getByLabelText('Development strategy')).toBeTruthy()
    unmount()
    window.location.hash = '#/aop/aop-1/assessment'
    render(<App />)
    expect(await screen.findByText('assessment-screen')).toBeTruthy()
  })

  it('the rail moves between the six screens and writes the address', async () => {
    window.location.hash = '#/aop/aop-1/assessment'
    render(<App />)
    await screen.findByText('assessment-screen')
    fireEvent.click(screen.getByRole('button', { name: /Pathway/ }))
    await screen.findByText('pathway-screen')
    expect(window.location.hash).toBe('#/aop/aop-1/pathway')
    fireEvent.click(screen.getByRole('button', { name: 'Export' }))
    expect(await screen.findByRole('heading', { name: 'Export' })).toBeTruthy()
    expect(window.location.hash).toBe('#/aop/aop-1/export')
  })

  it('docks the evidence panel on the assessment screen and not on the pathway', async () => {
    window.location.hash = '#/aop/aop-1/assessment'
    render(<App />)
    expect(await screen.findByText('evidence-panel')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: /Pathway/ }))
    await screen.findByText('pathway-screen')
    expect(screen.queryByText('evidence-panel')).toBeNull()
  })
})

describe('AOP workspace to the KER workspace', () => {
  it('opens an assessed relationship in the KER workspace', async () => {
    window.location.hash = '#/aop/aop-1/pathway'
    render(<App />)
    fireEvent.click(await screen.findByText('open-ker-7'))
    expect(await screen.findByText('ker-workspace-e7')).toBeTruthy()
    expect(window.location.hash).toBe('#/ker/e7')
  })

  it('assesses an unassessed relationship as a new KER assessment attached to the AOP', async () => {
    window.location.hash = '#/aop/aop-1/pathway'
    render(<App />)
    fireEvent.click(await screen.findByText('assess-ker-8'))
    await waitFor(() => expect(window.location.hash).toBe('#/ker/new/8/aop-1'))
    expect(await screen.findByText('ker-entry')).toBeTruthy()
  })
})

describe('the back link of an assessment opened for an AOP', () => {
  const backButton = () => screen.findByTitle('Back to where you came from')

  it('keeps the AOP workspace label and target on the entry form and the run page', async () => {
    window.location.hash = '#/ker/new/8/aop-1'   // reached by address: nothing remembered
    render(<App />)
    expect((await backButton()).textContent).toContain('AOP workspace')
    window.location.hash = '#/run/job-1'
    await waitFor(() => expect(screen.getByTitle('Back to where you came from').textContent)
      .toContain('AOP workspace'))
    fireEvent.click(screen.getByTitle('Back to where you came from'))
    await waitFor(() => expect(window.location.hash).toBe('#/aop/aop-1/pathway'))
  })
})

describe('the KE workspace', () => {
  it('a KE workspace opened from a console tab still returns to the tab', async () => {
    window.location.hash = '#/console/ke'
    render(<App />)
    await waitFor(() => expect(sessionStorage.getItem('ponder.from')).toBe('#/console/ke'))
    window.location.hash = '#/ke/1'
    await screen.findByText('ke-workspace-1')   // the console, with its own KEs tab, has gone
    fireEvent.click(await screen.findByTitle('Back to where you came from'))
    await waitFor(() => expect(window.location.hash).toBe('#/console/ke'))
  })

  it('a reload on #/ke/<id> shows that key event workspace', async () => {
    window.location.hash = '#/ke/1'
    render(<App />)
    expect(await screen.findByText('ke-workspace-1')).toBeTruthy()
  })
})
