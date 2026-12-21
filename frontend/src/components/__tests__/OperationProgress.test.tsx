/**
 * The loading panel: a number only when the server sent one, the right ARIA
 * for both cases, Cancel only where it can work.
 */
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('axios', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

import OperationProgress from '../OperationProgress'

const base = { label: 'Reassessing KER 12', stage: 'Reading full texts', startedAt: Date.now() - 4 * 60_000 }

describe('OperationProgress', () => {
  it('shows a determinate bar with its value, stage and time', () => {
    render(<OperationProgress {...base} percent={42} etaSeconds={360} />)
    const bar = screen.getByRole('progressbar')
    expect(bar.getAttribute('aria-valuemin')).toBe('0')
    expect(bar.getAttribute('aria-valuemax')).toBe('100')
    expect(bar.getAttribute('aria-valuenow')).toBe('42')
    expect(bar.getAttribute('aria-valuetext')).toBe('Reading full texts, 42 percent')
    expect(screen.getByText('42%')).toBeTruthy()
    expect(screen.getByText('Elapsed 4 min · about 6 min left')).toBeTruthy()
  })

  it('never invents a number: no percentage gives an indeterminate bar and says so', () => {
    render(<OperationProgress {...base} percent={null} />)
    const bar = screen.getByRole('progressbar')
    expect(bar.hasAttribute('aria-valuenow')).toBe(false)
    expect(bar.getAttribute('aria-valuetext')).toBe('Working, no estimate')
    expect(screen.getByText('Reading full texts')).toBeTruthy()
    expect(screen.getByText('Elapsed 4 min · Time remaining unknown')).toBeTruthy()
    expect(screen.queryByText(/%/)).toBeNull()
  })

  it('claims no remaining time without an eta from the server', () => {
    render(<OperationProgress {...base} percent={42} />)
    expect(screen.getByText('Elapsed 4 min')).toBeTruthy()
    expect(screen.queryByText(/left|unknown/)).toBeNull()
  })

  it('offers Cancel only when the caller can stop the work', () => {
    const { rerender } = render(<OperationProgress {...base} percent={null} />)
    expect(screen.queryByRole('button', { name: 'Cancel' })).toBeNull()
    rerender(<OperationProgress {...base} percent={null} onCancel={() => undefined} />)
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeTruthy()
  })

  it('announces a change of stage and the 25, 50, 75 and 100 marks only', () => {
    const live = () => screen.getByTestId('progress-live-region')
    const { rerender } = render(<OperationProgress {...base} percent={10} />)
    expect(live().getAttribute('aria-live')).toBe('polite')
    expect(live().textContent).toBe('Reading full texts.')
    rerender(<OperationProgress {...base} percent={13} />)
    expect(live().textContent).toBe('Reading full texts.')
    rerender(<OperationProgress {...base} percent={30} />)
    expect(live().textContent).toBe('25 percent.')
    rerender(<OperationProgress {...base} percent={31} />)
    expect(live().textContent).toBe('25 percent.')
    rerender(<OperationProgress {...base} percent={55} stage="Writing topics" />)
    expect(live().textContent).toMatch(/percent\.$/)
    rerender(<OperationProgress {...base} percent={100} outcome="done" />)
    expect(live().textContent).toBe('100 percent. Complete.')
  })

  it('reports a failure as an alert with the server text', () => {
    render(<OperationProgress {...base} percent={null} outcome="failed" failure="No PDF engine is installed." />)
    expect(screen.getByRole('alert').textContent).toBe('No PDF engine is installed.')
    expect(screen.queryByRole('progressbar')).toBeNull()
  })
})
