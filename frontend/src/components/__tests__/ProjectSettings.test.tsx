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
import ProjectSettings, { startModeOf } from '../ProjectSettings'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>
const patch = axios.patch as unknown as ReturnType<typeof vi.fn>

beforeEach(() => { get.mockReset(); post.mockReset(); patch.mockReset() })

describe('new project', () => {
  it('posts the form and reports the new id', async () => {
    post.mockResolvedValue({ data: { id: 'p9' } })
    const onDone = vi.fn()
    render(<ProjectSettings isAdmin={false} onDone={onDone} onCancel={() => undefined} />)
    expect((screen.getByRole('button', { name: 'Create project' }) as HTMLButtonElement).disabled).toBe(true)
    await userEvent.type(screen.getByLabelText('Name'), '  Liver  ')
    await userEvent.click(screen.getByRole('checkbox', { name: /KER project/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Create project' }))
    expect(post).toHaveBeenCalledWith('/api/projects',
      { name: 'Liver', description: '', start_mode: 'ker' })
    expect(onDone).toHaveBeenCalledWith('p9')
  })

  it('has two non-exclusive cards that map to one start mode', () => {
    expect(startModeOf(new Set(['ker', 'aop']))).toBeUndefined()
    expect(startModeOf(new Set(['aop']))).toBe('aop')
    expect(startModeOf(new Set())).toBeUndefined()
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
    name: 'Old', description: 'd', start_mode: 'aop', owner_id: 'u1' } } })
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
      { name: 'New', description: 'd', start_mode: 'aop' })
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
