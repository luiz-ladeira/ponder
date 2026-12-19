/** Several AOP references on one page cost one request for the AOPs list. */
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(() => Promise.resolve({ data: [
    { id: 'r42', aop_id: '42', title: 'T', version: 1, project_id: 'p1', project_ids: ['p1'] },
    { id: 'r43', aop_id: '43', title: 'T', version: 1, project_id: 'p1', project_ids: ['p1'] },
  ] })) },
}))
vi.mock('../../session', () => ({ getActiveProject: () => 'p1', apiError: () => 'error' }))

import axios from 'axios'
import { AopRefs } from '../../aopLinks'

describe('AopRefs', () => {
  it('rendered several times asks the API once', async () => {
    render(<><AopRefs aops={['42']} /><AopRefs aops={['43']} /><AopRefs aops={['42', '43']} /></>)
    expect((await screen.findAllByRole('link', { name: 'AOP 43' })).length).toBe(2)
    expect(axios.get).toHaveBeenCalledTimes(1)
  })
})
