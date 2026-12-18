/** The NCBI contact email and the PMC fallback choice in the settings. */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(() => Promise.resolve({ data: {} })),
             interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))

import axios from 'axios'
import SetupWizard from '../SetupWizard'

const post = axios.post as unknown as ReturnType<typeof vi.fn>
const base = { ncbi_api_key_set: false, aopwiki_snapshot_exists: false, aopwiki_snapshot_size_mb: null,
  aopwiki_snapshot_mtime: null, aopwiki_snapshot_release: null, is_configured: true,
  anthropic_api_key_set: true }
const save = () => fireEvent.click(screen.getByRole('button', { name: /save|next|continue/i }))

describe('NCBI settings', () => {
  beforeEach(() => post.mockClear())

  it('explains both fields and defaults the fallback to on', () => {
    render(<SetupWizard status={base} onComplete={() => {}} isReopen />)
    expect(screen.getByLabelText('NCBI contact email (optional)')).toBeTruthy()
    expect(screen.getByText(/Leave it empty if you prefer; Ponder works without it/)).toBeTruthy()
    expect((screen.getByLabelText(/Download papers from NCBI PMC/) as HTMLInputElement).checked).toBe(true)
    expect(screen.getByText(/Searches always use Europe PMC/)).toBeTruthy()
  })

  it('sends neither field when untouched', async () => {
    render(<SetupWizard status={base} onComplete={() => {}} isReopen />)
    save()
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).not.toHaveProperty('ncbi_email')
    expect(post.mock.calls[0][1]).not.toHaveProperty('pmc_fallback')
  })

  it('includes ncbi_email and pmc_fallback when set', async () => {
    render(<SetupWizard status={{ ...base, ncbi_email_set: true }} onComplete={() => {}} isReopen />)
    fireEvent.change(screen.getByLabelText('NCBI contact email (optional)'), { target: { value: ' a@b.org ' } })
    fireEvent.click(screen.getByLabelText(/Download papers from NCBI PMC/))
    save()
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({ ncbi_email: 'a@b.org', pmc_fallback: false })
  })
})
