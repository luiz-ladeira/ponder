import { describe, expect, it } from 'vitest'
import {
  deltaText, fillDays, formatTokens, formatUsd, jitter, nLabel, niceMax, percentile, rankCosts,
  sampleKind, sampleLabel, showP90, stackGeometry, statusWord,
} from '../perfHelpers'
import type { DayRow, RunCostRow } from '../perfTypes'

describe('small samples', () => {
  it('names the sample by its size', () => {
    expect(sampleLabel(0)).toBe('No runs in this period')
    expect(nLabel(0)).toBe('n = 0')
    expect(sampleLabel(3)).toBe('n = 3')
    expect(sampleLabel(5)).toBe('n = 5, indicative')
    expect(sampleLabel(19)).toBe('n = 19, indicative')
    expect(sampleLabel(20)).toBe('n = 20')
  })
  it('shows p90 from 5 runs only', () => {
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
  it('puts a state in a word', () => {
    expect(['up', 'degraded', 'down', 'disabled', undefined].map(statusWord))
      .toEqual(['Up', 'Slow', 'Down', 'Disabled', 'Unknown'])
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
  it('jitters deterministically inside [0, 1)', () => {
    expect(jitter(7)).toBe(jitter(7))
    for (let i = 0; i < 50; i++) { expect(jitter(i)).toBeGreaterThanOrEqual(0); expect(jitter(i)).toBeLessThan(1) }
  })
  it('interpolates a percentile', () => {
    expect(percentile([], 0.5)).toBeNull()
    expect(percentile([10, 30, 20], 0.5)).toBe(20)
    expect(percentile([10, 20], 0.5)).toBe(15)
  })
})

const run = (label: string, usd: number | null): RunCostRow => ({
  run_id: label, kind: 'ker', label, model: 'claude-haiku-4-5', started_at: '', duration_s: 1, status: 'done',
  papers_read: 1, calls: 1, retries: 0, errors: 0, input_tokens: 1, output_tokens: 1,
  cache_read_tokens: 0, cache_write_tokens: 0, total_tokens: 2, est_usd: usd,
})

describe('ranked cost', () => {
  it('keeps the top ones and folds the rest, and unpriced runs, into Other', () => {
    const rows = rankCosts([run('a', 1), run('b', 3), run('c', 2), run('d', null), run('e', 0.5)], 2)
    expect(rows.map((r) => r.label)).toEqual(['b', 'c', 'Other (3 runs)'])
    expect(rows[2].usd).toBe(1.5)
  })
  it('leaves Other unknown when nothing in it has a price', () => {
    expect(rankCosts([run('a', 1), run('b', null)], 1)[1].usd).toBeNull()
  })
  it('has no Other for few runs', () => {
    expect(rankCosts([run('a', 1)], 10)).toHaveLength(1)
  })
})

describe('days with no runs', () => {
  const day = (d: string): DayRow => ({ day: d, model_breakdown: [], input_tokens: 1, output_tokens: 1,
    cache_read_tokens: 0, cache_write_tokens: 0, total_tokens: 2, est_usd: null })
  it('become empty columns between the first and last day', () => {
    const out = fillDays([day('2026-12-03'), day('2026-12-01')])
    expect(out.map((d) => d.day)).toEqual(['2026-12-01', '2026-12-02', '2026-12-03'])
    expect('empty' in out[1]).toBe(true)
    expect('empty' in out[0]).toBe(false)
  })
  it('handles no days', () => { expect(fillDays([])).toEqual([]) })
})
