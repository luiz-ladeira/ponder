/** A key event that cannot be opened: the wait is a status, the failure a separate alert that is announced. */
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => Promise.resolve({ data: [] })),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import { KePage } from '../KeTab'

describe('KePage while it loads and when it fails', () => {
  it('shows Loading as a status, then the failure as a new alert element', async () => {
    render(<KePage keId="404" />)
    const loading = screen.getByRole('status')
    expect(loading.textContent).toBe('Loading…')
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toBe('This key event is not in a project you can open.')
    expect(alert).not.toBe(loading)
    expect(screen.queryByRole('status')).toBeNull()
  })
})
