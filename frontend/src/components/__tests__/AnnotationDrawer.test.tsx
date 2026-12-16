import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import AnnotationDrawer from '../AnnotationDrawer'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>
const del = axios.delete as unknown as ReturnType<typeof vi.fn>

const BASE = '/api/projects/p1/items/ker/uker%3Aabc'

function open(canOverride = true, kind: 'ker' | 'aop' | 'ke' = 'ker') {
  const onChanged = vi.fn()
  render(<AnnotationDrawer projectId="p1" kind={kind} ponderId="uker:abc" evalId="ev1"
    title="Custom KER" canOverride={canOverride} onClose={() => undefined} onChanged={onChanged} />)
  return onChanged
}

beforeEach(() => {
  get.mockReset(); post.mockReset(); del.mockReset()
  get.mockImplementation((url: string) => {
    if (url === `${BASE}/notes`) return Promise.resolve({ data: { notes: [
      { id: 'n1', text: '<b>raw</b> note', author_id: 'u1' }] } })
    if (url === `${BASE}/terms`) return Promise.resolve({ data: { terms: [
      { curie: 'GO:0006915', label: 'apoptotic process', ontology: 'GO' }] } })
    if (url === '/api/annotate/ontologies') return Promise.resolve({ data: { ontologies: [
      { id: 'GO', loaded: true }, { id: 'MP', loaded: false }] } })
    if (url === '/api/annotate/suggest') return Promise.resolve({ data: { suggestions: [
      { curie: 'GO:0008219', label: 'cell death' }] } })
    return Promise.resolve({ data: {} })
  })
})

describe('notes', () => {
  it('shows a note as plain text and adds a new one', async () => {
    post.mockResolvedValue({ data: {} })
    const changed = open()
    expect((await screen.findByTestId('note')).textContent).toContain('<b>raw</b> note')
    await userEvent.type(screen.getByLabelText('New note'), 'second  ')
    await userEvent.click(screen.getByRole('button', { name: 'Add note' }))
    expect(post).toHaveBeenCalledWith(`${BASE}/notes`, { text: 'second' })
    await waitFor(() => expect(changed).toHaveBeenCalled())
  })
})

describe('ontology terms', () => {
  it('lists the fixed ontologies, autocompletes and stores a chosen term', async () => {
    post.mockResolvedValue({ data: {} })
    open()
    await userEvent.click(screen.getByRole('tab', { name: 'Ontology terms' }))
    expect(await screen.findByText('apoptotic process')).toBeTruthy()
    const select = screen.getByLabelText('Ontology') as HTMLSelectElement
    expect(Array.from(select.options).map((o) => o.value)).toEqual(['GO', 'MP'])
    await userEvent.type(screen.getByLabelText('Find a term'), 'cell')
    await userEvent.click(await screen.findByRole('button', { name: /cell death/ }))
    expect(get).toHaveBeenCalledWith('/api/annotate/suggest', { params: { ontology: 'GO', q: 'cell' } })
    expect(post).toHaveBeenCalledWith(`${BASE}/terms`, { ontology: 'GO', curie: 'GO:0008219' })
  })

  it('removes a term', async () => {
    del.mockResolvedValue({ data: {} })
    open()
    await userEvent.click(screen.getByRole('tab', { name: 'Ontology terms' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Remove GO:0006915' }))
    expect(del).toHaveBeenCalledWith(`${BASE}/terms/GO%3A0006915`)
  })
})

describe('rating override', () => {
  it('posts an overall override on the assessment', async () => {
    post.mockResolvedValue({ data: {} })
    open()
    await userEvent.click(screen.getByRole('tab', { name: 'Rating override' }))
    await userEvent.selectOptions(screen.getByLabelText('Overall rating'), 'Low')
    await userEvent.type(screen.getByLabelText('Rationale'), 'Because')
    await userEvent.click(screen.getByRole('button', { name: 'Save override' }))
    expect(post).toHaveBeenCalledWith('/api/evaluation/ev1/override',
      { consideration_key: 'overall', rating: 'Low', rationale: 'Because' })
  })

  it('offers none without the right', async () => {
    open(false)
    await userEvent.click(screen.getByRole('tab', { name: 'Rating override' }))
    expect(screen.getByText(/needs assessment rights/i)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Save override' })).toBeNull()
  })

  it('posts an AOP override to the AOP route', async () => {
    post.mockResolvedValue({ data: {} })
    open(true, 'aop')
    await userEvent.click(screen.getByRole('tab', { name: 'Rating override' }))
    await userEvent.type(screen.getByLabelText('Rationale'), 'Because')
    await userEvent.click(screen.getByRole('button', { name: 'Save override' }))
    expect(post).toHaveBeenCalledWith('/api/aop/ev1/override',
      { rating: 'Moderate', rationale: 'Because' })
  })

  it('offers none on a key event, which has no rating', async () => {
    open(true, 'ke')
    await userEvent.click(screen.getByRole('tab', { name: 'Rating override' }))
    expect(screen.getByText(/no rating/i)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Save override' })).toBeNull()
  })
})
