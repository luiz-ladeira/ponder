/** The KER workspace's panel uses the shared resize handle: separator role, arrow keys inside SideNav's own bounds. */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import SideNav, { DEFAULT_NAV_WIDTH, MAX_NAV_WIDTH, MIN_NAV_WIDTH } from '../SideNav'

function mount(width = DEFAULT_NAV_WIDTH) {
  const onWidthChange = vi.fn()
  render(<SideNav sections={[]} activeSection="" onSection={() => undefined} toc={[]} onToc={() => undefined}
    onNewKer={() => undefined} width={width} onWidthChange={onWidthChange} />)
  return { onWidthChange, handle: screen.getByRole('separator', { name: 'Resize the workspace menu' }) }
}

describe('the KER workspace panel handle', () => {
  it('is a separator with the panel bounds, moved by the keyboard', () => {
    const { handle, onWidthChange } = mount()
    expect(handle.getAttribute('aria-valuemin')).toBe(String(MIN_NAV_WIDTH))
    expect(handle.getAttribute('aria-valuemax')).toBe(String(MAX_NAV_WIDTH))
    fireEvent.keyDown(handle, { key: 'ArrowRight' })
    expect(onWidthChange).toHaveBeenLastCalledWith(DEFAULT_NAV_WIDTH + 16)
    fireEvent.keyDown(handle, { key: 'End' })
    expect(onWidthChange).toHaveBeenLastCalledWith(MAX_NAV_WIDTH)
    fireEvent.doubleClick(handle)
    expect(onWidthChange).toHaveBeenLastCalledWith(DEFAULT_NAV_WIDTH)
  })

  it('does not go below the minimum', () => {
    const { handle, onWidthChange } = mount(MIN_NAV_WIDTH)
    fireEvent.keyDown(handle, { key: 'ArrowLeft' })
    expect(onWidthChange).toHaveBeenLastCalledWith(MIN_NAV_WIDTH)
  })
})
