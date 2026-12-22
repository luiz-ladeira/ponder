import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, screen, fireEvent, cleanup } from '@testing-library/react'
import Footer from '../Footer'
import PrivacyPage, { renderMarkdown } from '../PrivacyPage'
import { parseHash } from '../../useHashRoute'

afterEach(cleanup)

describe('Privacy link and page', () => {
  // The notice still has [COUNSEL] placeholders: the page exists at #/privacy but
  // nothing links to it until the owner has reviewed the text.
  it('is not linked from the footer yet, fixed or static', () => {
    for (const position of ['fixed', 'static'] as const) {
      render(<Footer position={position} />)
      expect(screen.queryByRole('link', { name: 'Privacy' })).toBeNull()
      cleanup()
    }
  })

  it('is a route', () => {
    expect(parseHash('#/privacy').route).toBe('privacy')
  })

  it('renders the notice as written, placeholders included', () => {
    render(<PrivacyPage />)
    expect(screen.getByRole('heading', { level: 1, name: /privacy notice/i })).toBeTruthy()
    expect(screen.getAllByText(/\[COUNSEL\]/).length).toBeGreaterThan(0)
    expect(document.querySelectorAll('table').length).toBeGreaterThan(0)
    expect(screen.getByRole('contentinfo')).toBeTruthy() // footer is present
  })

  it('Back goes back, or home when there is no history', () => {
    const back = vi.spyOn(window.history, 'back').mockImplementation(() => {})
    render(<PrivacyPage />)
    const spy = vi.spyOn(window.history, 'length', 'get')
    spy.mockReturnValue(3)
    fireEvent.click(screen.getByRole('button', { name: /back/i }))
    expect(back).toHaveBeenCalled()
    spy.mockReturnValue(1)
    fireEvent.click(screen.getByRole('button', { name: /back/i }))
    expect(window.location.hash).toBe('#/')
    back.mockRestore(); spy.mockRestore()
  })

  it('renders a table and keeps only the text of a relative link', () => {
    const { container } = render(<>{renderMarkdown('| A | B |\n|---|---|\n| **x** | [T](T.md) |\n')}</>)
    expect(container.querySelectorAll('th').length).toBe(2)
    expect(container.querySelector('strong')?.textContent).toBe('x')
    expect(container.querySelector('a')).toBeNull()
    expect(container.textContent).toContain('T')
  })
})
