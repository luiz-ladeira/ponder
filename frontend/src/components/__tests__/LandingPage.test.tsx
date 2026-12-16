/**
 * Front door accessibility: labels are bound to their inputs, and a failed
 * sign-in is announced and takes focus.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'

vi.mock('axios', async () => {
  const actual = await vi.importActual<typeof import('axios')>('axios')
  return { ...actual, default: { ...actual.default, post: vi.fn(), isAxiosError: actual.default.isAxiosError } }
})
import axios from 'axios'
import LandingPage from '../LandingPage'

beforeEach(() => {
  vi.stubGlobal('IntersectionObserver', class {
    observe() {} disconnect() {} unobserve() {}
  })
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
})

describe('LandingPage sign-in', () => {
  it('binds each label to its input', () => {
    render(<LandingPage onSignedIn={() => {}} />)
    expect(screen.getByLabelText('Email')).toBeTruthy()
    expect(screen.getByLabelText('Password')).toBeTruthy()
  })

  it('announces a rejected sign-in, marks the fields and moves focus', async () => {
    const err = Object.assign(new Error('401'), {
      isAxiosError: true,
      response: { status: 401, data: { detail: 'Email or password is incorrect.' } },
    })
    vi.mocked(axios.post).mockRejectedValueOnce(err)
    render(<LandingPage onSignedIn={() => {}} />)
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.c' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'x' } })
    fireEvent.submit(screen.getByLabelText('Email').closest('form')!)
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toMatch(/administrator/)
    await waitFor(() => expect(document.activeElement).toBe(alert))
    expect(screen.getByLabelText('Email').getAttribute('aria-invalid')).toBe('true')
  })
})
