/**
 * Navigation audit, the shell: a skip link and a labelled <main> on the workspaces, a tab title
 * that names the screen and the item, focus left where a navigation had it, the back link of a
 * pasted address, one account menu for both shells, and a fresh workspace per item.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { useEffect, useState } from 'react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => Promise.resolve({
      data: url === '/api/jobs' ? { jobs: [] }
        : { is_configured: true, caller_key_set: true, ncbi_api_key_set: false },
    })),
    post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: true, authEnabled: false, user: null,
    refresh: () => {}, rights: 'full', may: () => true, setProject: () => {}, activeProject: null }),
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
  runningJobCount: async () => 0,
}))
vi.mock('../Console', () => ({
  default: ({ accountMenu, onOpenEvaluation, page }: { accountMenu?: React.ReactNode; onOpenEvaluation: (id: string) => void; page?: React.ReactNode }) => (
    <div>console-screen{accountMenu}{page}
      <nav aria-label="Console sections"><button onClick={() => { window.location.hash = '#/console/ke' }}>tab-ke</button></nav>
      <div role="group" aria-label="Account and help"><button>header-btn</button></div>
      <main><button onClick={() => onOpenEvaluation('e-1')}>open-ker</button></main>
    </div>),
}))
vi.mock('../ProjectSettings', () => ({ default: () => <div>settings-screen</div> }))
vi.mock('../ProjectConsole', () => ({
  default: () => <div>project-screen<button onClick={() => { window.location.hash = '#/project/p1/settings' }}>open-settings</button></div>,
}))
vi.mock('../AccountMenu', () => ({ default: () => <span>account-menu</span> }))
vi.mock('../PlatformStatus', () => ({
  default: ({ onOpenJob }: { onOpenJob: (j: Record<string, unknown>) => void }) => (
    <button onClick={() => onOpenJob({ id: 'job-9', kind: 'ker', status: 'failed' })}>open-failed-job</button>),
}))
vi.mock('../JobProgress', () => ({ default: ({ jobId }: { jobId: string }) => <div>progress-{jobId}</div> }))
vi.mock('../KeTab', async (orig) => ({
  ...(await orig<typeof import('../KeTab')>()),
  KePage: ({ keId }: { keId: string }) => <div>ke-page-{keId}</div>,
}))
vi.mock('../EvaluationPanel', async (orig) => ({
  ...(await orig<typeof import('../EvaluationPanel')>()),
  default: ({ evalId, onKerLoaded }: { evalId: string; onKerLoaded?: (i: { title: string }) => void }) => {
    const [typed, setTyped] = useState('')
    // Only KER e-1 ever answers; e-2 stays loading, as a failed or slow one would.
    useEffect(() => { if (evalId === 'e-1') onKerLoaded?.({ title: 'KER 1 · v1' }) }, [evalId, onKerLoaded])
    return <div>ker-workspace-{evalId}
      <input aria-label="draft" value={typed} onChange={(e) => setTyped(e.target.value)} /></div>
  },
}))

import App from '../../App'

beforeEach(() => { window.location.hash = ''; sessionStorage.clear() })

describe('the workspace shells', () => {
  it('the KE and KER workspaces start with a skip link to a labelled, focusable main', async () => {
    window.location.hash = '#/ke/123'
    const { unmount } = render(<App />)
    await screen.findByText('ke-page-123')
    const main = screen.getByRole('main', { name: 'KE workspace' })
    expect(main.id).toBe('main')
    expect(main.getAttribute('tabindex')).toBe('-1')
    expect(screen.getByText('Skip to main content').getAttribute('href')).toBe('#main')
    unmount()

    window.location.hash = '#/ker/e-1'
    render(<App />)
    await screen.findByText('ker-workspace-e-1')
    expect(screen.getByRole('main', { name: 'KER workspace' }).id).toBe('main')
    expect(screen.getByText('Skip to main content')).toBeTruthy()
  })

  it('the account menu of the workspace header is the one the console shows', async () => {
    window.location.hash = '#/console/ker'
    render(<App />)
    expect(await screen.findByText('account-menu')).toBeTruthy()
  })
})

describe('the tab title', () => {
  it('names the console tab, and the KE and KER where known', async () => {
    window.location.hash = '#/console/ker'
    render(<App />)
    await screen.findByText('console-screen', { exact: false })
    await waitFor(() => expect(document.title).toBe('KERs · Console · Ponder'))
    act(() => { window.location.hash = '#/ke/123' })
    await waitFor(() => expect(document.title).toBe('KE 123 · KE workspace · Ponder'))
    act(() => { window.location.hash = '#/console/methods/PM1' })
    await waitFor(() => expect(document.title).toBe('Method PM1 · Methods · Console · Ponder'))
  })
})

describe('the tab title of other addresses', () => {
  it.each(['#/console/nope', '#/console/constructor', '#/console/toString'])(
    '%s is the Projects tab, not a property of the lookup table', async (hash) => {
      window.location.hash = hash
      render(<App />)
      await screen.findByText('console-screen', { exact: false })
      await waitFor(() => expect(document.title).toBe('Projects · Console · Ponder'))
    })

  it('a project, its settings and the new-project form each have their own', async () => {
    window.location.hash = '#/project/p1'
    render(<App />)
    await screen.findByText('project-screen', { exact: false })
    expect(document.title).toBe('Project · Ponder')
    fireEvent.click(screen.getByText('open-settings'))
    await screen.findByText('settings-screen')
    await waitFor(() => expect(document.title).toBe('Project settings · Ponder'))
    act(() => { window.location.hash = '#/project/new' })
    await waitFor(() => expect(document.title).toBe('New project · Ponder'))
  })

  it('a KER that has not loaded does not take the title of the one opened before', async () => {
    window.location.hash = '#/ker/e-1'
    render(<App />)
    await waitFor(() => expect(document.title).toBe('KER 1 · v1 · KER workspace · Ponder'))
    act(() => { window.location.hash = '#/ker/e-2' })
    await screen.findByText('ker-workspace-e-2')
    await waitFor(() => expect(document.title).toBe('KER workspace · Ponder'))
  })
})

describe('focus on a change of screen', () => {
  it('moves when it was on a header control, which is not a navigation of the page', async () => {
    window.location.hash = '#/console/ker'
    render(<App />)
    const btn = await screen.findByText('header-btn')
    btn.focus()
    act(() => { window.location.hash = '#/ke/5' })
    await screen.findByText('ke-page-5')
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('main', { name: 'KE workspace' })))
  })

  it('moves to the page when a project page is replaced by its settings', async () => {
    window.location.hash = '#/project/p1'
    render(<App />)
    const open = await screen.findByText('open-settings')
    open.focus()
    fireEvent.click(open)
    await screen.findByText('settings-screen')
    await waitFor(() => expect(document.activeElement?.tagName).toBe('MAIN'))
  })

  it('after Back to the console, lands on the console page, not the shell that was left', async () => {
    window.location.hash = '#/ker/e-1'
    render(<App />)
    await screen.findByText('ker-workspace-e-1')
    ;(document.activeElement as HTMLElement | null)?.blur()
    act(() => { window.location.hash = '#/console/ker' })
    await screen.findByText('console-screen', { exact: false })
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('main')))
  })

  it('is not moved when it is already inside a navigation', async () => {
    window.location.hash = '#/console/ker'
    render(<App />)
    const tab = await screen.findByText('tab-ke')
    tab.focus()
    fireEvent.click(tab)
    await waitFor(() => expect(window.location.hash).toBe('#/console/ke'))
    expect(document.activeElement).toBe(tab)
  })

  it('goes to the page when it was elsewhere', async () => {
    window.location.hash = '#/console/ker'
    render(<App />)
    await screen.findByText('tab-ke')
    ;(document.activeElement as HTMLElement | null)?.blur()
    act(() => { window.location.hash = '#/ke/5' })
    await screen.findByText('ke-page-5')
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('main', { name: 'KE workspace' })))
  })
})

describe('the back link of a pasted address', () => {
  it.each([['#/ke/7', 'ke', '← KEs'], ['#/ker/e-1', 'ker', '← KERs']])(
    '%s leads to the tab of its own kind', async (hash, tab, label) => {
      window.location.hash = hash
      render(<App />)
      const back = await screen.findByTitle('Back to where you came from')
      expect(back.textContent).toContain(label)
      fireEvent.click(back)
      await screen.findByText('console-screen', { exact: false })
      expect(window.location.hash).toBe(`#/console/${tab}`)
    })
})

describe('opening items and runs', () => {
  it('a workspace is fresh for each item, not the last one with its state', async () => {
    window.location.hash = '#/ker/e-1'
    render(<App />)
    fireEvent.change(await screen.findByLabelText('draft'), { target: { value: 'typed' } })
    act(() => { window.location.hash = '#/ker/e-2' })
    await screen.findByText('ker-workspace-e-2')
    expect((screen.getByLabelText('draft') as HTMLInputElement).value).toBe('')
  })

  it('a finished job with no evaluation opens its run page, not nothing', async () => {
    window.location.hash = '#/ke/1'
    render(<App />)
    fireEvent.click(await screen.findByText('open-failed-job'))
    expect(await screen.findByText('progress-job-9', {}, { timeout: 3000 })).toBeTruthy()
    expect(window.location.hash).toBe('#/run/job-9')
  })
})
