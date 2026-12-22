/**
 * Site map step 6: the KE and KER workspaces link an AOP only when an AOP
 * workspace record for its AOP-Wiki number can be opened.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const ROWS = [
  { id: 'old', aop_id: '42', title: 'T', version: 1, n_kers: 1, n_done: 1, project_id: 'p2', project_ids: ['p2'] },
  { id: 'mine', aop_id: '42', title: 'T', version: 1, n_kers: 1, n_done: 1, project_id: 'p1', project_ids: ['p1'] },
  { id: 'other', aop_id: '43', title: 'T', version: 2, n_kers: 1, n_done: 1, project_id: 'p2', project_ids: ['p2'] },
]
vi.mock('axios', () => ({
  default: { get: vi.fn((url: string) => Promise.resolve({ data:
    url === '/api/aops' ? ROWS
    : url === '/api/evaluations' ? [{ id: 'e5a', ker_id: '5', version: 1 }, { id: 'e5b', ker_id: '5', version: 2 }]
    : url === '/api/kes' ? [{ id: '', ke_id: '1700', version: 1, complete: false, aops: ['42', '99'], kers: ['5'] }]
    : {} })) },
}))
vi.mock('../../session', () => ({ getActiveProject: () => 'p1', apiError: () => 'error' }))

import { AopRefs, KerRefs, aopRecordFor } from '../../aopLinks'
import { KePage } from '../KeTab'

describe('AOP links', () => {
  it('prefers the active project\'s record, else the latest version', () => {
    expect(aopRecordFor(ROWS as never, '42')?.id).toBe('mine')
    expect(aopRecordFor(ROWS as never, '43')?.id).toBe('other')
    expect(aopRecordFor(ROWS as never, '99')).toBeUndefined()
  })

  it('AopRefs links an AOP with a record and leaves the others as text', async () => {
    const { container } = render(<AopRefs aops={['42', '99']} />)
    const link = await screen.findByRole('link', { name: 'AOP 42' })
    expect(link.getAttribute('href')).toBe('#/aop/mine')
    expect(screen.queryByRole('link', { name: 'AOP 99' })).toBeNull()
    expect(container.textContent).toBe('AOP 42, AOP 99')
  })

  it('a link to an AOP in another project navigates normally when no AopSwitch is mounted', async () => {
    render(<AopRefs aops={['43']} />)
    const link = await screen.findByRole('link', { name: 'AOP 43' })
    expect(fireEvent.click(link)).toBe(true)   // false would mean the click was cancelled and nothing took over
  })

  it('the KE workspace shows its AOPs as links', async () => {
    const { container } = render(<KePage keId="1700" />)
    expect((await screen.findByRole('link', { name: 'AOP 42' })).getAttribute('href')).toBe('#/aop/mine')
    expect(container.textContent).toContain('AOP 42, AOP 99')
  })

  it('the KE workspace shows its KERs as links to the latest assessment, and others as text', async () => {
    render(<KerRefs kers={['5', '6']} />)
    expect((await screen.findByRole('link', { name: 'KER 5' })).getAttribute('href')).toBe('#/ker/e5b')
    expect(screen.queryByRole('link', { name: 'KER 6' })).toBeNull()
    const { container } = render(<KePage keId="1700" />)
    await waitFor(() => expect(container.querySelector('a[href="#/ker/e5b"]')).not.toBeNull())
  })
})
