/**
 * NU-04 and NS-10.
 *
 * *NU-04 done when:* there is a deep link, Back closes the panel, and no
 * inline-row edit remains. The deep link and the Back behaviour are the
 * console's, and are tested in `Console.userDrawer.test.tsx`; what is tested
 * here is the drawer itself.
 *
 * *NS-10 done when:* a stale version gets 409, a non-admin gets 403, and the
 * panel never renders a secret.
 *
 * No server is reachable from this suite and no provider key exists, so the
 * three refusals are the ones the client is driven with, not ones a live API
 * produced. What this file can pin is the request the drawer sends and what
 * it does with each answer.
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
import UserEditDrawer, { secretFieldsIn } from '../UserEditDrawer'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const patch = axios.patch as unknown as ReturnType<typeof vi.fn>
const del = axios.delete as unknown as ReturnType<typeof vi.fn>

const RECORD = {
  id: 'u-7',
  name: 'M. Example',
  email: 'm@example.test',
  affiliation: 'Somewhere',
  role: 'pending' as const,
  orcid_id: '0000-0002-1825-0097',
  has_saved_api_key: true,
  must_change_password: false,
  memberships: [],
}

const AUDIT = [
  { at: '2026-12-01T10:00:00Z', actor_name: 'Root', action: 'created' },
  { at: '2026-12-02T11:00:00Z', actor_name: 'Root', action: 'updated', field: 'email', before: 'a@b', after: 'm@example.test' },
]

function answerWith(record: unknown, etag = 'W/"3"') {
  get.mockImplementation((url: string) => {
    if (String(url).startsWith('/api/admin/users/')) {
      return Promise.resolve({ data: record, headers: { etag } })
    }
    return Promise.resolve({ data: { rows: AUDIT } })
  })
}

function refuseWith(status: number, detail: string) {
  get.mockImplementation((url: string) => {
    if (String(url).startsWith('/api/admin/users/')) {
      return Promise.reject({ response: { status, data: { detail } } })
    }
    return Promise.resolve({ data: { rows: [] } })
  })
}

function renderDrawer(props: Partial<Parameters<typeof UserEditDrawer>[0]> = {}) {
  return render(
    <UserEditDrawer
      userId="u-7"
      onClose={props.onClose || (() => undefined)}
      onSaved={props.onSaved || (() => undefined)}
      {...props}
    />,
  )
}

beforeEach(() => { get.mockReset(); patch.mockReset(); del.mockReset() })

describe('the record it reads', () => {
  it('reads the one account, not the whole list', async () => {
    answerWith(RECORD)
    renderDrawer()
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/admin/users/u-7'))
  })

  it('shows the pending state in words', async () => {
    answerWith(RECORD)
    renderDrawer()
    expect(await screen.findByTestId('account-state')).toHaveProperty(
      'textContent', expect.stringContaining('Waiting for approval'),
    )
  })

  it('shows the ORCID iD and links it', async () => {
    answerWith(RECORD)
    renderDrawer()
    const orcid = await screen.findByTestId('orcid')
    expect(orcid.textContent).toContain('0000-0002-1825-0097')
    expect(orcid.querySelector('a')?.getAttribute('href'))
      .toBe('https://orcid.org/0000-0002-1825-0097')
  })

  it('shows the audit trail for this account', async () => {
    answerWith(RECORD)
    renderDrawer()
    await screen.findByText(/What was changed on this account/)
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/admin/audit',
      { params: { user_id: 'u-7', limit: 20 } }))
    expect(await screen.findByText(/updated · email/)).toBeDefined()
  })
})

describe('the panel never renders a secret', () => {
  it('names the credential fields in a record that carries them', () => {
    expect(secretFieldsIn({
      id: 'u-7', password_hash: 'abc', api_key: 'sk-123', session_token: 't',
      has_saved_api_key: true, must_change_password: false,
    }).sort()).toEqual(['api_key', 'password_hash', 'session_token'])
  })

  it('draws none of them, even when the server sends them', async () => {
    answerWith({ ...RECORD, password_hash: 'scrypt$notarealhash', api_key: 'sk-abc123' })
    const { container } = renderDrawer()
    await screen.findByTestId('account-state')
    expect(container.ownerDocument.body.textContent).not.toContain('scrypt$notarealhash')
    expect(container.ownerDocument.body.textContent).not.toContain('sk-abc123')
  })

  it('says only whether an API key is saved', async () => {
    answerWith(RECORD)
    renderDrawer()
    expect(await screen.findByText('Saved')).toBeDefined()
  })
})

describe('what it sends', () => {
  it('submits only the fields that changed, with If-Match', async () => {
    answerWith(RECORD)
    patch.mockResolvedValue({ data: {} })
    const user = userEvent.setup()
    renderDrawer()
    const affiliation = await screen.findByLabelText('Affiliation')
    await user.clear(affiliation)
    await user.type(affiliation, 'Elsewhere')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    await waitFor(() => expect(patch).toHaveBeenCalledWith(
      '/api/admin/users/u-7',
      { affiliation: 'Elsewhere' },
      { headers: { 'If-Match': 'W/"3"' } },
    ))
  })

  it('offers no save until something changes', async () => {
    answerWith(RECORD)
    renderDrawer()
    const save = await screen.findByRole('button', { name: 'Save changes' })
    expect(save).toHaveProperty('disabled', true)
  })
})

describe('the three refusals', () => {
  it('reports a 409 as a stale record and writes nothing further', async () => {
    answerWith(RECORD)
    patch.mockRejectedValue({
      response: { status: 409, data: { detail: 'The account changed since it was read.' } },
    })
    const user = userEvent.setup()
    renderDrawer()
    const name = await screen.findByLabelText('Name')
    await user.clear(name)
    await user.type(name, 'M. Changed')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    const alert = await screen.findByTestId('save-error')
    expect(alert.textContent).toContain(
      'This account was changed by someone else since you opened it. Reload to see the current values.')
    expect(alert.textContent).toContain('Nothing was written')
    expect(screen.getByRole('button', { name: 'Save changes' })).toHaveProperty('disabled', true)
    expect(screen.getByRole('button', { name: 'Reload the account' })).toBeDefined()
  })

  it('tells a non-admin that accounts are administrators` business', async () => {
    refuseWith(403, 'This action is restricted to administrators.')
    renderDrawer()
    expect((await screen.findByRole('alert')).textContent)
      .toContain('restricted to administrators')
    expect(screen.queryByLabelText('Name')).toBeNull()
  })

  it('does not distinguish an unknown id from one it may not see', async () => {
    refuseWith(404, 'Not found')
    renderDrawer()
    expect((await screen.findByRole('alert')).textContent)
      .toContain('the same way in both cases')
  })
})

describe('destructive actions', () => {
  it('asks before excluding an account, and says what is lost', async () => {
    answerWith(RECORD)
    const user = userEvent.setup()
    renderDrawer()
    await user.click(await screen.findByRole('button', { name: 'Exclude this account' }))
    expect(del).not.toHaveBeenCalled()
    expect(screen.getByText(/cannot be undone/)).toBeDefined()
    await user.click(screen.getByRole('button', { name: 'Yes, remove permanently' }))
    await waitFor(() => expect(del).toHaveBeenCalledWith('/api/admin/users/u-7'))
  })

  it('asks before disabling one', async () => {
    answerWith(RECORD)
    patch.mockResolvedValue({ data: {} })
    const user = userEvent.setup()
    renderDrawer()
    await user.click(await screen.findByRole('button', { name: 'Disable this account' }))
    expect(patch).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Yes, disable it' }))
    await waitFor(() => expect(patch).toHaveBeenCalledWith(
      '/api/admin/users/u-7', { disabled: true }, { headers: { 'If-Match': 'W/"3"' } },
    ))
  })

  it('hides the password field behind a deliberate press', async () => {
    answerWith(RECORD)
    const user = userEvent.setup()
    renderDrawer()
    await screen.findByTestId('account-state')
    expect(screen.queryByLabelText('New password')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Set a new password' }))
    expect(screen.getByLabelText('New password')).toBeDefined()
  })
})
