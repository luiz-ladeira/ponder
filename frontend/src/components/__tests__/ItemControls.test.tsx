/**
 * Privacy and delete on a KER, key event or AOP page.
 *
 * The clauses: the state is shown to everyone who can open the page; the buttons
 * only to someone who may manage the item; the delete names what it removes and
 * what it keeps, and asks first; and a private item can be made shared again.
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

import ItemControls from '../ItemControls'

beforeEach(() => { get.mockReset(); patch.mockReset(); del.mockReset() })

describe('ItemControls', () => {
  it('shows the state but no buttons to someone who may not manage the item', async () => {
    get.mockResolvedValue({ data: { can_manage: false, visibility: 'private' } })
    render(<ItemControls kind="ke_eval" id="KE-1" onDeleted={vi.fn()} />)
    expect((await screen.findByTestId('item-privacy')).textContent).toContain('Private')
    expect(screen.queryByRole('button')).toBeNull()
  })

  it('makes a private item shared through the kind’s own visibility route', async () => {
    get.mockResolvedValue({ data: { can_manage: true, visibility: 'private' } })
    patch.mockResolvedValue({ data: { ok: true } })
    render(<ItemControls kind="evaluation" id="EV-1" onDeleted={vi.fn()} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Make shared' }))
    await waitFor(() => expect(patch).toHaveBeenCalledWith(
      '/api/evaluation/EV-1/visibility', { visibility: 'inherit' }))
    expect(await screen.findByRole('button', { name: 'Make private' })).toBeTruthy()
  })

  it('asks before deleting, says what stays, and deletes only on confirmation', async () => {
    get.mockResolvedValue({ data: { can_manage: true, visibility: 'inherit' } })
    del.mockResolvedValue({ data: { ok: true } })
    const onDeleted = vi.fn()
    render(<ItemControls kind="aop_eval" id="AE-1" onDeleted={onDeleted} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Delete this AOP' }))
    expect(del).not.toHaveBeenCalled()
    expect(screen.getByRole('alertdialog').textContent).toContain('KER assessments and key events stay')
    fireEvent.click(screen.getByRole('button', { name: 'Delete' }))
    await waitFor(() => expect(onDeleted).toHaveBeenCalled())
    expect(del).toHaveBeenCalledWith('/api/items/aop_eval/AE-1')
  })

  it('shows nothing when the page is not the caller’s to see', async () => {
    get.mockRejectedValue(new Error('404'))
    const { container } = render(<ItemControls kind="ke_eval" id="KE-9" onDeleted={vi.fn()} />)
    await waitFor(() => expect(get).toHaveBeenCalled())
    expect(container.innerHTML).toBe('')
  })
})
