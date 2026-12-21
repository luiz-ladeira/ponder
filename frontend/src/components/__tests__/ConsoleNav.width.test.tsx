/**
 * The console's left panel can be widened and narrowed: by drag, by the arrow keys, reset by a
 * double-click; the width is remembered, and a browser that refuses storage does not break it.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import ConsoleNav from '../ConsoleNav'

const KEY = 'ponder.consoleNavWidth'
const panel = (props: Partial<React.ComponentProps<typeof ConsoleNav>> = {}) => (
  <ConsoleNav current="projects" isAdmin={false} narrow={false} resizable onSelect={() => undefined} {...props} />)
const handle = () => screen.getByRole('separator', { name: 'Resize the console menu' })
const widthOf = () => (screen.getByRole('navigation', { name: 'Console sections' }) as HTMLElement).style.width

beforeEach(() => localStorage.clear())
afterEach(() => vi.restoreAllMocks())

describe('the console panel resize handle', () => {
  it('is a focusable vertical separator that reports its width and limits', () => {
    render(panel())
    const h = handle()
    expect(h.getAttribute('aria-orientation')).toBe('vertical')
    expect(h.tabIndex).toBe(0)
    expect(h.getAttribute('aria-valuenow')).toBe('212')
    expect(h.getAttribute('aria-valuemin')).toBe('180')
    expect(h.getAttribute('aria-valuemax')).toBe('420')
    expect(widthOf()).toBe('212px')
    expect(h.getAttribute('aria-valuetext')).toBe('212 pixels')
    // The keyboard instructions are reachable, not only in the tooltip.
    expect(document.getElementById(h.getAttribute('aria-describedby') ?? '')?.textContent).toMatch(/arrow keys.*Home.*End/)
  })

  it('End makes it widest', () => {
    render(panel())
    fireEvent.keyDown(handle(), { key: 'End' })
    expect(widthOf()).toBe('420px')
  })

  it('arrow keys change the width in steps, inside the limits', () => {
    render(panel())
    fireEvent.keyDown(handle(), { key: 'ArrowRight' })
    expect(handle().getAttribute('aria-valuenow')).toBe('228')
    expect(widthOf()).toBe('228px')
    fireEvent.keyDown(handle(), { key: 'ArrowLeft' })
    fireEvent.keyDown(handle(), { key: 'ArrowLeft' })
    expect(widthOf()).toBe('196px')
    for (let i = 0; i < 5; i++) fireEvent.keyDown(handle(), { key: 'ArrowLeft' })
    expect(widthOf()).toBe('180px')
    for (let i = 0; i < 30; i++) fireEvent.keyDown(handle(), { key: 'ArrowRight' })
    expect(widthOf()).toBe('420px')
  })

  it('a drag moves the width by the distance dragged', () => {
    render(panel())
    // jsdom has no PointerEvent, so mouse events carry the coordinates under the pointer event names.
    const fire = (type: string, clientX: number) => fireEvent(handle(), new MouseEvent(type, { clientX, bubbles: true }))
    fire('pointerdown', 200)
    fire('pointermove', 240)
    expect(widthOf()).toBe('252px')
    fire('pointerup', 240)
    fire('pointermove', 300)
    expect(widthOf()).toBe('252px')
  })

  it('a double-click, Home or Enter puts the default back', () => {
    render(panel())
    fireEvent.keyDown(handle(), { key: 'ArrowRight' })
    fireEvent.doubleClick(handle())
    expect(widthOf()).toBe('212px')
    fireEvent.keyDown(handle(), { key: 'ArrowRight' })
    fireEvent.keyDown(handle(), { key: 'Home' })
    expect(widthOf()).toBe('212px')
    fireEvent.keyDown(handle(), { key: 'ArrowRight' })
    fireEvent.keyDown(handle(), { key: 'Enter' })
    expect(widthOf()).toBe('212px')
  })

  it('remembers the width and restores it on the next visit', () => {
    const first = render(panel())
    fireEvent.keyDown(handle(), { key: 'ArrowRight' })
    expect(localStorage.getItem(KEY)).toBe('228')
    first.unmount()
    render(panel())
    expect(widthOf()).toBe('228px')
  })

  it('ignores a stored value that is not a sensible width', () => {
    localStorage.setItem(KEY, 'wide')
    render(panel())
    expect(widthOf()).toBe('212px')
    localStorage.setItem(KEY, '9000')
    render(panel())
    expect(screen.getAllByRole('navigation', { name: 'Console sections' })[1].style.width).toBe('420px')
  })

  it('still works when the browser refuses storage', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('denied') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('denied') })
    render(panel())
    expect(widthOf()).toBe('212px')
    fireEvent.keyDown(handle(), { key: 'ArrowRight' })
    expect(widthOf()).toBe('228px')
  })

  it('is absent on the narrow strip and in the menu dialog', () => {
    const narrow = render(panel({ narrow: true }))
    expect(screen.queryByRole('separator')).toBeNull()
    narrow.unmount()
    render(panel({ resizable: false }))
    expect(screen.queryByRole('separator')).toBeNull()
    expect(widthOf()).toBe('212px')
  })
})
