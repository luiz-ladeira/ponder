/**
 * The Edit card of a KER assessment, key event assessment or AOP: who can see it
 * and delete, in the one dialog the console rows and the workspace both open.
 *
 * The clauses: the visibility choice is shown only to someone who may manage the
 * item; it saves through the kind's own route; a delete names what it removes and
 * what it keeps, asks first, and reports to the caller that left the page.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const get = vi.fn()
const patch = vi.fn()
const del = vi.fn()

vi.mock('axios', () => ({
  default: {
    get: (...a: unknown[]) => get(...a),
    patch: (...a: unknown[]) => patch(...a),
    delete: (...a: unknown[]) => del(...a),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import ItemProjectsModal from '../ItemProjectsModal'

beforeEach(() => { get.mockReset(); patch.mockReset(); del.mockReset() })

describe('ItemProjectsModal', () => {
  it('shows the visibility choice only to someone who may manage the item', async () => {
    get.mockResolvedValue({ data: { can_manage: false, visibility: 'private' } })
    render(<ItemProjectsModal kind="ke_eval" itemId="KE-1" title="KE 1" onClose={vi.fn()} onChanged={vi.fn()} />)
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/items/ke_eval/KE-1'))
    expect(screen.queryByText('Who can see it')).toBeNull()
    expect(screen.queryByRole('button', { name: /Delete this/ })).toBeNull()
  })

  it('saves a changed level through the kind\'s own visibility route', async () => {
    get.mockResolvedValue({ data: { can_manage: true, visibility: 'private' } })
    patch.mockResolvedValue({ data: { ok: true } })
    const onChanged = vi.fn()
    render(<ItemProjectsModal kind="evaluation" itemId="EV-1" title="KER 5" onClose={vi.fn()} onChanged={onChanged} />)
    expect(await screen.findByLabelText(/^Private/)).toHaveProperty('checked', true)
    fireEvent.click(screen.getByLabelText(/^Platform/))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(patch).toHaveBeenCalledWith('/api/evaluation/EV-1/visibility', { visibility: 'platform' }))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
  })

  it('treats a level that follows the project as platform, and offers Save only after a change', async () => {
    get.mockResolvedValue({ data: { can_manage: true, visibility: 'inherit' } })
    render(<ItemProjectsModal kind="aop_eval" itemId="AE-1" title="AOP 42" onClose={vi.fn()} onChanged={vi.fn()} />)
    expect(await screen.findByLabelText(/^Platform/)).toHaveProperty('checked', true)
    expect(screen.getByRole('button', { name: 'Save' })).toHaveProperty('disabled', true)
  })

  it('asks before deleting, says what stays, and calls onDeleted after the server agrees', async () => {
    get.mockResolvedValue({ data: { can_manage: true, visibility: 'inherit' } })
    del.mockResolvedValue({ data: { ok: true } })
    const onDeleted = vi.fn()
    render(<ItemProjectsModal kind="aop_eval" itemId="AE-1" title="AOP 42" onClose={vi.fn()}
      onChanged={vi.fn()} onDeleted={onDeleted} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Delete this AOP' }))
    expect(del).not.toHaveBeenCalled()
    expect(screen.getByRole('alertdialog').textContent).toContain('KER assessments and key events stay')
    fireEvent.click(screen.getByRole('button', { name: 'Yes, remove permanently' }))
    await waitFor(() => expect(del).toHaveBeenCalledWith('/api/items/aop_eval/AE-1'))
    await waitFor(() => expect(onDeleted).toHaveBeenCalled())
  })
})
