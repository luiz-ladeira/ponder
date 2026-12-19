/**
 * Site map finding 14: a member who types an administrator tab's address lands on
 * Projects with the entry replaced; the console logo is a button to the Projects tab.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => Promise.resolve({ data:
      url === '/api/projects' ? { projects: [] } : url === '/api/evaluations' ? [] : { users: [], projects: [], evaluations: [] } })),
    post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import Console from '../Console'
import type { SessionState, User } from '../../session'

const USER: User = { id: 'u-7', name: 'M. Example', email: 'm@example.test', affiliation: '',
  role: 'user', must_change_password: false, memberships: [] }
const session = (user: User): SessionState => ({
  loading: false, authEnabled: true, user, projects: [], activeProject: null, rights: 'full',
  signedIn: true, matrix: null, may: () => true, isAdmin: user.role === 'admin',
  setProject: () => undefined, refresh: async () => undefined, signOut: async () => undefined,
})
const props = { onOpenProject: () => {}, onOpenEvaluation: () => {}, onAbout: () => {} }

beforeEach(() => { window.location.hash = '#/console/account' })

describe('console guards', () => {
  it.each(['users', 'users/abc', 'rights', 'performance'])('a member opening #/console/%s lands on Projects', async (tail) => {
    window.location.hash = '#/console'
    window.location.hash = '#/console/' + tail
    const len = window.history.length
    render(<Console session={session(USER)} {...props} />)
    await waitFor(() => expect(window.location.hash).toBe('#/console/projects'))
    expect(window.history.length).toBe(len)
    expect(screen.queryByText(/Rights/)).toBeNull()
  })

  it('the logo goes to the Projects tab', async () => {
    render(<Console session={session(USER)} {...props} />)
    await userEvent.click(screen.getByRole('link', { name: 'Ponder, Projects' }))
    expect(window.location.hash).toBe('#/console/projects')
  })
})
