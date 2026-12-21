/**
 * The override dialog: what is required, how each reference row behaves and
 * what is sent when the expert saves.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))

import axios from 'axios'
import { OverrideControl } from '../EvaluationPanel'

const post = axios.post as unknown as ReturnType<typeof vi.fn>

function open(onSet = vi.fn(async () => undefined)) {
  render(<OverrideControl axisLabel="Biological Plausibility" currentRating="Moderate" onSet={onSet} onRelease={() => undefined} />)
  fireEvent.click(screen.getByRole('button', { name: /override rating/i }))
  return onSet
}
const save = () => screen.getByRole('button', { name: 'Save override' }) as HTMLButtonElement
const ident = () => screen.getByLabelText('Reference 1 identifier') as HTMLInputElement
const type = (el: HTMLElement, value: string) => fireEvent.change(el, { target: { value } })

describe('override dialog', () => {
  beforeEach(() => { post.mockReset() })

  it('shows the current rating, four rating choices and a disabled save', () => {
    open()
    expect(screen.getByRole('dialog').textContent).toContain('Current rating: Moderate')
    const radios = screen.getAllByRole('radio').map((r) => (r as HTMLInputElement).value)
    expect(radios).toEqual(['High', 'Moderate', 'Low', 'Not Specified'])
    expect(save().disabled).toBe(true)
  })

  it('asks for the reason and counts what is typed', () => {
    open()
    const box = screen.getByLabelText('Rationale')
    fireEvent.blur(box)
    expect(screen.getByText('Add the reason for the new rating')).toBeTruthy()
    type(box, 'abc')
    expect(screen.getByText('3 characters')).toBeTruthy()
  })

  it('checks the identifier shapes and names the problem', () => {
    open()
    type(ident(), 'not-a-doi')
    expect(screen.getByText('Enter a DOI such as 10.1000/xyz123')).toBeTruthy()
    fireEvent.change(screen.getByLabelText('Reference 1 type'), { target: { value: 'pmid' } })
    type(ident(), 'PMC123')
    expect(screen.getByText('Enter a PMID, digits only')).toBeTruthy()
    type(ident(), '123456')
    expect(screen.queryByText('Enter a PMID, digits only')).toBeNull()
  })

  it('strips a doi.org address, finds the citation and saves the array of {type, value}', async () => {
    post.mockResolvedValue({ data: { status: 'found', citation: 'Smith J. 2020. A study.' } })
    const onSet = open()
    type(screen.getByLabelText('Rationale'), 'The new papers agree.')
    type(ident(), 'https://doi.org/10.1000/xyz123')
    fireEvent.blur(ident())
    expect(await screen.findByText('Found: Smith J. 2020. A study.')).toBeTruthy()
    expect(ident().value).toBe('10.1000/xyz123')
    expect(post).toHaveBeenCalledWith('/api/evaluation/override/check-reference', { type: 'doi', value: '10.1000/xyz123' })
    fireEvent.click(screen.getByLabelText(/^Low/))
    fireEvent.click(save())
    await waitFor(() => expect(onSet).toHaveBeenCalledWith('Low', 'The new papers agree.', [{ type: 'doi', value: '10.1000/xyz123' }]))
    expect((await screen.findByRole('status')).textContent).toBe('The override is saved. Reassessing will read these references.')
  })

  it('keeps a reference Europe PMC does not know, with a warning', async () => {
    post.mockResolvedValue({ data: { status: 'not_found' } })
    open()
    type(screen.getByLabelText('Rationale'), 'Reason.')
    type(ident(), '10.1000/unknown')
    fireEvent.blur(ident())
    expect(await screen.findByText('Not found at Europe PMC, kept as entered')).toBeTruthy()
    expect(save().disabled).toBe(false)
  })

  it('holds the save while a check runs and offers a retry when it fails', async () => {
    post.mockRejectedValueOnce(new Error('offline'))
    open()
    type(screen.getByLabelText('Rationale'), 'Reason.')
    type(ident(), '10.1000/abc')
    fireEvent.blur(ident())
    expect(save().disabled).toBe(true)
    expect(screen.getByText('Checking…')).toBeTruthy()
    const retry = await screen.findByRole('button', { name: 'Check failed, retry' })
    post.mockResolvedValue({ data: { status: 'found', citation: 'Found it.' } })
    fireEvent.click(retry)
    expect(await screen.findByText('Found: Found it.')).toBeTruthy()
  })

  it('refuses a duplicate and needs at least one reference', async () => {
    post.mockResolvedValue({ data: { status: 'not_found' } })
    open()
    fireEvent.click(screen.getByRole('button', { name: '+ Add reference' }))
    type(ident(), '10.1000/abc')
    type(screen.getByLabelText('Reference 2 identifier'), '10.1000/ABC')
    expect(screen.getByText('This reference is already listed')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Remove reference 2' }))
    fireEvent.click(screen.getByRole('button', { name: 'Remove reference 1' }))
    expect(screen.getByText('Add at least one reference')).toBeTruthy()
    expect(save().disabled).toBe(true)
  })
})
