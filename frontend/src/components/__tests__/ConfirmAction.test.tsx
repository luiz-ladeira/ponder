/**
 * One two-step confirmation for every destructive or costly action.
 * The first click arms it and names the item; focus lands on Cancel; Escape cancels.
 */
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))

import ConfirmAction from '../ConfirmAction'
import { REASSESS_COST_WARNING } from '../EvaluationPanel'

describe('ConfirmAction', () => {
  it('does nothing on the first click except name the item and ask', async () => {
    const user = userEvent.setup()
    const onConfirm = vi.fn()
    render(<ConfirmAction label="Remove" question='Remove key event "Cell activation"?'
      consequence="The key event stays in AOP-Wiki." onConfirm={onConfirm} />)
    await user.click(screen.getByRole('button', { name: 'Remove' }))
    const dialog = screen.getByRole('alertdialog')
    expect(dialog.getAttribute('aria-label')).toBe('Remove key event "Cell activation"?')
    expect(dialog.textContent).toContain('stays in AOP-Wiki')
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('puts focus on Cancel, and confirms only on the second click', async () => {
    const user = userEvent.setup()
    const onConfirm = vi.fn()
    render(<ConfirmAction label="Remove" question="Remove it?" confirmLabel="Yes, remove" onConfirm={onConfirm} />)
    await user.click(screen.getByRole('button', { name: 'Remove' }))
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Cancel' }))
    await user.click(screen.getByRole('button', { name: 'Yes, remove' }))
    expect(onConfirm).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('alertdialog')).toBeNull()
  })

  it('cancels with Escape and with Cancel, and the action never runs', async () => {
    const user = userEvent.setup()
    const onConfirm = vi.fn()
    render(<ConfirmAction label="Remove" question="Remove it?" onConfirm={onConfirm} />)
    await user.click(screen.getByRole('button', { name: 'Remove' }))
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('alertdialog')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Remove' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('alertdialog')).toBeNull()
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('carries the re-evaluation cost warning, which says tokens and the Claude API', async () => {
    const user = userEvent.setup()
    render(<ConfirmAction label="Re-evaluate" question="Re-evaluate the topics?"
      consequence={REASSESS_COST_WARNING} onConfirm={() => undefined} />)
    await user.click(screen.getByRole('button', { name: 'Re-evaluate' }))
    expect(screen.getByRole('alertdialog').textContent).toMatch(/tokens/)
    expect(screen.getByRole('alertdialog').textContent).toMatch(/Claude API/)
  })
})
