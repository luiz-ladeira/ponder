/**
 * The annotation panel edits annotations and nothing else, sends only what
 * changed, and says what the server said when it refuses.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'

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
import KeAnnotationPanel from '../KeAnnotationPanel'
import { type AopKeyEvent } from '../../../aop/types'

const put = axios.put as unknown as ReturnType<typeof vi.fn>

const KE: AopKeyEvent = {
  id: 'ke-889', title: 'Increased, oxidative stress', short_name: 'Oxidative stress',
  role: 'KE', level: 'Cellular', level_origin: 'aopwiki', organ_term: 'liver', cell_term: null,
  order_index: 3, origin: 'aopwiki', aopwiki_ke_id: '889',
}

function renderPanel(ke: AopKeyEvent = KE) {
  const onSaved = vi.fn()
  const onClose = vi.fn()
  render(<KeAnnotationPanel aopEvalId="aop-1" ke={ke} onSaved={onSaved} onClose={onClose} />)
  return { onSaved, onClose }
}

beforeEach(() => { put.mockReset(); put.mockResolvedValue({ data: {} }) })

describe('KeAnnotationPanel', () => {
  it('offers annotation fields only, with no field for the key event text', () => {
    renderPanel()
    expect(screen.getByLabelText('Biological level')).toBeTruthy()
    expect(screen.getByLabelText('Organ term')).toBeTruthy()
    expect(screen.getByLabelText('Cell term')).toBeTruthy()
    expect(screen.getByText('Ontology terms')).toBeTruthy()
    expect(screen.queryByLabelText(/title|description|name/i)).toBeNull()
    expect(screen.queryByRole('textbox', { name: /description|title/i })).toBeNull()
  })

  it('takes focus on open, closes on Escape and gives focus back to its opener', () => {
    const opener = document.createElement('button')
    document.body.appendChild(opener)
    opener.focus()
    const { onClose } = renderPanel()
    expect(screen.getByTestId('ke-annotation-panel').contains(document.activeElement)).toBe(true)
    fireEvent.keyDown(document.activeElement!, { key: 'Escape' })
    expect(onClose).toHaveBeenCalled()
    cleanup()
    expect(document.activeElement).toBe(opener)
    opener.remove()
  })

  it('starts from the key event\'s own annotations', () => {
    renderPanel()
    expect((screen.getByLabelText('Biological level') as HTMLSelectElement).value).toBe('Cellular')
    expect((screen.getByLabelText('Organ term') as HTMLInputElement).value).toBe('liver')
  })

  it('sends only the fields that changed to the annotations route', async () => {
    const { onSaved, onClose } = renderPanel()
    fireEvent.change(screen.getByLabelText('Biological level'), { target: { value: 'Tissue' } })
    fireEvent.change(screen.getByLabelText('Cell term'), { target: { value: 'hepatocyte' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(put).toHaveBeenCalledWith(
      '/api/aop/aop-1/ke/ke-889/annotations', { level: 'Tissue', cell_term: 'hepatocyte' },
    )
    expect(onSaved).toHaveBeenCalled()
  })

  it('sends ontology terms as a complete set, only when some were added', async () => {
    renderPanel()
    fireEvent.click(screen.getByRole('button', { name: 'Add a term' }))
    fireEvent.change(screen.getByLabelText('Ontology 1'), { target: { value: 'GO' } })
    fireEvent.change(screen.getByLabelText('Term identifier 1'), { target: { value: 'GO:0006915' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(put).toHaveBeenCalled())
    expect(put.mock.calls[0][1]).toEqual({ terms: [{ ontology: 'GO', curie: 'GO:0006915' }] })
  })

  it('clears a term with an empty string', async () => {
    renderPanel()
    fireEvent.change(screen.getByLabelText('Organ term'), { target: { value: '' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(put).toHaveBeenCalled())
    expect(put.mock.calls[0][1]).toEqual({ organ_term: '' })
  })

  it('closes without a call when nothing changed', () => {
    const { onClose } = renderPanel()
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(put).not.toHaveBeenCalled()
    expect(onClose).toHaveBeenCalled()
  })

  it('shows the server\'s words and stays open when the edit is refused', async () => {
    put.mockRejectedValue({ response: { data: { detail: 'GO:9 is not a term this ontology knows.' } } })
    const { onClose, onSaved } = renderPanel()
    fireEvent.change(screen.getByLabelText('Cell term'), { target: { value: 'x' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('GO:9 is not a term')
    expect(onClose).not.toHaveBeenCalled()
    expect(onSaved).not.toHaveBeenCalled()
  })

  it('offers a No level option only to a key event that has none', () => {
    renderPanel({ ...KE, level: null })
    expect(screen.getByRole('option', { name: 'No level' })).toBeTruthy()
  })
})
