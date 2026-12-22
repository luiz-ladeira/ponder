/**
 * Site map audit finding 10: an AOP address is asked about again after sign-in
 * or a project change, not only when the AOP id changes.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'

const state = vi.hoisted(() => ({ active: 'p1' }))
const ROWS = [{ id: 'other', aop_id: '43', title: 'T', version: 1, n_kers: 1, n_done: 1, project_id: 'p2', project_ids: ['p2'] }]
vi.mock('axios', () => ({ default: { get: vi.fn(() => Promise.resolve({ data: ROWS })) } }))
vi.mock('../../session', () => ({ getActiveProject: () => state.active }))

import AopSwitch from '../AopSwitch'

const session = (user: string | null, active: string) => ({
  user: user ? { id: user } : null, activeProject: { id: active }, projects: [{ id: 'p2', name: 'Liver project' }],
  setProject: vi.fn(),
}) as never

describe('AopSwitch', () => {
  beforeEach(() => { window.location.hash = '#/aop/other'; state.active = 'p1' })

  it('asks again once the reader has signed in', async () => {
    const { rerender } = render(<AopSwitch session={session(null, 'p1')} />)
    await screen.findByText(/This AOP is in project Liver project/)
    // The first answer was for no user; signing in re-reads the list.
    const axios = (await import('axios')).default
    const calls = (axios.get as ReturnType<typeof vi.fn>).mock.calls.length
    rerender(<AopSwitch session={session('u1', 'p1')} />)
    await waitFor(() => expect((axios.get as ReturnType<typeof vi.fn>).mock.calls.length).toBeGreaterThan(calls))
  })

  it('drops the ask when the project becomes the AOP\'s own', async () => {
    const { rerender } = render(<AopSwitch session={session('u1', 'p1')} />)
    await screen.findByText(/This AOP is in project Liver project/)
    state.active = 'p2'
    rerender(<AopSwitch session={session('u1', 'p2')} />)
    await waitFor(() => expect(screen.queryByText(/This AOP is in project/)).toBeNull())
  })
})
