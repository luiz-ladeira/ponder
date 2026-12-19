/**
 * Site map steps 4-5: the console tab and the open KER or AOP are in the
 * address; the back links of the KER, KE and AOP workspaces return to the tab
 * or project page they were opened from, filters kept.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const EVALS = [
  { id: 'e1', ker_id: '12', ker_aop_wiki_id: '12', version: 1, created_at: '2026-12-01',
    upstream_title: 'Alpha event', downstream_title: 'Beta event', overall_woe: 'High', n_statements: 3 },
  { id: 'e2', ker_id: '99', ker_aop_wiki_id: '99', version: 1, created_at: '2026-12-02',
    upstream_title: 'Gamma event', downstream_title: 'Delta event', overall_woe: 'Low', n_statements: 1 },
]
const AOPS = [
  { id: 'aop-1', aop_id: '42', title: 'First AOP', version: 1, n_kers: 2, n_done: 2,
    project_id: 'p1', project_name: 'P', created_at: '2026-12-01' },
  { id: 'aop-2', aop_id: '43', title: 'Second AOP', version: 1, n_kers: 1, n_done: 0,
    project_id: 'p1', project_name: 'P', created_at: '2026-12-02' },
]

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => Promise.resolve({ data:
      url === '/api/admin/overview' ? { users: [], projects: [], evaluations: [] }
      : url === '/api/evaluations' ? EVALS
      : url === '/api/aops' ? AOPS
      : { is_configured: true, caller_key_set: true, ncbi_api_key_set: false } })),
    post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: true, authEnabled: false, user: null, projects: [],
    refresh: () => {}, rights: 'full', may: () => true, setProject: () => {} }),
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
vi.mock('../aop/AopWorkspace', () => ({
  default: ({ params, onLeave, leaveLabel }: { params: string[]; onLeave: () => void; leaveLabel: string }) => (
    <div>aop-workspace-{params[0] || 'none'}<button onClick={onLeave}>{leaveLabel}</button></div>),
}))
vi.mock('../ProjectConsole', () => ({
  default: ({ onOpenAop }: { onOpenAop: (id: string) => void }) => (
    <div>project-screen<button onClick={() => onOpenAop('aop-1')}>open-aop</button></div>),
}))

import App from '../../App'

const search = () => screen.findByLabelText('Search the stored evaluations') as Promise<HTMLInputElement>

beforeEach(() => { window.location.hash = ''; sessionStorage.clear() })

describe('step 4: the tab and its filter come back', () => {
  it('KERs tab with a filter: open a KER, press Back, same tab and same filter', async () => {
    window.location.hash = '#/console/ker'
    render(<App />)
    fireEvent.change(await search(), { target: { value: 'Gamma' } })
    fireEvent.click(await screen.findByTitle('Open this KER in its KER workspace'))
    expect(await screen.findByText('ker-workspace-e2')).toBeTruthy()
    expect(window.location.hash).toBe('#/ker/e2')

    window.history.back()
    await waitFor(() => expect(window.location.hash).toBe('#/console/ker'))
    expect((await search()).value).toBe('Gamma')
  })

  it('the back link of the KER workspace returns to the tab it was opened from, filter kept', async () => {
    window.location.hash = '#/console/ker'
    render(<App />)
    fireEvent.change(await search(), { target: { value: 'Beta' } })
    fireEvent.click(await screen.findByTitle('Open this KER in its KER workspace'))
    fireEvent.click(await screen.findByTitle('Back to where you came from'))
    expect((await search()).value).toBe('Beta')
    expect(window.location.hash).toBe('#/console/ker')
  })

  it('a user drawer or a method page is not remembered as a place to return to', async () => {
    window.location.hash = '#/console/ker'
    const { unmount } = render(<App />)
    await search()
    window.location.hash = '#/console/users/u1'
    await waitFor(() => expect(window.location.hash).toBe('#/console/users/u1'))
    unmount()
    expect(sessionStorage.getItem('ponder.origin')).toBe('#/console/ker')
  })

  it('changing the console tab writes it in the address', async () => {
    window.location.hash = '#/console/projects'
    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'AOPs' }))
    expect(window.location.hash).toBe('#/console/aop')
  })

  it('the AOP back link returns to the AOPs tab, or to the project page it came from', async () => {
    window.location.hash = '#/console/aop'
    const { unmount } = render(<App />)
    fireEvent.change(await screen.findByLabelText('Filter AOPs'), { target: { value: 'First' } })
    fireEvent.click(await screen.findByLabelText('Open the AOP First AOP'))
    fireEvent.click((await screen.findAllByRole('button', { name: '← AOPs' }))[0])
    expect(((await screen.findByLabelText('Filter AOPs')) as HTMLInputElement).value).toBe('First')
    expect(window.location.hash).toBe('#/console/aop')
    unmount()

    window.location.hash = '#/project/p1'
    render(<App />)
    fireEvent.click(await screen.findByText('open-aop'))
    fireEvent.click(await screen.findByTitle('Back to where you came from'))
    await screen.findByText('project-screen')
    expect(window.location.hash).toBe('#/project/p1')
  })
})

describe('step 5: the KER and the AOP are in the address', () => {
  it('a reload on #/ker/<id> shows that KER workspace, not the console', async () => {
    window.location.hash = '#/ker/e2'
    render(<App />)
    expect(await screen.findByText('ker-workspace-e2')).toBeTruthy()
  })

  it('a reload on #/aop/<id> shows that AOP workspace', async () => {
    window.location.hash = '#/aop/aop-2'
    render(<App />)
    expect(await screen.findByText('aop-workspace-aop-2')).toBeTruthy()
  })

  it('opening AOP B after AOP A shows B, and the browser Back button returns to A', async () => {
    window.location.hash = '#/aop/aop-1'
    render(<App />)
    await screen.findByText('aop-workspace-aop-1')
    window.location.hash = '#/aop/aop-2'
    await screen.findByText('aop-workspace-aop-2')
    window.history.back()
    await screen.findByText('aop-workspace-aop-1')
  })

  it('the screen follows the address when it changes to the console or a KER', async () => {
    window.location.hash = '#/ker/e1'
    render(<App />)
    await screen.findByText('ker-workspace-e1')
    window.location.hash = '#/console/ker'
    await search()
    window.location.hash = '#/ker/e2'
    await screen.findByText('ker-workspace-e2')
  })
})
