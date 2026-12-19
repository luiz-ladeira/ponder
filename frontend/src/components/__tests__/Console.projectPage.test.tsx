/** A project page renders inside the console: the left panel stays, Projects is current. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import Console from '../Console'
import ProjectConsole from '../ProjectConsole'
import ProjectSettings from '../ProjectSettings'
import type { SessionState } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const session = {
  loading: false, authEnabled: true, user: { id: 'me', name: 'Ann', email: 'a@x.test', affiliation: '',
    role: 'user', must_change_password: false },
  projects: [], activeProject: null, rights: 'full', signedIn: true, matrix: null, may: () => true,
  isAdmin: false, setProject: () => undefined, refresh: async () => undefined,
  signOut: async () => undefined,
} as unknown as SessionState

const summary = {
  project: { id: 'p1', public_id: 'PJ1', name: 'Liver study', description: '', start_mode: null,
    visibility: 'private', owner_id: 'me' },
  rights: 'full', is_owner: true, capabilities: ['read', 'assess'], aops: [], kers: [], kes: [],
}

beforeEach(() => {
  get.mockReset()
  get.mockImplementation((url: string) => Promise.resolve({ data:
    url === '/api/projects' ? { projects: [] } : url.endsWith('/summary') ? summary : [] }))
})

const noop = () => undefined
const project = (
  <ProjectConsole projectId="p1" session={session} onBack={noop} onSettings={noop} onNewKer={noop}
    onAssembleAop={noop} onOpenAop={noop} onOpenEvaluation={noop} />
)

describe('a project page in the console', () => {
  it('shows the project beside the left panel, with Projects as the current section', async () => {
    render(<Console session={session} page={project} onOpenProject={noop} onOpenEvaluation={noop} />)
    expect(await screen.findByRole('heading', { name: 'Liver study' })).toBeTruthy()
    const nav = screen.getByRole('navigation', { name: 'Console sections' })
    expect(nav.querySelector('[aria-current="page"]')?.textContent).toBe('Projects')
    expect(screen.getByRole('button', { name: 'KERs' })).toBeTruthy()
    // The Projects tab's own list is replaced, not stacked under the page.
    expect(screen.queryByRole('heading', { name: 'Projects' })).toBeNull()
  })

  it('shows the new-project form the same way', async () => {
    render(<Console session={session} page={<ProjectSettings isAdmin={false} onDone={noop} onCancel={noop} />}
      onOpenProject={noop} onOpenEvaluation={noop} />)
    expect(await screen.findByRole('heading', { name: 'New project' })).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Console sections' })).toBeTruthy()
  })

  it('leaves the page when another section is chosen', async () => {
    const onLeavePage = vi.fn()
    render(<Console session={session} page={project} onLeavePage={onLeavePage}
      onOpenProject={noop} onOpenEvaluation={noop} />)
    await screen.findByRole('heading', { name: 'Liver study' })
    await userEvent.click(screen.getByRole('button', { name: 'Account' }))
    expect(onLeavePage).toHaveBeenCalledOnce()
  })

  it('opens the tab named in the hash, and a chosen tab replaces the hash', async () => {
    window.location.hash = '#/console/ker'
    render(<Console session={session} onOpenProject={noop} onOpenEvaluation={noop} />)
    const nav = screen.getByRole('navigation', { name: 'Console sections' })
    await waitFor(() => expect(nav.querySelector('[aria-current="page"]')?.textContent).toBe('KERs'))
    await userEvent.click(screen.getByRole('button', { name: 'Account' }))
    expect(window.location.hash).not.toContain('ker')
    expect(nav.querySelector('[aria-current="page"]')?.textContent).toBe('Account')
    window.location.hash = ''
  })
})
