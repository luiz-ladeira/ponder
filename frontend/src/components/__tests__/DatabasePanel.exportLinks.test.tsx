/** A click on a KER card's export link reaches the authenticated export handler in session.ts. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

const evaluation = {
  id: 'e1', ker_id: 'K1', ker_aop_wiki_id: '1', version: 1, created_at: '2026-01-01T00:00:00Z',
  upstream_title: 'Up', upstream_aop_wiki_id: '10', downstream_title: 'Down', downstream_aop_wiki_id: '11',
  overall_woe: 'High', n_statements: 3,
}
vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string, opts?: { responseType?: string }) =>
      Promise.resolve(opts?.responseType === 'blob'
        ? { data: new Blob(['x']), headers: {} }
        : { data: url === '/api/evaluations' ? [evaluation] : [] })),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import axios from 'axios'
import DatabasePanel from '../DatabasePanel'

beforeEach(() => { localStorage.clear(); sessionStorage.clear() })

describe('KER card export links', () => {
  it.each([true, false])('the PDF link is fetched with the session (embedded=%s)', async (embedded) => {
    ;(axios.get as ReturnType<typeof vi.fn>).mockClear()
    window.URL.createObjectURL = vi.fn(() => 'blob:x')
    window.URL.revokeObjectURL = vi.fn()
    render(<DatabasePanel embedded={embedded} onClose={() => undefined} onOpen={() => undefined} />)
    const toggle = await screen.findByRole('button', { name: /K1|Up/ })
    if (toggle.getAttribute('aria-expanded') !== 'true') fireEvent.click(toggle)
    const link = await screen.findByRole('link', { name: 'PDF' })
    const ev = new MouseEvent('click', { bubbles: true, cancelable: true, button: 0 })
    link.dispatchEvent(ev)
    expect(ev.defaultPrevented).toBe(true)
    await waitFor(() => expect(axios.get).toHaveBeenCalledWith(
      '/api/evaluation/e1/report.pdf', { responseType: 'blob' }))
  })
})
