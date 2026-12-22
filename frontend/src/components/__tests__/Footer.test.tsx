import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Footer from '../Footer'
import { HEADER_BUTTON } from '../headerButton'

describe('the footer', () => {
  it('links to the documentation in a new tab', () => {
    render(<Footer />)
    const docs = screen.getByRole('link', { name: /^Docs/ })
    expect(docs.getAttribute('href')).toBe('/api/docs-page')
    expect(docs.getAttribute('target')).toBe('_blank')
    expect(docs.textContent).toContain('(opens in a new tab)')
  })
})

describe('the header button style', () => {
  it('has one height rule and keeps the 24 px minimum target', () => {
    expect(HEADER_BUTTON.minHeight).toBeGreaterThanOrEqual(24)
    expect(HEADER_BUTTON.display).toBe('inline-flex')
    expect(HEADER_BUTTON.boxSizing).toBe('border-box')
  })
})
