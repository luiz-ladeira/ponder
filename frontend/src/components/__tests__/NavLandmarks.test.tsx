/** Navigation audit fixes: landmarks and skip targets, aria-current, 24px touch targets. */
import { describe, expect, it, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'

vi.mock('../../explorer/engine', () => ({
  EXPLORER_CSS: '', EXPLORER_DATA_URL: '/x.json', mountExplorer: () => () => undefined,
}))
vi.mock('../Footer', () => ({ default: () => <footer>foot</footer> }))
vi.mock('axios', () => ({ default: { get: vi.fn(), post: vi.fn(), put: vi.fn(),
  interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } } }))

import ExplorerPage from '../ExplorerPage'
import ConsoleMenu from '../ConsoleMenu'
import SideNav from '../SideNav'
import AopRail from '../aop/AopRail'
import LandingPage from '../LandingPage'

describe('landmarks', () => {
  it('ExplorerPage has a focusable main and a skip link to it', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => undefined)))
    render(<ExplorerPage />)
    const main = screen.getByRole('main')
    expect(main.id).toBe('main')
    expect(main.getAttribute('tabindex')).toBe('-1')
    fireEvent.click(screen.getByText('Skip to main content'))
    expect(document.activeElement).toBe(main)
  })

  it('ExplorerPage says it is loading, and says when the data failed, to a screen reader', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: false, status: 500 })))
    render(<ExplorerPage />)
    expect(screen.getByRole('status').textContent).toMatch(/Loading/)
    expect((await screen.findByRole('alert')).textContent).toMatch(/could not be loaded/)
  })

  it('LandingPage skip link targets its main', () => {
    vi.stubGlobal('IntersectionObserver', class { observe() {} disconnect() {} unobserve() {} })
    vi.stubGlobal('matchMedia', () => ({ matches: false }))
    render(<LandingPage onSignedIn={() => {}} />)
    const main = screen.getByRole('main')
    expect(main.getAttribute('tabindex')).toBe('-1')
    expect(screen.getByText('Skip to main content').getAttribute('href')).toBe(`#${main.id}`)
  })
})

describe('ConsoleMenu current tab', () => {
  it('marks the given tab with aria-current', () => {
    render(<ConsoleMenu isAdmin={false} current="ker" onSelect={() => undefined} />)
    fireEvent.click(screen.getByRole('button', { name: /menu/i }))
    expect(screen.getByRole('link', { name: 'KERs' }).getAttribute('aria-current')).toBe('page')
    expect(screen.getByRole('link', { name: 'KEs' }).getAttribute('aria-current')).toBeNull()
  })
})

describe('SideNav', () => {
  const props = {
    sections: [{ key: 'a', label: 'Alpha', icon: 'page' as const }, { key: 'b', label: 'Beta', icon: 'page' as const }],
    activeSection: 'a', onSection: () => undefined, toc: [{ key: 't', label: 'Entry' }], onToc: () => undefined,
    width: 248, onWidthChange: () => undefined,
  }
  it('marks the active section and nothing else', () => {
    render(<SideNav {...props} />)
    expect(screen.getByRole('button', { name: 'Alpha' }).getAttribute('aria-current')).toBe('true')
    expect(screen.getByRole('button', { name: 'Beta' }).getAttribute('aria-current')).toBeNull()
  })
  it('gives Edit and the wiki link a 24px minimum height', () => {
    render(<SideNav {...props} onEdit={() => undefined}
      header={{ title: 'T', wikiUrl: 'https://example.org' }} />)
    expect(screen.getByRole('button', { name: 'Edit' }).style.minHeight).toBe('24px')
    expect(screen.getByRole('link', { name: /Open in AOP-Wiki/ }).style.minHeight).toBe('24px')
  })
  it('gives table-of-contents entries a 24px minimum height', () => {
    render(<SideNav {...props} sections={[{ key: 'topics', label: 'Topics', icon: 'page' as const }]}
      activeSection="topics" />)
    expect(screen.getByRole('button', { name: 'Entry' }).style.minHeight).toBe('24px')
  })
})

describe('the menu button and its drawer', () => {
  it('is named Menu without the glyph, and the drawer has a Close button', () => {
    render(<ConsoleMenu isAdmin={false} onSelect={() => undefined} />)
    const menu = screen.getByRole('button', { name: 'Menu' })
    fireEvent.click(menu)
    expect(menu.getAttribute('aria-expanded')).toBe('true')
    fireEvent.click(screen.getByRole('button', { name: 'Close' }))
    expect(menu.getAttribute('aria-expanded')).toBe('false')
  })
})

describe('AopRail current marks', () => {
  it('mark in-page buttons as the current item, as SideNav does, not as a page', () => {
    const record = { aop_id: '1', title: 'x', ker_links: [{ ker_id: '5', title: 'k', status: 'pending', evaluation_id: null }] }
    render(<AopRail {...({ record, screen: 'overview', selectedKerId: '5', kerSections: [], kerSection: '',
      onScreen: () => undefined, onSelectKer: () => undefined, onKerSection: () => undefined,
      onLeave: () => undefined, onNewAop: () => undefined, width: 250 } as any)} />)
    expect(screen.getByRole('button', { name: /KER 5/ }).getAttribute('aria-current')).toBe('true')
    expect(document.querySelector('[aria-current="page"]')).toBeNull()
  })
})

describe('AopRail', () => {
  it('Edit has a 24px minimum height', () => {
    render(<AopRail {...({ record: { aop_id: '1', title: 'x' }, links: [], onEdit: () => undefined } as any)} />)
    expect(screen.getByRole('button', { name: 'Edit' }).style.minHeight).toBe('24px')
  })
})
