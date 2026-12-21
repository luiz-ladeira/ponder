/** The origin sign beside Edit, and the left-panel order of the KER and KE workspaces. */
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import EntryOrigin from '../EntryOrigin'
import SideNav from '../SideNav'
import { SECTIONS } from '../EvaluationPanel'
import { KE_SECTIONS } from '../KeTab'

describe('EntryOrigin', () => {
  it('links to the AOP-Wiki version when the entry has a page', () => {
    render(<EntryOrigin wikiUrl="/entries/page/1" />)
    const link = screen.getByRole('link', { name: /Open AOP-Wiki version/ })
    expect(link.getAttribute('href')).toBe('/entries/page/1')
    expect(screen.queryByText('User created entry')).toBeNull()
  })

  it('says User created entry, with no link, for an authored entry', () => {
    render(<EntryOrigin wikiUrl={null} />)
    expect(screen.getByText('User created entry')).toBeTruthy()
    expect(screen.queryByRole('link')).toBeNull()
  })
})

describe('SideNav header', () => {
  const nav = (props: object) => render(
    <SideNav sections={[]} activeSection="" onSection={() => undefined} toc={[]} onToc={() => undefined}
      width={248} onWidthChange={() => undefined} {...props} />)

  it('shows the sign beside Edit', () => {
    nav({ header: { title: 'KER 1', wikiUrl: null }, onEdit: vi.fn() })
    expect(screen.getByRole('button', { name: 'Edit' })).toBeTruthy()
    expect(screen.getByText('User created entry')).toBeTruthy()
  })

  it('shows no sign without an Edit button', () => {
    nav({ header: { title: 'KER 1', wikiUrl: '/entries/x' } })
    expect(screen.queryByRole('link')).toBeNull()
  })
})

describe('left-panel order', () => {
  it('puts Evidence before Export in the KER workspace', () => {
    const labels = SECTIONS.map((s) => s.label)
    expect(labels.indexOf('Evidence')).toBe(labels.indexOf('Export') - 1)
    expect(labels[labels.length - 1]).toBe('Export')
  })

  it('puts Evidence before Export in the KE workspace', () => {
    expect(KE_SECTIONS.map((s) => s.label).slice(-2)).toEqual(['Evidence', 'Export'])
  })
})
