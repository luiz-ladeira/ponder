/**
 * The entry screen offers two routes, not one with a mode.
 *
 * The owner asked to be able to "start a new AOP AND evaluate one from
 * AOP-Wiki". Both are on this screen as separate panels with their own
 * headings and their own actions, and the authoring route reaches the
 * authoring screen.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import AopEntry from '../AopEntry'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

beforeEach(() => {
  get.mockReset()
  get.mockResolvedValue({ data: { aops: [] } })
})

describe('the two routes in', () => {
  it('offers loading from AOP-Wiki and building a new AOP, each with its own action', () => {
    render(<AopEntry onOpen={() => undefined} canAssess />)
    expect(screen.getByText('Load from AOP-Wiki')).toBeTruthy()
    expect(screen.getByText('Build a new AOP')).toBeTruthy()
    expect(screen.getByLabelText('AOP-Wiki identifier')).toBeTruthy()
    expect(screen.getByText('Preview')).toBeTruthy()
    expect(screen.getByText('Start a new AOP')).toBeTruthy()
  })

  it('says, before anything is spent, what an authored AOP cannot do', () => {
    render(<AopEntry onOpen={() => undefined} canAssess />)
    expect(screen.getByText(/round-tripped to AOP-Wiki XML/)).toBeTruthy()
    expect(screen.getByText(/excluded from the benchmark/)).toBeTruthy()
  })

  it('reaches the authoring screen', async () => {
    const user = userEvent.setup()
    render(<AopEntry onOpen={() => undefined} canAssess />)
    await user.click(screen.getByText('Start a new AOP'))
    expect(await screen.findByText('Build a new Adverse Outcome Pathway')).toBeTruthy()
    expect(screen.getByLabelText(/^Title$/)).toBeTruthy()
    // And back out again, without having created anything.
    await user.click(screen.getByText('Back'))
    expect(await screen.findByLabelText('AOP-Wiki identifier')).toBeTruthy()
  })
})
