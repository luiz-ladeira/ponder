/**
 * Review fixes: the Explorer does not wait for the session, a late AOP reply cannot
 * switch the project after the reader moved on, and a change of screen moves focus
 * to the page and sets the tab title.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'

const state = vi.hoisted(() => ({
  loading: false, token: '', opts: null as Record<string, string> | null,
  setProject: vi.fn(), aopReplies: [] as Array<(rows: unknown[]) => void>,
}))

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => url === '/api/aops'
      ? new Promise((resolve) => { state.aopReplies.push((data) => resolve({ data })) })
      : Promise.resolve({ data: { is_configured: true, caller_key_set: true, ncbi_api_key_set: false } })),
    post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: state.loading, signedIn: !state.loading, authEnabled: false, user: null, projects: [],
    refresh: () => {}, rights: 'full', may: () => true, setProject: state.setProject }),
  getActiveProject: () => 'p1',
  getToken: () => state.token,
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
}))
vi.mock('../../explorer/engine', () => ({
  EXPLORER_CSS: '', EXPLORER_DATA_URL: '/x.json',
  mountExplorer: (_h: unknown, _d: unknown, opts: Record<string, string>) => { state.opts = opts; return () => {} },
}))
vi.mock('../PlatformStatus', () => ({ default: () => <span>platform</span> }))
vi.mock('../AccountMenu', () => ({ default: () => <span>account-menu</span> }))
vi.mock('../aop/AopWorkspace', () => ({ default: ({ params }: { params: string[] }) => <div>aop-{params[0]}</div> }))
vi.mock('../KeTab', () => ({ default: () => null, KE_SECTIONS: [], KePage: ({ keId }: { keId: string }) => <div>ke-page-{keId}</div> }))

import App from '../../App'

beforeEach(() => {
  state.loading = false; state.token = ''; state.opts = null
  state.setProject.mockClear(); state.aopReplies = []
  document.title = ''
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: true, json: () => Promise.resolve({}) })))
})

describe('the Explorer does not wait for the session', () => {
  it('a visitor with no stored token sees it while the session is still loading', async () => {
    state.loading = true
    window.location.hash = '#/explorer'
    render(<App />)
    await waitFor(() => expect(state.opts).not.toBeNull())
    expect(screen.queryByText('Connecting…')).toBeNull()
  })

  it('a stored token still waits for the session', () => {
    state.loading = true; state.token = 'a-token'
    window.location.hash = '#/explorer'
    render(<App />)
    expect(screen.getByText('Connecting…')).toBeTruthy()
  })
})

describe('an AOP opened by address', () => {
  const row = (id: string, project: string) => ({ id, project_id: project, project_ids: [project] })

  it('a late reply for the AOP the reader left does not ask about it', async () => {
    window.location.hash = '#/aop/a'
    render(<App />)
    await waitFor(() => expect(state.aopReplies).toHaveLength(1))
    act(() => { window.location.hash = '#/aop/b' })
    await waitFor(() => expect(state.aopReplies).toHaveLength(2))
    await act(async () => { state.aopReplies[1]([row('b', 'pB')]) })
    await act(async () => { state.aopReplies[0]([row('a', 'pA')]) })
    // Only the AOP the reader is on asks; the project changes when they agree.
    expect((await screen.findByRole('dialog')).textContent).toContain('project pB')
    expect(state.setProject).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: "Switch to pB" }))
    expect(state.setProject).toHaveBeenCalledTimes(1)
    expect(state.setProject).toHaveBeenCalledWith('pB')
  })
})

describe('a change of screen', () => {
  it('sets the title and moves focus to the page, but not on the first load', async () => {
    window.location.hash = '#/ke/1'
    render(<App />)
    await screen.findByText('ke-page-1')
    expect(document.title).toBe('KE 1 · KE workspace · Ponder')
    expect(document.activeElement).toBe(document.body)
    act(() => { window.location.hash = '#/ke/2' })
    await screen.findByText('ke-page-2')
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('main')))
  })
})
