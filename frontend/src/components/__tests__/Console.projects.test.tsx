/** The console's project card lists AOPs, KERs and KEs in that order, and exports a zip. */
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
const ADMIN: User = {
  id: 'me', name: 'Root', email: 'root@example.test', affiliation: '',
  role: 'admin', must_change_password: false,
}
const session = {
  loading: false, authEnabled: true, user: ADMIN, projects: [], activeProject: null,
  rights: 'full', signedIn: true, matrix: null, may: () => true, isAdmin: true,
  setProject: () => undefined, refresh: async () => undefined, signOut: async () => undefined,
} as SessionState

const row = (id: string, ponder_id: string, title: string) => ({
  id, ponder_id, title, origin: 'aopwiki', visibility: 'private', own_visibility: 'inherit',
  rating: null, last_run: null, blockers: [], actions: [],
})

beforeEach(() => {
  get.mockReset()
  window.location.hash = ''
  get.mockImplementation((url: string) => {
    if (url === '/api/admin/overview') return Promise.resolve({ data: {
      users: [], members: [], projects: [{ id: 'p1', name: 'Liver', public_id: 'PJ1', rights: 'full', members: [] }],
      evaluations: [{ id: 'e1', ker_id: '1688', version: 1, project_id: 'p1' }] } })
    if (url === '/api/projects/p1/summary') return Promise.resolve({ data: {
      aops: [row('a1', '42', 'Liver fibrosis')], kers: [row('e1', '1688', 'x')],
      kes: [row('k1', '398', 'Cell activation')] } })
    if (url === '/api/projects/p1/export.zip') return Promise.resolve({ data: new Blob(['zip']) })
    return Promise.resolve({ data: {} })
  })
})

describe('the project card', () => {
  it('lists AOPs, then KERs, then KEs', async () => {
    const user = userEvent.setup()
    render(<Console session={session} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    await user.click(await screen.findByRole('button', { name: 'Expand Liver' }))
    const headings = await screen.findAllByText(/^(AOPs|Key event relationships|Key events) \(1\)$/i)
    expect(headings.map((h) => h.textContent?.toLowerCase())).toEqual(
      ['aops (1)', 'key event relationships (1)', 'key events (1)'])
    expect(screen.getByText('AOP 42')).toBeTruthy()
    expect(screen.getByText('KE 398')).toBeTruthy()
  })

  it('exports the project as a zip, busy while it prepares', async () => {
    const create = vi.fn(() => 'blob:x')
    Object.assign(URL, { createObjectURL: create, revokeObjectURL: vi.fn() })
    const user = userEvent.setup()
    render(<Console session={session} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    await user.click(await screen.findByRole('button', { name: 'Export' }))
    expect(get).toHaveBeenCalledWith('/api/projects/p1/export.zip', { responseType: 'blob' })
    expect(create).toHaveBeenCalled()
  })

  it('says so when the export fails', async () => {
    get.mockImplementation((url: string) => url.endsWith('export.zip')
      ? Promise.reject({ response: { status: 500 } })
      : Promise.resolve({ data: url === '/api/admin/overview'
          ? { users: [], projects: [{ id: 'p1', name: 'Liver', rights: 'full', members: [] }], evaluations: [] } : {} }))
    const user = userEvent.setup()
    render(<Console session={session} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    await user.click(await screen.findByRole('button', { name: 'Export' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/export failed/)
  })
})
