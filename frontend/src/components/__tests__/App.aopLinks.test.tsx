/**
 * Site map step 6: the AOP workspace, the KE workspace and the KER workspace
 * link to each other. The AOP, the open KER and the screen are in the address,
 * and Back returns to them. The AOP workspace here is the real one.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const RECORD = {
  id: 'aop-1', aop_id: '42', title: 'First AOP', short_name: 'First', version: 1,
  key_events: [
    { id: '1', aopwiki_ke_id: '1', title: 'Event one', role: 'MIE', origin: 'aopwiki', order_index: 0 },
    { id: 'user:x', title: 'Authored event', role: 'KE', origin: 'user', order_index: 1 },
  ],
  ker_links: [{ ker_id: '7', evaluation_id: 'e7', status: 'done', title: 'One to two', order_index: 0 }],
}

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => Promise.resolve({ data:
      url === '/api/aop/aop-1' ? RECORD
      : url === '/api/aops' ? [{ id: 'aop-1', aop_id: '42', title: 'First AOP', version: 1, n_kers: 1, n_done: 1,
                                 project_id: 'p1', project_ids: ['p1'] }]
      : url === '/api/admin/overview' ? { users: [], projects: [], evaluations: [] }
      : { is_configured: true, caller_key_set: true, ncbi_api_key_set: false } })),
    post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: true, authEnabled: false, user: null, projects: [],
    refresh: () => {}, rights: 'full', may: () => true, setProject: () => {} }),
  getActiveProject: () => 'p1',
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
}))
vi.mock('../PlatformStatus', () => ({ default: () => <span>platform</span> }))
vi.mock('../AccountMenu', () => ({ default: () => <span>account</span> }))
vi.mock('../ItemControls', () => ({ default: () => null }))
vi.mock('../EvaluationPanel', async (orig) => ({
  ...(await orig<typeof import('../EvaluationPanel')>()),
  default: ({ evalId }: { evalId: string }) => <div>ker-workspace-{evalId}</div>,
}))
vi.mock('../EvidencePanel', async (orig) => ({
  ...(await orig<typeof import('../EvidencePanel')>()),
  default: () => <div>evidence-panel</div>,
}))
vi.mock('../aop/AopPathway', () => ({
  default: ({ onOpenKer }: { onOpenKer: (id: string) => void }) => (
    <div>pathway-screen<button onClick={() => onOpenKer('7')}>open-ker-7</button></div>),
}))
vi.mock('../aop/AopAssessment', () => ({ default: () => <div>assessment-screen</div> }))
vi.mock('../KeTab', () => ({
  default: () => null,
  KePage: ({ keId, onBack, backLabel }: { keId: string; onBack: () => void; backLabel: string }) => (
    <div>ke-workspace-{keId}<button onClick={onBack}>{backLabel}</button></div>),
}))

import App from '../../App'

beforeEach(() => { window.location.hash = ''; sessionStorage.clear() })

describe('the real AOP workspace reads the address', () => {
  it('shows the screen named in the address, the pathway when it names none', async () => {
    window.location.hash = '#/aop/aop-1/assessment'
    const { unmount } = render(<App />)
    expect(await screen.findByText('assessment-screen')).toBeTruthy()
    unmount()
    window.location.hash = '#/aop/aop-1'
    render(<App />)
    expect(await screen.findByText('pathway-screen')).toBeTruthy()
  })

  it('shows the KER named in the address, and ignores one the AOP does not have', async () => {
    window.location.hash = '#/aop/aop-1/ker/7'
    const { unmount } = render(<App />)
    expect(await screen.findByText('ker-workspace-e7')).toBeTruthy()
    unmount()
    window.location.hash = '#/aop/aop-1/ker/999'
    render(<App />)
    expect(await screen.findByText('pathway-screen')).toBeTruthy()
  })

  it('every move writes the address: screen, KER, and back to the screen', async () => {
    window.location.hash = '#/aop/aop-1/assessment'
    render(<App />)
    await screen.findByText('assessment-screen')
    fireEvent.click(screen.getByRole('button', { name: /Pathway/ }))
    fireEvent.click(await screen.findByText('open-ker-7'))
    await screen.findByText('ker-workspace-e7')
    expect(window.location.hash).toBe('#/aop/aop-1/ker/7')
    fireEvent.click(screen.getByRole('button', { name: /AOP 42/ }))
    await screen.findByText('pathway-screen')
    expect(window.location.hash).toBe('#/aop/aop-1/pathway')
  })
})

describe('AOP workspace to KE workspace and back', () => {
  it('opens a key event from a KER, Back returns to the same KER, then to the AOP', async () => {
    window.location.hash = '#/aop/aop-1/pathway'
    render(<App />)
    fireEvent.click(await screen.findByText('open-ker-7'))
    await screen.findByText('ker-workspace-e7')
    // The authored key event has no page; the AOP-Wiki one does.
    expect(screen.queryByText('Authored event')).toBeNull()
    fireEvent.click(await screen.findByTitle(/KE workspace for Event one/))
    await screen.findByText('ke-workspace-1')
    expect(window.location.hash).toBe('#/ke/1')

    window.history.back()
    await screen.findByText('ker-workspace-e7')
    expect(window.location.hash).toBe('#/aop/aop-1/ker/7')
    window.history.back()
    await screen.findByText('pathway-screen')
    expect(window.location.hash).toBe('#/aop/aop-1/pathway')
  })

  it('the KE workspace back link returns to the AOP with the same KER', async () => {
    window.location.hash = '#/aop/aop-1/ker/7'
    render(<App />)
    fireEvent.click(await screen.findByTitle(/KE workspace for Event one/))
    fireEvent.click(await screen.findByRole('button', { name: '← AOP workspace' }))
    expect(await screen.findByText('ker-workspace-e7')).toBeTruthy()
    expect(window.location.hash).toBe('#/aop/aop-1/ker/7')
  })

  it('a KE workspace opened from a console tab still returns to the tab', async () => {
    window.location.hash = '#/console/ke'
    render(<App />)
    await waitFor(() => expect(sessionStorage.getItem('ponder.from')).toBe('#/console/ke'))
    window.location.hash = '#/ke/1'
    fireEvent.click(await screen.findByRole('button', { name: '← KEs' }))
    await waitFor(() => expect(window.location.hash).toBe('#/console/ke'))
  })

  it('a reload on #/ke/<id> shows that key event workspace', async () => {
    window.location.hash = '#/ke/1'
    render(<App />)
    expect(await screen.findByText('ke-workspace-1')).toBeTruthy()
  })
})
