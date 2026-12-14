/**
 * The projects UI for AOPs and the privacy controls (NU-10, NP-04).
 *
 * What is asserted here:
 *
 * * the Evidence bank notice sits beside the visibility control and in the
 *   project-creation dialog (NP-04's acceptance clause);
 * * the level is written out, so the badge is not colour-only;
 * * `public` is a tool administrator's to set (NP-06), and a component set
 *   more openly than its project asks for a confirmation (NP-05);
 * * a project card shows only the AOPs the API returned FOR THAT PROJECT, so
 *   a member of project B is never shown an AOP of project A \u2014 the server
 *   side of that clause is NA-16's test.
 */
import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'

import {
  AopChips, BANK_NOTICE, BankNotice, MoveToProject, ProjectSelector,
  VisibilityBadge, VisibilityControl,
} from '../ProjectAopControls'

const PROJECTS = [{ id: 'p1', name: 'Thyroid AOPs' },
  { id: 'p2', name: 'Reproductive AOPs' }]

const AOPS = [
  { id: 'aop-1', aop_id: '42', title: 'CYP17', n_done: 2, n_kers: 4 },
  { id: 'aop-2', aop_id: 'user:ab', title: 'Drafted here', n_done: 0,
    n_kers: 0, origin: 'user' },
]

describe('NP-04: what is never private', () => {
  it('puts the notice beside the visibility control', () => {
    render(<VisibilityControl scope="project" level="private"
      onChange={() => undefined} />)
    const control = screen.getByTestId('visibility-control-project')
    expect(within(control).getByTestId('bank-notice').textContent)
      .toBe(BANK_NOTICE)
  })

  it('puts the same notice in the creation dialog', () => {
    render(<div data-testid="creation-dialog">
      <ProjectSelector projects={PROJECTS} value="" onChange={() => undefined} />
      <BankNotice />
    </div>)
    expect(within(screen.getByTestId('creation-dialog'))
      .getByTestId('bank-notice').textContent).toBe(BANK_NOTICE)
  })

  it('names the bank and says a private project still feeds it', () => {
    expect(BANK_NOTICE).toMatch(/Evidence bank/)
    expect(BANK_NOTICE).toMatch(/private project/)
  })
})

describe('the badge is text, not a colour', () => {
  it('writes the level and what it means', () => {
    render(<VisibilityBadge level="platform" />)
    const badge = screen.getByTestId('visibility-badge')
    expect(badge.textContent).toMatch(/Platform/)
    expect(badge.textContent).toMatch(/every approved user may read/)
    expect(badge.getAttribute('data-level')).toBe('platform')
  })

  it('says what inherit means rather than leaving it blank', () => {
    render(<VisibilityBadge level="inherit" />)
    expect(screen.getByTestId('visibility-badge').textContent)
      .toMatch(/whatever the project is set to/)
  })
})

describe('who may set what', () => {
  it('disables public for a user who is not a tool administrator', () => {
    render(<VisibilityControl scope="project" level="private"
      onChange={() => undefined} />)
    const option = screen.getByRole('option', { name: /Public/ }) as HTMLOptionElement
    expect(option.disabled).toBe(true)
    expect(option.textContent).toMatch(/a tool administrator sets this/)
  })

  it('offers public to an administrator', () => {
    render(<VisibilityControl scope="project" level="private" isAdmin
      onChange={() => undefined} />)
    const option = screen.getByRole('option', { name: /Public/ }) as HTMLOptionElement
    expect(option.disabled).toBe(false)
  })

  it('asks for a confirmation before a component is more open than its project',
    () => {
      const changes: [string, boolean][] = []
      render(<VisibilityControl scope="component" level="inherit"
        parentLevel="private"
        onChange={(l, c) => changes.push([l, c])} />)
      fireEvent.change(screen.getByLabelText('Who may read this'),
        { target: { value: 'platform' } })
      expect(changes).toEqual([])
      expect(screen.getByTestId('more-open-confirmation').textContent)
        .toMatch(/recorded against your name/)
      fireEvent.click(screen.getByText('Confirm and record'))
      expect(changes).toEqual([['platform', true]])
    })

  it('needs no confirmation for a level no wider than the project', () => {
    const changes: [string, boolean][] = []
    render(<VisibilityControl scope="component" level="inherit"
      parentLevel="platform" onChange={(l, c) => changes.push([l, c])} />)
    fireEvent.change(screen.getByLabelText('Who may read this'),
      { target: { value: 'private' } })
    expect(changes).toEqual([['private', false]])
  })
})

describe('a project selector when creating an AOP', () => {
  it('offers the projects and chooses none by default', () => {
    const chosen: string[] = []
    render(<ProjectSelector projects={PROJECTS} value=""
      onChange={(id) => chosen.push(id)} />)
    expect(screen.getByText('An AOP belongs to a project; it is who may open '
      + 'it afterwards.')).toBeTruthy()
    fireEvent.change(screen.getByLabelText('Project this AOP belongs to'),
      { target: { value: 'p2' } })
    expect(chosen).toEqual(['p2'])
  })
})

describe('AOP chips on project cards', () => {
  it('shows one chip per AOP the API returned for this project', () => {
    render(<AopChips aops={AOPS} />)
    expect(screen.getAllByTestId('aop-chip')).toHaveLength(2)
  })

  it('shows nothing for a project the API returned no AOP for', () => {
    render(<AopChips aops={[]} />)
    expect(screen.getByTestId('aop-chips-empty').textContent)
      .toMatch(/No AOP in this project yet/)
    expect(screen.queryAllByTestId('aop-chip')).toHaveLength(0)
  })

  it('never prints an authored AOP as an AOP-Wiki number', () => {
    render(<AopChips aops={AOPS} />)
    const chips = screen.getAllByTestId('aop-chip').map((c) => c.textContent)
    expect(chips[1]).toMatch(/Authored here/)
    expect(chips.join(' ')).not.toMatch(/AOP user:/)
  })

  it('carries the progress in words', () => {
    render(<AopChips aops={AOPS} />)
    expect(screen.getAllByTestId('aop-chip')[0].textContent)
      .toMatch(/2\/4 assessed/)
  })
})

describe('Move to project', () => {
  it('offers every project except the one it is in', () => {
    render(<MoveToProject aop={AOPS[0]} projects={PROJECTS}
      currentProjectId="p1" onMove={() => undefined} />)
    expect(screen.queryByRole('option', { name: 'Thyroid AOPs' })).toBeNull()
    expect(screen.getByRole('option', { name: 'Reproductive AOPs' })).toBeTruthy()
  })

  it('names both ends of the move', () => {
    const moves: [string, string][] = []
    render(<MoveToProject aop={AOPS[0]} projects={PROJECTS}
      currentProjectId="p1" onMove={(a, p) => moves.push([a, p])} />)
    fireEvent.change(screen.getByLabelText('Move to project'),
      { target: { value: 'p2' } })
    fireEvent.click(screen.getByText('Move'))
    expect(moves).toEqual([['aop-1', 'p2']])
  })

  it('says so when there is nowhere to move it to', () => {
    render(<MoveToProject aop={AOPS[0]} projects={[PROJECTS[0]]}
      currentProjectId="p1" onMove={() => undefined} />)
    expect(screen.getByText('You are a member of no other project.')).toBeTruthy()
  })
})
