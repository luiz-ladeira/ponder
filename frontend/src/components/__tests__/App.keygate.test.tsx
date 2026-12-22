/**
 * The key step comes when an assessment is started, never on opening the app.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'

const session = vi.hoisted(() => ({
  state: { loading: false, signedIn: true, authEnabled: false, user: null as unknown, refresh: () => {}, rights: 'full', may: () => true },
}))
const status = vi.hoisted(() => ({ value: {} as Record<string, unknown> }))

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => Promise.resolve({ data: status.value })),
    post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => session.state,
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
}))
vi.mock('../LandingPage', () => ({ default: () => <div>landing-page</div> }))
vi.mock('../Console', () => ({
  default: ({ page }: { page?: React.ReactNode }) => <div>console-screen{page}</div>,
}))
vi.mock('../ProjectSettings', () => ({ default: () => <div>settings-screen</div> }))
vi.mock('../SetupWizard', () => ({
  default: ({ onComplete }: { onComplete: () => void }) => (
    <div>setup-wizard<button onClick={onComplete}>wizard-done</button></div>),
}))
vi.mock('../KeyStep', () => ({
  default: ({ onSaved }: { onSaved: () => void }) => (
    <div>key-step<button onClick={onSaved}>key-saved</button></div>),
}))
vi.mock('../KerEntry', () => ({ default: () => <div>ker-entry</div> }))
vi.mock('../ProjectConsole', () => ({
  default: ({ onNewKer }: { onNewKer: () => void }) => (
    <div>project-screen<button onClick={onNewKer}>start-assessment</button></div>),
}))

import App from '../../App'

const base = { ncbi_api_key_set: false, aopwiki_snapshot_exists: false, aopwiki_snapshot_size_mb: null,
  aopwiki_snapshot_mtime: null, aopwiki_snapshot_release: null }

describe('key step on starting an assessment', () => {
  beforeEach(() => {
    session.state = { ...session.state, signedIn: true, loading: false }
    window.location.hash = ''
  })

  it('signed out lands on the home page', () => {
    session.state = { ...session.state, signedIn: false }
    render(<App />)
    expect(screen.getByText('landing-page')).toBeTruthy()
  })

  it('signed in without a key lands on the console, not the wizard', async () => {
    status.value = { ...base, is_configured: true, key_ready: false }
    render(<App />)
    await screen.findByText('console-screen')
    expect(screen.queryByText('key-step')).toBeNull()
  })

  it('a project address renders inside the console, and so do its settings and the new-project form', async () => {
    status.value = { ...base, is_configured: true, key_ready: false }
    window.location.hash = '#/project/p1'
    const { unmount } = render(<App />)
    expect((await screen.findByText('console-screen')).textContent).toContain('project-screen')
    unmount()
    for (const hash of ['#/project/p1/settings', '#/project/new']) {
      window.location.hash = hash
      const view = render(<App />)
      expect((await screen.findByText(/^console-screen/)).textContent).toContain('settings-screen')
      view.unmount()
    }
  })

  it('starting an assessment without a key opens the key step, then proceeds', async () => {
    status.value = { ...base, is_configured: true, key_ready: false }
    window.location.hash = '#/project/p1'
    render(<App />)
    fireEvent.click(await screen.findByText('start-assessment'))
    await screen.findByText('key-step')
    fireEvent.click(screen.getByText('key-saved'))
    await screen.findByText('ker-entry')
  })

  it('a user with a key starts without interruption', async () => {
    status.value = { ...base, is_configured: false, key_ready: true }
    window.location.hash = '#/project/p1'
    render(<App />)
    fireEvent.click(await screen.findByText('start-assessment'))
    await screen.findByText('ker-entry')
    await waitFor(() => expect(screen.queryByText('key-step')).toBeNull())
  })
})
