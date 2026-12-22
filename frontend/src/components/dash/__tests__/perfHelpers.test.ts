import { describe, expect, it } from 'vitest'
import {
  ago, deltaText, fillDays, formatTokens, formatUsd, niceMax, sampleKind, showP90, sourceLevel,
  stackGeometry, successLevel,
} from '../perfHelpers'
import type { DailyRow } from '../perfTypes'

describe('small samples', () => {
  it('shows p90 from 5 runs only, and marks 5 to 19 indicative', () => {
    expect([0, 4, 5, 19, 20].map(sampleKind)).toEqual(['none', 'tiny', 'indicative', 'indicative', 'plain'])
    expect(showP90(4)).toBe(false)
    expect(showP90(5)).toBe(true)
  })
})

describe('delta, dollars and tokens', () => {
  it('writes a delta, and nothing without a usable previous figure', () => {
    expect(deltaText(112, 100)).toBe('+12% vs previous')
    expect(deltaText(80, 100)).toBe('-20% vs previous')
    expect(deltaText(5, 0)).toBeNull()
    expect(deltaText(5, null)).toBeNull()
    expect(deltaText(null, 5)).toBeNull()
  })
  it('formats dollars, with null as unknown', () => {
    expect(formatUsd(1.234)).toBe('$1.23')
    expect(formatUsd(0.001)).toBe('<$0.01')
    expect(formatUsd(0)).toBe('$0.00')
    expect(formatUsd(null)).toBe('cost unknown')
  })
  it('shortens token counts', () => {
    expect(formatTokens(950)).toBe('950')
    expect(formatTokens(1500)).toBe('1.5k')
    expect(formatTokens(2_400_000)).toBe('2.4M')
    expect(formatTokens(null)).toBe('-')
  })
})

describe('ago', () => {
  const now = Date.parse('2026-12-18T12:00:00Z')
  it('counts in seconds, minutes, hours and days', () => {
    expect(ago('2026-12-18T11:59:18Z', now)).toBe('42 s ago')
    expect(ago('2026-12-18T11:55:00Z', now)).toBe('5 min ago')
    expect(ago('2026-12-18T09:00:00Z', now)).toBe('3 h ago')
    expect(ago('2026-12-16T12:00:00Z', now)).toBe('2 d ago')
  })
  it('is empty for a missing or unreadable date, and never negative', () => {
    expect(ago(null, now)).toBe('')
    expect(ago('nonsense', now)).toBe('')
    expect(ago('2026-12-18T12:00:30Z', now)).toBe('0 s ago')
  })
})

describe('levels', () => {
  it('puts a source state in a level and a word; a missing state is unknown, never up', () => {
    expect(['up', 'degraded', 'down', 'disabled', null, undefined, 'odd'].map((s) => sourceLevel(s)))
      .toEqual([
        { level: 'ok', word: 'Up' }, { level: 'warn', word: 'Slow' }, { level: 'bad', word: 'Down' },
        { level: 'off', word: 'Disabled' }, { level: 'unknown', word: 'Unknown' },
        { level: 'unknown', word: 'Unknown' }, { level: 'unknown', word: 'Unknown' },
      ])
  })
  it('judges success: under 90% warns, under 75% is bad', () => {
    expect([1, 0.9, 0.89, 0.75, 0.74].map(successLevel)).toEqual(['ok', 'ok', 'warn', 'warn', 'bad'])
  })
})

describe('chart geometry', () => {
  it('rounds a maximum up to 1, 2 or 5 times a power of ten', () => {
    expect([0, 0.3, 1, 1.1, 2.1, 5, 6, 130, 4_200_000].map(niceMax)).toEqual([1, 0.5, 1, 2, 5, 5, 10, 200, 5_000_000])
  })
  it('stacks from the baseline up, starting at zero', () => {
    const g = stackGeometry([25, 25, 0], 100, 200)
    expect(g[0]).toEqual({ y: 150, h: 50 })
    expect(g[1]).toEqual({ y: 100, h: 50 })
    expect(g[2].h).toBe(0)
    expect(stackGeometry([5], 0, 200)[0].h).toBe(0)
  })
})

describe('days with no runs', () => {
  const day = (d: string): DailyRow => ({ day: d, done: 1, failed: 0, cancelled: 0, est_usd: null, unpriced_tokens: 0, p50_s: null, p90_s: null, n_timed: 0 })
  it('become gaps between the first and last day, not zero-height bars', () => {
    const out = fillDays([day('2026-12-03'), day('2026-12-01')])
    expect(out.map((d) => d.day)).toEqual(['2026-12-01', '2026-12-02', '2026-12-03'])
    expect('empty' in out[1]).toBe(true)
    expect('empty' in out[0]).toBe(false)
    expect(out[1]).toEqual({ day: '2026-12-02', empty: true })
  })
  it('handles no days', () => { expect(fillDays([])).toEqual([]) })
})
