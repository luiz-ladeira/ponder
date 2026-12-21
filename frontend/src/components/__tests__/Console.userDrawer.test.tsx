/**
 * NU-04 in the console, and NP-04 beside the project-creation form.
 *
 * *NU-04 done when:* there is a deep link, Back closes the panel, and no
 * inline-row edit remains.
 *
 * *NP-04 done when:* a component test finds the notice beside the visibility
 * control and in the creation dialog. The visibility control is NU-10 and is
 * not built; what is asserted here is the creation form, and that the notice
 * is one component so the two places cannot drift.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import Console from '../Console'
import { EVIDENCE_BANK_NOTICE, EVIDENCE_BANK_NOTICE_TESTID } from '../EvidenceBankNotice'
import type { SessionState, User } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

const ADMIN: User = {
  id: 'me', name: 'Root', email: 'root@example.test', affiliation: '',
  role: 'admin', must_change_password: false,
}
const MEMBER: User = {
  id: 'u-7', name: 'M. Example', email: 'm@example.test', affiliation: 'Somewhere',
  role: 'user', must_change_password: false, memberships: [],
}

function session(user: User = ADMIN): SessionState {
  return {
    loading: false, authEnabled: true, user, projects: [], activeProject: null,
    rights: 'full', signedIn: true, matrix: null, may: () => true,
    isAdmin: user.role === 'admin',
    setProject: () => undefined,
    refresh: async () => undefined,
    signOut: async () => undefined,
  }
}

function serverAnswers() {
  get.mockImplementation((url: string) => {
    if (url === '/api/admin/overview') {
      return Promise.resolve({
        data: { users: [ADMIN, MEMBER], projects: [], evaluations: [] },
      })
    }
    if (String(url).startsWith('/api/admin/users/')) {
      return Promise.resolve({ data: MEMBER, headers: { etag: 'W/"1"' } })
    }
    if (url === '/api/admin/audit') return Promise.resolve({ data: { rows: [] } })
    return Promise.resolve({ data: {} })
  })
}

function renderConsole(user: User = ADMIN) {
  return render(
    <Console session={session(user)} onOpenProject={() => undefined}
             onOpenEvaluation={() => undefined} />,
  )
}

beforeEach(() => {
  get.mockReset()
  window.location.hash = ''
  serverAnswers()
})

describe('editing an account is a place', () => {
  it('writes the account into the hash when Edit is pressed', async () => {
    const user = userEvent.setup()
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    await user.click(await screen.findByRole('link', { name: 'Edit the account of M. Example' }))
    await waitFor(() => expect(window.location.hash).toBe('#/console/users/u-7'))
    expect(await screen.findByRole('dialog')).toBeDefined()
  })

  it('offers the drawer as a real link, so it can be copied', async () => {
    const user = userEvent.setup()
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    expect((await screen.findByRole('link', { name: 'Edit the account of M. Example' })).getAttribute('href'))
      .toBe('#/console/users/u-7')
  })

  it('opens the drawer and its tab when the hash is the entry point', async () => {
    window.location.hash = '#/console/users/u-7'
    renderConsole()
    expect(await screen.findByRole('dialog')).toBeDefined()
    expect(await screen.findByText(/Account of M. Example/)).toBeDefined()
  })

  it('closes the panel when the reader goes Back', async () => {
    const user = userEvent.setup()
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    await user.click(await screen.findByRole('link', { name: 'Edit the account of M. Example' }))
    await screen.findByRole('dialog')
    window.history.back()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('leaves no inline-row editor behind', async () => {
    const user = userEvent.setup()
    const { container } = renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    const rowsBefore = container.querySelectorAll('tbody tr').length
    await user.click(await screen.findByRole('link', { name: 'Edit the account of M. Example' }))
    await screen.findByRole('dialog')
    expect(container.querySelectorAll('tbody tr').length).toBe(rowsBefore)
    // The old row announced itself this way; nothing should now.
    expect(screen.queryByText(/^Editing /)).toBeNull()
  })
})

describe('NP-04, what is never private', () => {
  it('stands beside the project-creation form', async () => {
    renderConsole()
    const notice = await screen.findByTestId(EVIDENCE_BANK_NOTICE_TESTID)
    expect(notice.textContent).toContain(EVIDENCE_BANK_NOTICE.shared)
  })

  it('says which papers and mechanisms become visible, not only which statements', async () => {
    renderConsole()
    const notice = await screen.findByTestId(EVIDENCE_BANK_NOTICE_TESTID)
    expect(notice.textContent).toContain('papers a private project reads')
    expect(notice.textContent).toContain('under Evidence')
  })

  it('is shown to a user who cannot create a project either', async () => {
    get.mockImplementation((url: string) => {
      if (url === '/api/projects') return Promise.resolve({ data: { projects: [] } })
      if (url === '/api/evaluations') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: {} })
    })
    renderConsole(MEMBER)
    expect(await screen.findByTestId(EVIDENCE_BANK_NOTICE_TESTID)).toBeDefined()
  })
})

// Any approved user now starts a project (owner decision, reverses OD-02), so
// the creation entry is offered to everyone and the request route to non-admins.
describe('starting and joining projects', () => {
  it('offers a non-admin the request route and the New project button', async () => {
    get.mockImplementation((url: string) => {
      if (url === '/api/projects') return Promise.resolve({ data: { projects: [] } })
      if (url === '/api/evaluations') return Promise.resolve({ data: [] })
      return Promise.resolve({ data: {} })
    })
    renderConsole(MEMBER)
    expect(await screen.findByRole('button', { name: 'Request access' })).toBeDefined()
    expect(screen.getByRole('button', { name: 'New project' })).toBeDefined()
  })

  it('offers an administrator New project and no request route', async () => {
    renderConsole()
    expect(await screen.findByRole('button', { name: 'New project' })).toBeDefined()
    expect(screen.queryByRole('button', { name: 'Request access' })).toBeNull()
  })
})

describe('the console gives its controls names and confirms Disable', () => {
  it('names the role select and the invite fields', async () => {
    const user = userEvent.setup()
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    expect(await screen.findByRole('combobox', { name: 'Role of M. Example' })).toBeDefined()
    expect(screen.getByLabelText('Initial password')).toBeDefined()
    expect(screen.getByLabelText('Email')).toBeDefined()
  })

  it('does not disable an account on the first click, and says what it does', async () => {
    const user = userEvent.setup()
    const patch = axios.patch as unknown as ReturnType<typeof vi.fn>
    patch.mockReset()
    patch.mockResolvedValue({ data: {} })
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Users' }))
    await user.click(await screen.findByRole('button', { name: 'Disable the account of M. Example' }))
    expect(patch).not.toHaveBeenCalled()
    expect(screen.getByText(/memberships? is revoked|membership is revoked/i)).toBeDefined()
    await user.click(screen.getByRole('button', { name: 'Yes, disable' }))
    expect(patch).toHaveBeenCalledWith('/api/admin/users/u-7', { disabled: true })
  })

  it('labels every Rights checkbox with the level and the capability', async () => {
    get.mockImplementation((url: string) => {
      if (url === '/api/admin/overview') {
        return Promise.resolve({ data: { users: [ADMIN], projects: [], evaluations: [] } })
      }
      if (url === '/api/admin/rights') {
        return Promise.resolve({ data: {
          rights: ['full', 'curator'], capabilities: [{ key: 'run', label: 'Run an assessment' }],
          matrix: { run: ['full'] }, defaults: { run: ['full'] },
        } })
      }
      return Promise.resolve({ data: {} })
    })
    ;(axios.put as unknown as ReturnType<typeof vi.fn>).mockResolvedValue({ data: { warnings: [] } })
    const user = userEvent.setup()
    renderConsole()
    await user.click(screen.getByRole('button', { name: 'Rights' }))
    expect(await screen.findByRole('checkbox', { name: 'Curator may: Run an assessment' })).toBeDefined()
    expect(screen.getByRole('checkbox', { name: 'Full access may: Run an assessment' })).toBeDefined()
  })
})
