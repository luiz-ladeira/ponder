/**
 * Navigation audit 2026-12-21, findings 3, 4, 5, 6, 11 and 13 in the console:
 * Back to a bare #/console, focus that stays on the tab list, the skip link,
 * tabs and Open as real links, the shared account menu.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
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
import AccountMenu from '../AccountMenu'
import type { SessionState, User } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

const ADMIN: User = {
  id: 'me', name: 'Root', email: 'root@example.test', affiliation: '',
  role: 'admin', must_change_password: false,
}
const MEMBER: User = { ...ADMIN, id: 'u-7', name: 'M. Example', role: 'user', memberships: [] }

function session(user: User = ADMIN, extra: Partial<SessionState> = {}): SessionState {
  return {
    loading: false, authEnabled: true, user, projects: [], activeProject: null,
    rights: 'full', signedIn: true, matrix: null, may: () => true,
    isAdmin: user.role === 'admin', setProject: () => undefined,
    refresh: async () => undefined, signOut: async () => undefined, ...extra,
  }
}

const nav = () => within(screen.getByRole('navigation', { name: 'Console sections' }))
const props = { onOpenProject: () => undefined, onOpenEvaluation: () => undefined }

beforeEach(() => {
  get.mockReset()
  window.location.hash = ''
  get.mockImplementation((url: string) => {
    if (url === '/api/admin/overview') {
      return Promise.resolve({ data: { users: [ADMIN, MEMBER], projects: [
        { id: 'p1', name: 'Liver', members: [] }], evaluations: [] } })
    }
    if (String(url).startsWith('/api/admin/users/')) {
      return Promise.resolve({ data: MEMBER, headers: { etag: 'W/"1"' } })
    }
    if (url === '/api/projects') return Promise.resolve({ data: { projects: [] } })
    if (url === '/api/evaluations') return Promise.resolve({ data: [] })
    return Promise.resolve({ data: {} })
  })
})

describe('focus on arrival', () => {
  it('a page opened on a tab starts with focus outside the page, so the skip link comes first', async () => {
    window.location.hash = '#/console/account'
    render(<Console session={session(MEMBER)} {...props} />)
    await waitFor(() => expect(nav().getByRole('link', { name: 'Account' }).getAttribute('aria-current')).toBe('page'))
    expect(document.activeElement).toBe(document.body)
  })

  it('the account and help controls are a labelled group, not a second navigation', async () => {
    render(<Console session={session(MEMBER)} {...props} />)
    await screen.findByRole('group', { name: 'Account and help' })
    expect(screen.getAllByRole('navigation')).toHaveLength(1)
  })
})

describe('Back to a bare #/console', () => {
  it('shows Projects, not the tab that was open', async () => {
    window.location.hash = '#/console/account'
    render(<Console session={session(MEMBER)} {...props} />)
    await waitFor(() => expect(nav().getByRole('link', { name: 'Account' }).getAttribute('aria-current')).toBe('page'))
    act(() => { window.location.hash = '#/console' })
    await waitFor(() => expect(nav().getByRole('link', { name: 'Projects' }).getAttribute('aria-current')).toBe('page'))
    expect(nav().getByRole('link', { name: 'Account' }).getAttribute('aria-current')).toBeNull()
  })

  it('closing a deep-linked drawer stays on the Users tab', async () => {
    window.location.hash = '#/console/users/u-7'
    render(<Console session={session(ADMIN)} {...props} />)
    await userEvent.setup().click(await screen.findByRole('button', { name: /^Close the panel/ }))
    await waitFor(() => expect(window.location.hash).toBe('#/console/users'))
    expect(nav().getByRole('link', { name: 'Users' }).getAttribute('aria-current')).toBe('page')
  })

  it('does not leave the app when Back already closed the drawer', async () => {
    const user = userEvent.setup()
    render(<Console session={session(ADMIN)} {...props} />)
    await user.click(nav().getByRole('link', { name: 'Users' }))
    await user.click(await screen.findByRole('link', { name: 'Edit the account of M. Example' }))
    await screen.findByRole('dialog')
    window.history.back()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    // Deep-link into a drawer now: there is no entry of ours behind it.
    const back = vi.spyOn(window.history, 'back')
    act(() => { window.location.hash = '#/console/users/me' })
    await user.click(await screen.findByRole('button', { name: /^Close the panel/ }))
    expect(back).not.toHaveBeenCalled()
    back.mockRestore()
  })
})

describe('focus and the skip link', () => {
  it('has a skip link first, and a labelled main it can reach', () => {
    render(<Console session={session(MEMBER)} {...props} />)
    const skip = screen.getByRole('link', { name: 'Skip to main content' })
    const main = screen.getByRole('main', { name: 'Console content' })
    expect(main.id).toBe('main')
    expect(main.tabIndex).toBe(-1)
    expect(document.body.querySelector('a')).toBe(skip)
    fireEvent.click(skip)
    expect(document.activeElement).toBe(main)
  })

  it('keeps focus on the tab list when a tab is chosen from the keyboard', async () => {
    const user = userEvent.setup()
    render(<Console session={session(MEMBER)} {...props} />)
    const account = nav().getByRole('link', { name: 'Account' })
    account.focus()
    await user.keyboard('{Enter}')
    await waitFor(() => expect(window.location.hash).toBe('#/console/account'))
    expect(document.activeElement).toBe(account)
  })

  it('moves focus to the page when the address changes from outside the tab list', async () => {
    render(<Console session={session(MEMBER)} {...props} />)
    act(() => { window.location.hash = '#/console/account' })
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('main')))
  })
})

describe('real links', () => {
  it('tabs carry their address, and a modified click is left to the browser', async () => {
    render(<Console session={session(MEMBER)} {...props} />)
    const ker = nav().getByRole('link', { name: 'KERs' })
    expect(ker.getAttribute('href')).toBe('#/console/ker')
    fireEvent.click(ker, { ctrlKey: true })
    expect(window.location.hash).toBe('')
    fireEvent.click(ker)
    await waitFor(() => expect(window.location.hash).toBe('#/console/ker'))
  })

  it('Open on a project is a link to the project, a plain click goes through the caller', async () => {
    const onOpenProject = vi.fn()
    render(<Console session={session(ADMIN)} {...props} onOpenProject={onOpenProject} />)
    const open = await screen.findByRole('link', { name: 'Open Liver' })
    expect(open.getAttribute('href')).toBe('#/project/p1')
    fireEvent.click(open, { shiftKey: true })
    expect(onOpenProject).not.toHaveBeenCalled()
    fireEvent.click(open)
    expect(onOpenProject).toHaveBeenCalledWith('p1')
  })
})

describe('the header account menu', () => {
  it('shows the menu it is given instead of a second Logout', () => {
    render(<Console session={session(MEMBER)} {...props}
                    accountMenu={<span>shared-account-menu</span>} />)
    const header = within(screen.getByRole('banner'))
    expect(header.getByText('shared-account-menu')).toBeTruthy()
    expect(header.queryByRole('button', { name: 'Logout' })).toBeNull()
  })
})

describe('AccountMenu', () => {
  const withProjects = (setProject = vi.fn()) => session(MEMBER, {
    projects: [{ id: 'p1', name: 'Liver' }, { id: 'p2', name: 'Skin' }] as SessionState['projects'],
    activeProject: { id: 'p1', name: 'Liver' } as SessionState['activeProject'], setProject,
  })

  it('names the trigger by the account', () => {
    render(<AccountMenu session={withProjects()} />)
    expect(screen.getByRole('button', { name: 'Account: M. Example' })).toBeTruthy()
  })

  it('sends the key and the password to Settings and Account, with no panel of its own', async () => {
    const user = userEvent.setup()
    render(<AccountMenu session={withProjects()} />)
    await user.click(screen.getByRole('button', { name: 'Account: M. Example' }))
    expect(screen.queryByLabelText(/API key/)).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Set API key' }))
    expect(window.location.hash).toBe('#/console/settings')
    expect(screen.queryByRole('dialog')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Account: M. Example' }))
    await user.click(screen.getByRole('button', { name: 'Change password' }))
    expect(window.location.hash).toBe('#/console/account')
  })

  it('has no Projects button for an administrator', async () => {
    const user = userEvent.setup()
    render(<AccountMenu session={{ ...withProjects(), user: ADMIN }} />)
    await user.click(screen.getByRole('button', { name: /^Account: Root/ }))
    expect(screen.queryByRole('button', { name: 'Projects' })).toBeNull()
  })

  it('walking the project list does not navigate; Open does', async () => {
    const setProject = vi.fn()
    const user = userEvent.setup()
    render(<AccountMenu session={withProjects(setProject)} />)
    await user.click(screen.getByRole('button', { name: 'Account: M. Example' }))
    await user.selectOptions(screen.getByRole('combobox', { name: 'Project' }), 'p2')
    expect(window.location.hash).toBe('')
    expect(setProject).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Open' }))
    expect(setProject).toHaveBeenCalledWith('p2')
    expect(window.location.hash).toBe('#/project/p2')
  })
})
