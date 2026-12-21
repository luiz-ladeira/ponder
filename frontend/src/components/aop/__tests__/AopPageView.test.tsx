/** The AOP page renders the server's sections in order, and says when a subsection is empty. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))

import axios from 'axios'
import AopPageView from '../AopPageView'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

beforeEach(() => { get.mockReset() })

describe('AopPageView', () => {
  it('renders sections in order with their subsections and html', async () => {
    get.mockResolvedValue({ data: { aop_eval_id: 'a1', sections: [
      { id: 's1', title: 'Summary of the AOP', html: '', subsections: [
        { id: 's1a', title: 'Events', html: '<p>The <b>chain</b></p>' },
        { id: 's1b', title: 'Stressors', html: '' },
      ] },
      { id: 's2', title: 'References', html: '<ol><li>Smith 2020</li></ol>' },
    ] } })
    render(<AopPageView aopEvalId="a1" />)
    expect(await screen.findByText('Summary of the AOP')).toBeTruthy()
    expect(get).toHaveBeenCalledWith('/api/aop/a1/page')
    const titles = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)
    expect(titles).toEqual(['Summary of the AOP', 'References'])
    expect(screen.getByTestId('page-subsection-s1a').querySelector('b')?.textContent).toBe('chain')
    expect(screen.getByTestId('page-subsection-s1b').textContent).toMatch(/Not completed/)
    expect(screen.getByTestId('page-section-s2').textContent).toMatch(/Smith 2020/)
  })

  it('says a section with no content is not completed', async () => {
    get.mockResolvedValue({ data: { sections: [{ id: 's3', title: 'Potential applications', html: '' }] } })
    render(<AopPageView aopEvalId="a1" />)
    expect((await screen.findByTestId('page-section-s3')).textContent).toMatch(/Not completed/)
  })

  it('reports a failed read', async () => {
    get.mockRejectedValue(new Error('boom'))
    render(<AopPageView aopEvalId="a1" />)
    expect((await screen.findByRole('alert')).textContent).toMatch(/boom|could not be read/)
  })
})
