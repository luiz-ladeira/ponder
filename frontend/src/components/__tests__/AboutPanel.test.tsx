import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import AboutPanel from '../AboutPanel'
import { APP_NAME, APP_VERSION } from '../../appInfo'

describe('AboutPanel', () => {
  it('is a dialog with the app name and version from appInfo', () => {
    render(<AboutPanel onClose={() => {}} />)
    expect(screen.getByRole('dialog', { name: `About ${APP_NAME}` })).toBeTruthy()
    expect(screen.getByRole('heading', { level: 1, name: APP_NAME })).toBeTruthy()
    expect(screen.getByText(`v${APP_VERSION}`)).toBeTruthy()
  })

  it('has a heading for each section', () => {
    render(<AboutPanel onClose={() => {}} />)
    const names = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)
    expect(names).toEqual(['How a result is built and checked',
      'Inside a Ponder assessment', 'Limits worth knowing'])
  })

  it('closes on Escape and on the close button', async () => {
    const onClose = vi.fn()
    render(<AboutPanel onClose={onClose} />)
    await userEvent.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledTimes(1)
    await userEvent.click(screen.getByRole('button', { name: `Close About ${APP_NAME}` }))
    expect(onClose).toHaveBeenCalledTimes(2)
  })

  it('opens the documentation in a new tab and says so to screen readers', () => {
    render(<AboutPanel onClose={() => {}} />)
    const link = screen.getByRole('link', { name: /Open the full documentation/ })
    expect(link.getAttribute('href')).toBe('/api/docs-page')
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.textContent).toContain('(opens in a new tab)')
  })
})
