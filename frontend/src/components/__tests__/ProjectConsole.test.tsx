import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import ProjectConsole from '../ProjectConsole'
import { parseHash, hashFor } from '../../useHashRoute'

describe('ProjectConsole placeholder', () => {
  it('shows the project name and goes back to Projects', async () => {
    const onBack = vi.fn()
    render(<ProjectConsole projectId="p1" projectName="Liver study" onBack={onBack} />)
    expect(screen.getByRole('heading', { name: 'Liver study' })).toBeTruthy()
    await userEvent.click(screen.getByRole('button', { name: '← Projects' }))
    expect(onBack).toHaveBeenCalled()
    expect(document.body.textContent).not.toMatch(/console/i)
  })
})

describe('the project route', () => {
  it('parses #/project/<id>', () => {
    expect(parseHash('#/project/p%201')).toEqual({ route: 'project', params: ['p 1'] })
    expect(hashFor('project', ['p 1'])).toBe('#/project/p%201')
  })
})
