/**
 * Item 2: opening an AOP that lives in another project asks before switching the
 * project. From a link, Cancel leaves everything as it was; from an address
 * (reload, bookmark, Back) Cancel goes to the AOPs tab.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const state = vi.hoisted(() => ({ active: 'p1', setProject: vi.fn() }))

const ROWS = [
  { id: 'mine', aop_id: '42', title: 'T', version: 1, n_kers: 1, n_done: 1, project_id: 'p1', project_ids: ['p1'] },
  { id: 'other', aop_id: '43', title: 'T', version: 1, n_kers: 1, n_done: 1, project_id: 'p2', project_ids: ['p2'] },
]
vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => Promise.resolve({ data:
      url === '/api/aops' ? ROWS
      : url === '/api/kes' ? [{ id: '', ke_id: '1700', version: 1, complete: false, aops: ['42', '43'], kers: [] }]
      : { is_configured: true, caller_key_set: true, ncbi_api_key_set: false } })),
    post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: true, authEnabled: false, user: null,
    projects: [{ id: 'p1', name: 'Skin project' }, { id: 'p2', name: 'Liver project' }],
    refresh: () => {}, rights: 'full', may: () => true, setProject: state.setProject }),
  getActiveProject: () => state.active,
  getToken: () => 'a-token',
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
}))
vi.mock('../PlatformStatus', () => ({ default: () => <span>platform</span> }))
vi.mock('../AccountMenu', () => ({ default: () => <span>account</span> }))
vi.mock('../Console', async (orig) => ({
  ...(await orig<typeof import('../Console')>()),
  default: () => <div>console-screen</div>,
}))
vi.mock('../aop/AopWorkspace', () => ({ default: ({ params }: { params: string[] }) => <div>aop-{params[0]}</div> }))

import App from '../../App'

const QUESTION = /This AOP is in project Liver project\. Switch to it\?/

beforeEach(() => {
  state.active = 'p1'; state.setProject.mockReset()
  state.setProject.mockImplementation((id: string) => { state.active = id })
})

describe('an AOP link from a key event workspace', () => {
  async function openKe() {
    window.location.hash = '#/ke/1700'
    render(<App />)
    return screen.findByRole('link', { name: 'AOP 43' }, { timeout: 5000 })
  }

  it('asks before switching, and Cancel leaves the screen, the address and the project alone', async () => {
    fireEvent.click(await openKe())
    expect((await screen.findByRole('dialog')).textContent).toMatch(QUESTION)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(window.location.hash).toBe('#/ke/1700')
    expect(state.setProject).not.toHaveBeenCalled()
  })

  it('Switch sets the project and opens the AOP', async () => {
    fireEvent.click(await openKe())
    await screen.findByRole('dialog')
    fireEvent.click(screen.getByRole('button', { name: 'Switch to Liver project' }))
    expect(state.setProject).toHaveBeenCalledWith('p2')
    expect(await screen.findByText('aop-other')).toBeTruthy()
    expect(window.location.hash).toBe('#/aop/other')
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('a link into the active project opens at once, with no question', async () => {
    window.location.hash = '#/ke/1700'
    render(<App />)
    fireEvent.click(await screen.findByRole('link', { name: 'AOP 42' }))
    expect(await screen.findByText('aop-mine')).toBeTruthy()
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(state.setProject).not.toHaveBeenCalled()
  })
})

describe('an AOP opened by address', () => {
  it('in another project asks, and Cancel goes to the AOPs tab', async () => {
    window.location.hash = '#/aop/other'
    render(<App />)
    expect((await screen.findByRole('dialog')).textContent).toMatch(QUESTION)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(window.location.hash).toBe('#/console/aop'))
    expect(state.setProject).not.toHaveBeenCalled()
  })

  it('is described by its question, and Back out of it drops the ask without moving the screen', async () => {
    window.location.hash = '#/aop/other'
    render(<App />)
    const dialog = await screen.findByRole('dialog')
    expect(document.getElementById(dialog.getAttribute('aria-describedby') ?? '')?.textContent).toMatch(QUESTION)
    window.location.hash = '#/console/ker'
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(window.location.hash).toBe('#/console/ker')
    expect(state.setProject).not.toHaveBeenCalled()
  })

  it('Switch sets the project and stays on the AOP', async () => {
    window.location.hash = '#/aop/other'
    render(<App />)
    await screen.findByRole('dialog')
    fireEvent.click(screen.getByRole('button', { name: 'Switch to Liver project' }))
    expect(state.setProject).toHaveBeenCalledWith('p2')
    expect(window.location.hash).toBe('#/aop/other')
  })

  it('in the active project opens with no question', async () => {
    window.location.hash = '#/aop/mine'
    render(<App />)
    expect(await screen.findByText('aop-mine')).toBeTruthy()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(state.setProject).not.toHaveBeenCalled()
  })
})
