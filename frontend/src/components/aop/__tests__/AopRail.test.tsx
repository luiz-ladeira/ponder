/** The rail lists the AOP's six screens and nothing at relationship or key event level. */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import AopRail from '../AopRail'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../../../aop/types'

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

function renderRail(rec: AopEvaluationRecord | null = record(), extra: Partial<Parameters<typeof AopRail>[0]> = {}) {
  const onScreen = vi.fn()
  const onLeave = vi.fn()
  const onEdit = vi.fn()
  render(<AopRail record={rec} screen="overview" onScreen={onScreen} width={260}
    onLeave={onLeave} onEdit={onEdit} {...extra} />)
  return { onScreen, onLeave, onEdit }
}

describe('the rail', () => {
  it('lists the six screens in order, and no relationship or key event level', () => {
    renderRail()
    const nav = screen.getByRole('navigation', { name: 'AOP workspace' })
    const labels = Array.from(nav.querySelectorAll('button')).map((b) => b.textContent?.trim())
    expect(labels).toEqual([
      '← Back', 'Edit', 'AOP overview', 'Pathway & levels', 'Overall assessment', 'AOP page', 'Evidence', 'Export',
    ])
    expect(nav.textContent).not.toMatch(/Load another AOP|KER level|Key events/)
  })

  it('names the AOP and counts the assessed relationships', () => {
    const rec = record()
    renderRail(rec)
    const done = rec.ker_links.filter((l) => l.status === 'done').length
    expect(screen.getByText(`AOP ${rec.aop_id}`)).toBeTruthy()
    expect(screen.getByText(`${done}/${rec.ker_links.length} relationships assessed`)).toBeTruthy()
  })

  it('marks the open screen and moves on a click', () => {
    const { onScreen } = renderRail(record(), { screen: 'evidence' })
    expect(screen.getByRole('button', { name: 'Evidence' }).getAttribute('aria-current')).toBe('true')
    fireEvent.click(screen.getByRole('button', { name: 'Export' }))
    expect(onScreen).toHaveBeenCalledWith('export')
  })

  it('shows the AOP-Wiki link beside Edit, or says the entry is user created', () => {
    const wiki = record()
    wiki.aop_id = '42'
    const { unmount } = render(<AopRail record={wiki} screen="overview" onScreen={() => undefined}
      width={260} onLeave={() => undefined} onEdit={() => undefined} />)
    expect(screen.getByRole('link', { name: /Open AOP-Wiki version/ }).getAttribute('href'))
      .toBe('https://aopwiki.org/aops/42')
    unmount()
    const own = record()
    own.aop_id = 'user:abc123'
    render(<AopRail record={own} screen="overview" onScreen={() => undefined}
      width={260} onLeave={() => undefined} onEdit={() => undefined} />)
    expect(screen.getByText('User created entry')).toBeTruthy()
    expect(screen.queryByRole('link', { name: /AOP-Wiki/ })).toBeNull()
  })

  it('disables the screens until the record has loaded', () => {
    renderRail(null)
    expect((screen.getByRole('button', { name: 'AOP page' }) as HTMLButtonElement).disabled).toBe(true)
  })
})
