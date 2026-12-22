import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { DailyBars, WeeklyUsers } from '../charts'
import { formatBytes, formatUsdTick } from '../perfHelpers'
import type { DailyRow } from '../perfTypes'

const day = (d: string, over: Partial<DailyRow> = {}): DailyRow => ({
  day: d, done: 1, failed: 0, cancelled: 0, est_usd: 0.004, unpriced_tokens: 0, p50_s: null, p90_s: null, n_timed: 0, ...over,
})
/** The y-axis tick labels (right-aligned text), not the bar labels or the day labels. */
const ticks = (container: HTMLElement) => Array.from(container.querySelectorAll('svg text[text-anchor="end"]')).map((t) => t.textContent as string)

describe('DailyBars', () => {
  it('has one tab stop per day, even for a day with both outcomes', () => {
    const { container } = render(<DailyBars mode="outcomes" days={[day('2026-12-16', { done: 3, failed: 2 }), day('2026-12-18')]} />)
    expect(container.querySelectorAll('svg [tabindex="0"]')).toHaveLength(2)
    expect(screen.getByRole('img', { name: '2026-12-16: 3 done, 2 failed or interrupted' })).toBeTruthy()
  })

  it('leaves a day with no runs as a gap, with no mark and no tab stop', () => {
    const { container } = render(<DailyBars mode="outcomes" days={[day('2026-12-16'), day('2026-12-18')]} />)
    expect(container.querySelectorAll('svg [tabindex="0"]')).toHaveLength(2)   // the 17th has none
  })

  it('uses whole-number ticks that do not repeat at a small maximum', () => {
    const { container } = render(<DailyBars mode="outcomes" days={[day('2026-12-16', { done: 1 })]} />)
    const t = ticks(container)
    expect(new Set(t).size).toBe(t.length)
    expect(t).toEqual(['0', '1'])
  })

  it('draws an unknown-cost day as a dashed empty box and a zero-cost day as a baseline', () => {
    const { container } = render(<DailyBars mode="usd" days={[day('2026-12-16', { est_usd: null }), day('2026-12-17', { est_usd: 0 })]} />)
    expect(container.querySelectorAll('svg[role="group"] rect[stroke-dasharray]')).toHaveLength(1)
    expect(screen.getByRole('img', { name: '2026-12-16: cost unknown' })).toBeTruthy()
    expect(screen.getByRole('img', { name: /2026-12-17: \$0\.00 est\./ })).toBeTruthy()
    expect(screen.getByText('Dashed box: cost unknown')).toBeTruthy()
    // No visible mark has zero height.
    for (const r of Array.from(container.querySelectorAll('svg rect[aria-hidden]'))) expect(Number(r.getAttribute('height'))).toBeGreaterThan(0)
  })

  it('gives small dollar maxima enough decimals to tell the ticks apart', () => {
    const { container } = render(<DailyBars mode="usd" days={[day('2026-12-16', { est_usd: 0.004 })]} />)
    const t = ticks(container)
    expect(t).toEqual(['$0.0000', '$0.0025', '$0.0050'])
    expect(new Set(t).size).toBe(t.length)
    expect(t.every((x) => x !== '<$0.01')).toBe(true)
  })

  it('fills the done bars with a colour of at least 3:1 against white', () => {
    const { container } = render(<DailyBars mode="outcomes" days={[day('2026-12-16', { done: 2 })]} />)
    const fill = container.querySelector('svg rect[aria-hidden][fill^="#"]')?.getAttribute('fill') as string
    const lin = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255)
      .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
    const [r, g, b] = lin(fill)
    expect(1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05)).toBeGreaterThanOrEqual(3)
  })
})

describe('WeeklyUsers', () => {
  it('uses whole-number ticks', () => {
    const { container } = render(<WeeklyUsers since="2026-11-30" weeks={[{ week: '2026-12-07', users: 1 }]} />)
    expect(ticks(container)).toEqual(['0', '1'])
  })
})

describe('tick and size formats', () => {
  it('formatUsdTick adds decimals as the maximum shrinks', () => {
    expect(formatUsdTick(2.5, 5)).toBe('$2.50')
    expect(formatUsdTick(0.025, 0.05)).toBe('$0.025')
    expect(formatUsdTick(0.0025, 0.005)).toBe('$0.0025')
  })
  it('formatBytes reads null as unknown, not 0 B', () => {
    expect(formatBytes(null)).toBe('unknown')
    expect(formatBytes(0)).toBe('0 B')
  })
})
