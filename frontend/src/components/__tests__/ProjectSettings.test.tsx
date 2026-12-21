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
import ProjectSettings from '../ProjectSettings'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>
const patch = axios.patch as unknown as ReturnType<typeof vi.fn>

beforeEach(() => { get.mockReset(); post.mockReset(); patch.mockReset() })

const PEOPLE = { data: { people: [
  { id: 'u2', name: 'Ada', affiliation: 'Lab A' },
  { id: 'u3', name: 'Bo', affiliation: '' }] } }

describe('new project', () => {
  beforeEach(() => { get.mockResolvedValue(PEOPLE) })

  it('posts the form with its visibility and reports the new id', async () => {
    post.mockResolvedValue({ data: { id: 'p9' } })
    const onDone = vi.fn()
    render(<ProjectSettings isAdmin={false} onDone={onDone} onCancel={() => undefined} />)
    expect((screen.getByRole('button', { name: 'Create project' }) as HTMLButtonElement).disabled).toBe(true)
    await userEvent.type(screen.getByLabelText('Name'), '  Liver  ')
    expect((screen.getByRole('radio', { name: 'Private' }) as HTMLInputElement).checked).toBe(true)
    await userEvent.click(screen.getByRole('radio', { name: 'Platform' }))
    await userEvent.click(screen.getByRole('button', { name: 'Create project' }))
    expect(post).toHaveBeenCalledWith('/api/projects',
      { name: 'Liver', description: '', visibility: 'platform' })
    expect(onDone).toHaveBeenCalledWith('p9')
  })

  it('adds, changes and removes member rows, one row per person', async () => {
    post.mockResolvedValue({ data: { id: 'p9' } })
    render(<ProjectSettings isAdmin={false} onDone={() => undefined} onCancel={() => undefined} />)
    await userEvent.type(screen.getByLabelText('Name'), 'Liver')
    const add = await screen.findByRole('button', { name: 'Add member' }) as HTMLButtonElement
    await userEvent.click(add)
    await userEvent.click(add)
    expect(add.disabled).toBe(true)
    const first = screen.getByLabelText('Member 1') as HTMLSelectElement
    expect(first.value).toBe('u2')
    expect((screen.getByLabelText('Member 2') as HTMLSelectElement).value).toBe('u3')
    // A person already in a row is not offered in the other.
    expect(Array.from((screen.getByLabelText('Member 2') as HTMLSelectElement).options)
      .map((o) => o.value)).toEqual(['u3'])
    await userEvent.selectOptions(screen.getByLabelText('Rights of member 2'), 'read_only')
    await userEvent.click(screen.getAllByRole('button', { name: 'Remove' })[0])
    expect(screen.queryByLabelText('Member 2')).toBeNull()
    expect(add.disabled).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: 'Create project' }))
    expect(post).toHaveBeenCalledWith('/api/projects', { name: 'Liver', description: '',
      visibility: 'private', members: [{ user_id: 'u3', rights: 'read_only' }] })
  })

  it('says so, with no Add button, when the user shares a project with nobody', async () => {
    get.mockResolvedValue({ data: { people: [] } })
    render(<ProjectSettings isAdmin={false} onDone={() => undefined} onCancel={() => undefined} />)
    expect(await screen.findByText(/You do not share a project with anyone yet/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Add member' })).toBeNull()
  })

  it('shows the Evidence bank notice and no Start as cards', async () => {
    render(<ProjectSettings isAdmin={false} onDone={() => undefined} onCancel={() => undefined} />)
    expect(screen.getByRole('note').textContent).toContain('added to Evidence')
    expect(screen.queryByText(/Start as/)).toBeNull()
    expect(screen.queryByRole('checkbox')).toBeNull()
    await screen.findByRole('button', { name: 'Add member' })
  })

  it('shows the server error', async () => {
    post.mockRejectedValue({ response: { data: { detail: 'A project needs a name.' } } })
    render(<ProjectSettings isAdmin={false} onDone={() => undefined} onCancel={() => undefined} />)
    await userEvent.type(screen.getByLabelText('Name'), 'x')
    await userEvent.click(screen.getByRole('button', { name: 'Create project' }))
    expect((await screen.findByRole('alert')).textContent).toBe('A project needs a name.')
  })
})

describe('edit and transfer', () => {
  const summary = (is_owner: boolean) => ({ data: { is_owner, project: {
    name: 'Old', description: 'd', owner_id: 'u1' } } })
  const members = { data: { members: [
    { user_id: 'u1', name: 'Owner', rights: 'full' },
    { user_id: 'u2', name: 'Second', rights: 'full' },
    { user_id: 'u3', name: 'Reader', rights: 'read_only' }] } }

  it('lets the owner save changes and hand the project to a full member only', async () => {
    get.mockImplementation((u: string) => Promise.resolve(u.endsWith('/members') ? members : summary(true)))
    patch.mockResolvedValue({ data: {} }); post.mockResolvedValue({ data: {} })
    const onDone = vi.fn()
    render(<ProjectSettings projectId="p1" isAdmin={false} onDone={onDone} onCancel={() => undefined} />)
    const name = await screen.findByLabelText('Name') as HTMLInputElement
    expect(name.value).toBe('Old')
    await userEvent.clear(name); await userEvent.type(name, 'New')
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(patch).toHaveBeenCalledWith('/api/projects/p1',
      { name: 'New', description: 'd' })
    const options = screen.getAllByRole('option').map((o) => o.textContent)
    expect(options).toContain('Second')
    expect(options).not.toContain('Owner')
    expect(options).not.toContain('Reader')
    await userEvent.selectOptions(screen.getByLabelText('New owner'), 'u2')
    await userEvent.click(screen.getByRole('button', { name: 'Transfer' }))
    expect(post).toHaveBeenCalledWith('/api/projects/p1/transfer-owner', { user_id: 'u2' })
  })

  it('refuses a member who is not the owner', async () => {
    get.mockImplementation((u: string) => Promise.resolve(u.endsWith('/members') ? members : summary(false)))
    render(<ProjectSettings projectId="p1" isAdmin={false} onDone={() => undefined} onCancel={() => undefined} />)
    expect((await screen.findByRole('alert')).textContent).toMatch(/Only the project owner/)
    expect(screen.queryByRole('button', { name: 'Save changes' })).toBeNull()
  })

  it('says it is loading, then shows the server reason when the project cannot be read', async () => {
    get.mockRejectedValue({ response: { data: { detail: 'No such project.' } } })
    render(<ProjectSettings projectId="p1" isAdmin={false} onDone={() => undefined} onCancel={() => undefined} />)
    expect(screen.getByRole('status').textContent).toBe('Loading…')
    expect((await screen.findByRole('alert')).textContent).toBe('No such project.')
  })

  it('lets a tool administrator in', async () => {
    get.mockImplementation((u: string) => Promise.resolve(u.endsWith('/members') ? members : summary(false)))
    render(<ProjectSettings projectId="p1" isAdmin onDone={() => undefined} onCancel={() => undefined} />)
    expect(await screen.findByRole('button', { name: 'Save changes' })).toBeTruthy()
  })
})
