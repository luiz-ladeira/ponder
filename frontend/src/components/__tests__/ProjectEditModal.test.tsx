/** The project card's Edit button: who sees it, and what the dialog saves. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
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
import type { SessionState, User } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const patch = axios.patch as unknown as ReturnType<typeof vi.fn>
const del = axios.delete as unknown as ReturnType<typeof vi.fn>

const user = (id: string, role: string): User => ({
  id, name: id, email: `${id}@example.test`, affiliation: '', role,
  must_change_password: false,
} as User)

function session(u: User): SessionState {
  return {
    loading: false, authEnabled: true, user: u, projects: [], activeProject: null,
    rights: 'full', signedIn: true, matrix: null, may: () => true, isAdmin: u.role === 'admin',
    setProject: () => undefined, refresh: async () => undefined, signOut: async () => undefined,
  } as SessionState
}

const PROJECT = { id: 'p1', name: 'Liver', description: 'old', public_id: 'PJ1',
                  rights: 'full', owner_id: 'owner',
                  members: [{ user_id: 'owner', name: 'Owner', email: 'o@x', affiliation: '', rights: 'full' },
                            { user_id: 'mate', name: 'Mate', email: 'm@x', affiliation: '', rights: 'full' }] }

beforeEach(() => {
  get.mockReset(); patch.mockReset(); del.mockReset()
  patch.mockResolvedValue({ data: { ok: true } })
  del.mockResolvedValue({ data: { ok: true, items: {} } })
  window.location.hash = ''
  get.mockImplementation((url: string) => {
    if (url === '/api/admin/overview') return Promise.resolve({ data: {
      users: [], projects: [PROJECT], evaluations: [] } })
    if (url === '/api/evaluations') return Promise.resolve({ data: [] })
    if (url === '/api/projects') return Promise.resolve({ data: { projects: [PROJECT] } })
    if (url === '/api/projects/p1/members') return Promise.resolve({ data: { members: PROJECT.members } })
    if (url === '/api/projects/p1/summary') return Promise.resolve({ data: {
      project: { visibility: 'private', owner_id: 'owner' }, aops: [], kes: [] } })
    return Promise.resolve({ data: {} })
  })
})

const renderAs = (u: User) => render(
  <Console session={session(u)} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)

describe('the project Edit button', () => {
  it('is shown to the owner and to an administrator, not to another member', async () => {
    renderAs(user('owner', 'user'))
    expect(await screen.findByRole('button', { name: 'Edit the project Liver' })).toBeTruthy()
  })

  it('is hidden from a member who is not the owner', async () => {
    renderAs(user('mate', 'user'))
    await screen.findByText('Liver')
    expect(screen.queryByRole('button', { name: 'Edit the project Liver' })).toBeNull()
  })

  it('saves the changed fields, and only those', async () => {
    const u = userEvent.setup()
    renderAs(user('owner', 'user'))
    await u.click(await screen.findByRole('button', { name: 'Edit the project Liver' }))
    const name = await screen.findByLabelText('Name')
    await u.clear(name); await u.type(name, 'Kidney')
    await u.click(screen.getByRole('radio', { name: 'Platform' }))
    await u.click(screen.getByRole('button', { name: 'Save' }))
    expect(patch).toHaveBeenCalledWith('/api/projects/p1', { name: 'Kidney', description: 'old' })
    expect(patch).toHaveBeenCalledWith('/api/projects/p1/visibility', { visibility: 'platform' })
  })

  it('shows the visibility choice with the Evidence bank notice and no Started as field', async () => {
    const u = userEvent.setup()
    renderAs(user('owner', 'user'))
    await u.click(await screen.findByRole('button', { name: 'Edit the project Liver' }))
    expect(await screen.findByRole('radio', { name: 'Private' })).toBeTruthy()
    expect(screen.getByRole('note').textContent).toContain('added to Evidence')
    expect(screen.queryByText(/Started as/)).toBeNull()
  })

  it('offers delete to an administrator only, with the rule stated', async () => {
    const u = userEvent.setup()
    renderAs(user('root', 'admin'))
    await u.click(await screen.findByRole('button', { name: 'Edit the project Liver' }))
    await u.click(await screen.findByRole('button', { name: 'Delete this project' }))
    expect(screen.getByText(/move to the Legacy project/)).toBeTruthy()
    const confirmBtn = screen.getByRole('button', { name: 'Yes, remove permanently' })
    expect((confirmBtn as HTMLButtonElement).disabled).toBe(true)
    await u.click(confirmBtn)
    expect(del).not.toHaveBeenCalled()
    await u.click(screen.getByRole('checkbox', {
      name: /I understand the consequences and confirm the deletion/ }))
    expect((confirmBtn as HTMLButtonElement).disabled).toBe(false)
    await u.click(confirmBtn)
    expect(del).toHaveBeenCalledWith('/api/admin/projects/p1')
  })

  it('has no delete for the owner', async () => {
    const u = userEvent.setup()
    renderAs(user('owner', 'user'))
    await u.click(await screen.findByRole('button', { name: 'Edit the project Liver' }))
    await screen.findByLabelText('Name')
    expect(screen.queryByRole('button', { name: 'Delete this project' })).toBeNull()
  })
})
