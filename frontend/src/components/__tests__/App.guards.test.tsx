/**
 * Site map findings 10, 12 and 14: the Explorer is for visitors only, an address with
 * nothing to show lands on the Projects list, a saved project replaces the blank form,
 * and the KE workspace header carries the account menu like the other workspaces.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const state = vi.hoisted(() => ({ signedIn: true, authEnabled: true, opts: null as Record<string, string> | null }))

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => Promise.resolve({ data: { is_configured: true, caller_key_set: true, ncbi_api_key_set: false } })),
    post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: state.signedIn, authEnabled: state.authEnabled, user: null, projects: [],
    refresh: () => {}, rights: 'full', may: () => true, setProject: () => {} }),
  getActiveProject: () => 'p1',
  getToken: () => 'a-token',
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
}))
vi.mock('../../explorer/engine', () => ({
  EXPLORER_CSS: '', EXPLORER_DATA_URL: '/x.json',
  mountExplorer: (_h: unknown, _d: unknown, opts: Record<string, string>) => { state.opts = opts; return () => {} },
}))
vi.mock('../PlatformStatus', () => ({ default: () => <span>platform</span> }))
vi.mock('../AccountMenu', () => ({ default: () => <span>account-menu</span> }))
vi.mock('../Console', () => ({ default: ({ page }: { page?: React.ReactNode }) => <div>console-screen{page}</div> }))
vi.mock('../ProjectConsole', () => ({ default: () => <div>project-screen</div> }))
vi.mock('../ProjectSettings', () => ({
  default: ({ onDone }: { onDone: (id: string) => void }) => <button onClick={() => onDone('p9')}>save-project</button>,
}))
vi.mock('../KeTab', () => ({
  default: () => null,
  KE_SECTIONS: [],
  KePage: () => <div>ke-workspace-page</div>,
}))

import App from '../../App'

beforeEach(() => {
  state.signedIn = true; state.authEnabled = true; state.opts = null
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: true, json: () => Promise.resolve({}) })))
})

describe('the Explorer is for visitors', () => {
  it('a signed-in user opening it lands on the console and Back does not loop', async () => {
    window.location.hash = '#/console'
    const before = window.history.length
    window.location.hash = '#/explorer'
    const grown = window.history.length
    render(<App />)
    expect(await screen.findByText('console-screen')).toBeTruthy()
    expect(window.location.hash).toBe('#/console')
    expect(window.history.length).toBe(grown)   // replaced, not pushed
    expect(grown).toBe(before + 1)              // the only entry added is the one the test typed
  })

  it('local mode (no sign-in) has no Explorer anywhere: its address lands on the console', async () => {
    state.authEnabled = false     // session.ts: signedIn = !authEnabled || !!user, so signed in with no user
    window.location.hash = '#/console'
    window.location.hash = '#/explorer'
    const grown = window.history.length
    const { container } = render(<App />)
    expect(await screen.findByText('console-screen')).toBeTruthy()
    expect(window.location.hash).toBe('#/console')
    expect(window.history.length).toBe(grown)
    expect(state.opts).toBeNull()                                    // the Explorer never mounted
    expect(container.querySelector('a[href*="explorer"], a[href="#/landing"]')).toBeNull()
    expect(screen.queryByText('Sign in')).toBeNull()                 // nor the landing page
  })

  it('a visitor sees it, and its logo and Sign in go to the landing page only', async () => {
    state.signedIn = false
    window.location.hash = '#/explorer'
    render(<App />)
    await waitFor(() => expect(state.opts).not.toBeNull())
    expect(state.opts).toMatchObject({ homeHref: '#/landing', signInHref: '#/landing', signInLabel: 'Sign in' })
  })

  it('no screen of the signed-in app links to it', () => {
    const files = import.meta.glob(['../../**/*.{ts,tsx}', '!../../**/__tests__/**', '!../../test/**'],
      { query: '?raw', import: 'default', eager: true }) as Record<string, string>
    const allowed = ['LandingPage.tsx', 'ExplorerPage.tsx', 'useHashRoute.ts', 'explorer/engine.ts', 'App.tsx']
    const links = Object.entries(files)
      .filter(([p, t]) => !allowed.some((a) => p.endsWith(a)) && /#\/explorer|navigate\('explorer'|hashFor\('explorer'/.test(t))
      .map(([p]) => p)
    expect(links).toEqual([])
    expect(files['../../App.tsx']).not.toMatch(/href=.#\/explorer|navigate\('explorer'/)
  })
})

describe('addresses with nothing to show', () => {
  it('#/project with no id shows the Projects list', async () => {
    window.location.hash = '#/project'
    render(<App />)
    expect(await screen.findByText('console-screen')).toBeTruthy()
    await waitFor(() => expect(window.location.hash).toBe('#/console/projects'))
  })

  it('a saved new project replaces the blank form in the history', async () => {
    window.location.hash = '#/project/new'
    render(<App />)
    const before = window.history.length
    fireEvent.click(await screen.findByText('save-project'))
    await waitFor(() => expect(window.location.hash).toBe('#/project/p9'))
    expect(window.history.length).toBe(before)
  })
})

describe('the KE workspace header', () => {
  it('has the account menu, About and Docs like the other workspaces', async () => {
    window.location.hash = '#/ke/1'
    render(<App />)
    expect(await screen.findByText('ke-workspace-page')).toBeTruthy()
    expect(screen.getByText('account-menu')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'About' })).toBeTruthy()
    const docs = screen.getByRole('link', { name: /^Docs/ })
    expect(docs.getAttribute('target')).toBe('_blank')
  })
})
