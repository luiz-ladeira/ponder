/** "← All methods" returns to the page the method was opened from. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => new Promise(() => undefined)),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({ apiError: (_e: unknown, f: string) => f }))

import MethodsPanel from '../MethodsPanel'

beforeEach(() => { window.location.hash = ''; sessionStorage.clear() })

describe('Methods detail back link', () => {
  it('opened from a project page: returns to that page, not to the list', async () => {
    sessionStorage.setItem('ponder.origin', '#/project/p1')
    window.location.hash = '#/console/methods/PM1'
    const onClose = vi.fn()
    render(<MethodsPanel methodId="PM1" onOpen={() => undefined} onClose={onClose} />)
    fireEvent.click(screen.getByRole('button', { name: 'All methods' }))
    await waitFor(() => expect(window.location.hash).toBe('#/project/p1'))
    expect(onClose).not.toHaveBeenCalled()
  })

  it('a pasted or reloaded link with no page behind it: the methods list, never history.back', () => {
    const onClose = vi.fn()
    const back = vi.spyOn(window.history, 'back')
    render(<MethodsPanel methodId="PM1" onOpen={() => undefined} onClose={onClose} />)
    fireEvent.click(screen.getByRole('button', { name: 'All methods' }))
    expect(onClose).toHaveBeenCalledOnce()
    expect(back).not.toHaveBeenCalled()
  })

  it('opened from the methods list: the list', () => {
    sessionStorage.setItem('ponder.origin', '#/console/methods')
    const onClose = vi.fn()
    render(<MethodsPanel methodId="PM1" onOpen={() => undefined} onClose={onClose} />)
    fireEvent.click(screen.getByRole('button', { name: 'All methods' }))
    expect(onClose).toHaveBeenCalledOnce()
  })
})
