import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen, within, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import PerformanceTab from '../PerformanceTab'
import Console from '../Console'
import type { SessionState, User } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

type Cfg = { params: { part: string; range?: string }; signal: AbortSignal }
const calls = (part: string) => get.mock.calls.filter((c) => (c[1] as Cfg).params.part === part)

const STATUS_FULL = {
  generated_at: '2026-12-18T10:00:00Z',
  sources: {
    checked_at: '2026-12-18T09:59:30Z',
    europe_pmc: { search: 'up', fulltext: 'degraded', detail: 'old', search_detail: 'Search answers', fulltext_detail: 'Full text is slow' },
    ncbi_pmc: { fulltext: 'disabled', detail: 'Fallback is off' },
    message: 'Downloads may go to NCBI PMC.', probe_seconds: { search: 0.4, fulltext: 2.1, ncbi: null },
  },
  limiter: { max_concurrent: 4, inflight: 2, blocked: 1, budget_use: 0.85 },
  running: {
    running: 1, queued: 1, oldest_queued_s: 90, since: '2026-12-18T06:30:00Z',
    rows: [
      { job_id: 'j1', kind: 'ker_evaluation', label: 'KER 2002', project_name: 'Skin project', run_by: 'Anna',
        status: 'running', stage: 'Reading papers', running_for_s: 300, queue_wait_s: 12, tokens_total: 1500,
        est_usd: 0.04, model: 'claude-haiku-4-5', email: 'anna@example.test' },
      { job_id: 'j2', kind: 'ker_evaluation', label: 'KER 9', project_name: null, run_by: null, status: 'queued',
        stage: null, running_for_s: 0, queue_wait_s: null, tokens_total: 0, est_usd: null, model: null },
    ],
  },
  last_24h: { done: 8, failed: 2, interrupted: 1, cancelled: 1, failure_rate: 3 / 11 },
  latency: { kind: 'ker_evaluation', n: 12, p50_s: 600, p90_s: 900, baseline_p50_s: 500, baseline_n: 20, ratio: 1.2 },
  last_success: { ended_at: '2026-12-18T07:00:00Z', label: 'KER 2002' },
  spend: { today_usd: 1.5, today_unpriced_tokens: 0, usual_day_usd: 2 },
  metering: { since: '2026-12-18T06:30:00Z', calls_unattributed: 3, runs_not_recorded: 1, calls_not_counted: 0, lost_runs: 0 },
  price_table: { as_of: '2026-11-01', stale: false },
  attention: [
    { severity: 'critical', code: 'failure_rate', label: '3 of 11 runs failed in the last 24 h (limit 25%)', link: null },
    { severity: 'warning', code: 'source_epmc_fulltext_degraded', label: 'Europe PMC full text is slow', link: '#/console/settings' },
  ],
  not_evaluated: ['Spend spike: fewer than 3 earlier days'],
  users: { rows: [{ display_name: 'Anna', email: 'anna@example.test' }] },
}

const STATUS_EMPTY = {
  generated_at: '2026-12-18T10:00:00Z', sources: null, limiter: null,
  running: { running: 0, queued: 0, oldest_queued_s: null, since: '2026-12-18T06:30:00Z', rows: [] },
  last_24h: { done: 2, failed: 1, interrupted: 0, cancelled: 0, failure_rate: null },
  latency: { kind: 'ker_evaluation', n: 3, p50_s: null, p90_s: null, baseline_p50_s: null, baseline_n: 0, ratio: null },
  last_success: null,
  spend: { today_usd: null, today_unpriced_tokens: 0, usual_day_usd: null },
  metering: { since: '2026-12-18T06:30:00Z', calls_unattributed: 0, runs_not_recorded: 0, calls_not_counted: 0, lost_runs: 0 },
  price_table: { as_of: null, stale: false },
  attention: [], not_evaluated: ['Source status: not checked yet'],
}

const day = (d: string, over = {}) => ({
  day: d, done: 4, failed: 1, cancelled: 0, est_usd: 1.5, unpriced_tokens: 0, p50_s: 600, p90_s: 900, n_timed: 6, ...over,
})
const PERIOD = {
  generated_at: '2026-12-18T10:00:00Z', range: '7d',
  outcomes: [
    { kind: 'ker_evaluation', label: 'KER assessment', done: 6, failed: 1, interrupted: 0, cancelled: 0, success_rate: 6 / 7, p50_s: 600 },
    { kind: 'aop_derivation', label: 'AOP derivation', done: 1, failed: 1, interrupted: 1, cancelled: 0, success_rate: null, p50_s: 100 },
  ],
  daily: [day('2026-12-16'), day('2026-12-18', { n_timed: 2, p50_s: null, p90_s: null })],
  spend: { est_usd: 3.5, unpriced_tokens: 20, previous_est_usd: 2.5 },
  by_stage: [{ stage: 'Reading papers', runs: 3, p50_s: 90, p90_s: 150, max_s: 160 },
             { stage: 'Synthesis', runs: 12, p50_s: 45, p90_s: 80, max_s: 90 }],
  stage_rows_skipped: 2,
  by_model: [{ model: 'claude-haiku-4-5', calls: 10, retries: 1, errors: 0, input_tokens: 1000, output_tokens: 500,
               cache_read_tokens: 0, cache_write_tokens: 0, total_tokens: 1500, est_usd: 3.5 },
             { model: 'claude-future-1', calls: 2, retries: 0, errors: 1, input_tokens: 15, output_tokens: 5,
               cache_read_tokens: 0, cache_write_tokens: 0, total_tokens: 20, est_usd: null }],
  costliest: {
    rows: [{ run_id: 'r1', label: 'KER 2002', kind: 'ker_evaluation', status: 'done', model: 'claude-haiku-4-5',
             started_at: '2026-12-18T09:00:00Z', duration_s: 300, total_tokens: 1500, est_usd: 3.5 },
           { run_id: 'r2', label: 'KER 7', kind: 'ker_evaluation', status: 'failed', model: 'claude-future-1',
             started_at: '2026-12-17T09:00:00Z', duration_s: 30, total_tokens: 20, est_usd: null }],
    total_runs: 9, total_usd: 3.5,
  },
  fulltext: { europepmc: 80, pmc: 15, other: 0, failed: 5, success_rate: 0.95 },
  price_table: { as_of: '2026-11-01', note: 'List prices, not billing.' },
}
const PERIOD_EMPTY = {
  generated_at: '2026-12-18T10:00:00Z', range: '7d', outcomes: [], daily: [],
  spend: { est_usd: null, unpriced_tokens: 0, previous_est_usd: null }, by_stage: [], stage_rows_skipped: 0,
  by_model: [], costliest: { rows: [], total_runs: 0, total_usd: null },
  fulltext: { europepmc: 0, pmc: 0, other: 0, failed: 0, success_rate: null },
  price_table: { as_of: null, note: '' },
}
const periodFor = (range: string) => (range === '30d'
  ? { ...PERIOD, range: '30d', spend: { est_usd: 9, unpriced_tokens: 0, previous_est_usd: null } }
  : { ...PERIOD, range })

const ok = (data: unknown) => () => Promise.resolve({ data })
const fail = (status?: number, detail?: string) => () => Promise.reject(
  status ? { response: { status, data: { detail } }, message: `HTTP ${status}` } : new Error('network down'))
function defer<T>() {
  let resolve!: (v: T) => void
  const promise = new Promise<T>((r) => { resolve = r })
  return { promise, resolve }
}
/** Answer by `params.part`; `period` also gets the range asked for. */
function serve(status: () => Promise<unknown>, period: (range: string) => Promise<unknown> = (r) => Promise.resolve({ data: periodFor(r) })) {
  get.mockImplementation((_url: string, cfg: Cfg) =>
    cfg.params.part === 'status' ? status() : period(cfg.params.range ?? '7d'))
}

beforeEach(() => { get.mockReset(); window.location.hash = '' })

/** The Period part lives on its own tab: open it the way a user does. */
const openTab = async (name: string) => { await userEvent.click(await screen.findByRole('tab', { name })) }
const openPerformance = () => openTab('Performance')

describe('the tabs', () => {
  const NAMES = ['Status', 'Indicators', 'Usage', 'Maintenance', 'Performance']
  const selected = () => screen.getAllByRole('tab').filter((t) => t.getAttribute('aria-selected') === 'true').map((t) => t.textContent)

  it('opens on Status, polls only the status, and mounts only the open panel', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await screen.findByText('1 problem, 1 warning')
    expect(screen.getAllByRole('tab').map((t) => t.textContent)).toEqual(NAMES)
    expect(selected()).toEqual(['Status'])
    expect(calls('status')).toHaveLength(1)
    expect(calls('period')).toHaveLength(0)
    expect(screen.getAllByRole('tabpanel')).toHaveLength(1)
    expect(screen.getByRole('tabpanel').getAttribute('aria-labelledby')).toBe(screen.getByRole('tab', { name: 'Status' }).id)
    expect(screen.queryByText('Finished runs per day')).toBeNull()
  })

  it('has one tab stop: only the selected tab is reachable by Tab', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await screen.findByText('1 problem, 1 warning')
    expect(screen.getAllByRole('tab').map((t) => t.tabIndex)).toEqual([0, -1, -1, -1, -1])
  })

  it('moves selection and focus with the arrows (wrapping), Home and End', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await screen.findByText('1 problem, 1 warning')
    const user = userEvent.setup()
    screen.getByRole('tab', { name: 'Status' }).focus()
    await user.keyboard('{ArrowRight}')
    await waitFor(() => expect(selected()).toEqual(['Indicators']))
    expect(document.activeElement).toBe(screen.getByRole('tab', { name: 'Indicators' }))
    await user.keyboard('{End}')
    await waitFor(() => expect(selected()).toEqual(['Performance']))
    await user.keyboard('{ArrowRight}')
    await waitFor(() => expect(selected()).toEqual(['Status']))
    await user.keyboard('{ArrowLeft}')
    await waitFor(() => expect(selected()).toEqual(['Performance']))
    await user.keyboard('{Home}')
    await waitFor(() => expect(selected()).toEqual(['Status']))
    expect(document.activeElement).toBe(screen.getByRole('tab', { name: 'Status' }))
  })

  it('opens the tab a link names, and falls back to Status for an unknown one', async () => {
    window.location.hash = '#/console/performance/usage'
    serve(ok(STATUS_FULL))
    const { unmount } = render(<PerformanceTab />)
    expect(selected()).toEqual(['Usage'])
    expect(calls('status')).toHaveLength(0)
    expect(calls('usage')).toHaveLength(1)
    unmount()
    window.location.hash = '#/console/performance/nonsense'
    render(<PerformanceTab />)
    expect(selected()).toEqual(['Status'])
  })

  it('selects by replacing the hash, so history does not grow', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await screen.findByText('1 problem, 1 warning')
    const before = window.history.length
    const user = userEvent.setup()
    await user.click(screen.getByRole('tab', { name: 'Maintenance' }))
    await waitFor(() => expect(selected()).toEqual(['Maintenance']))
    expect(window.location.hash).toBe('#/console/performance/maintenance')
    expect(window.history.length).toBe(before)
  })
})

describe('the status banner', () => {
  it('says "All clear" when nothing needs attention, and lists what was not judged', async () => {
    serve(ok(STATUS_EMPTY))
    render(<PerformanceTab />)
    expect(await screen.findByText('All clear')).toBeTruthy()
    expect(screen.getByText(/Not judged: Source status: not checked yet\./)).toBeTruthy()
  })

  it('counts problems and warnings, with the limit text and a word for each severity', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    expect(await screen.findByText('1 problem, 1 warning')).toBeTruthy()
    expect(screen.getByText(/3 of 11 runs failed in the last 24 h \(limit 25%\)/)).toBeTruthy()
    expect(screen.getByText('Critical')).toBeTruthy()
    expect(screen.getByText('Warning')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Open' }).getAttribute('href')).toBe('#/console/settings')
    expect(screen.getByText(/Not judged: Spend spike/)).toBeTruthy()
    const live = screen.getByText('1 problem, 1 warning').closest('[aria-live="polite"]')
    expect(live).toBeTruthy()
  })

  it('counts only warnings as warnings', async () => {
    serve(ok({ ...STATUS_EMPTY, attention: [STATUS_FULL.attention[1], { ...STATUS_FULL.attention[1], code: 'x' }] }))
    render(<PerformanceTab />)
    expect(await screen.findByText('2 warnings')).toBeTruthy()
  })

  it('is "Unknown" when the status cannot be loaded, not "All clear"', async () => {
    serve(fail(), ok(PERIOD))
    render(<PerformanceTab />)
    expect(await screen.findByText('Unknown: status not loaded')).toBeTruthy()
    expect(screen.queryByText('All clear')).toBeNull()
    expect(screen.queryByText('Can work start?')).toBeNull()
  })
})

describe('can work start', () => {
  it('gives each source a word and its own detail, probe time and age', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    const tiles = within(await screen.findByRole('list', { name: 'Paper sources' }))
    expect(tiles.getByText('Up')).toBeTruthy()
    expect(tiles.getByText('Slow')).toBeTruthy()
    expect(tiles.getByText('Disabled')).toBeTruthy()
    expect(tiles.getByText('Search answers')).toBeTruthy()
    expect(tiles.getByText('Full text is slow')).toBeTruthy()
    expect(tiles.getByText('Fallback is off')).toBeTruthy()
    expect(tiles.getByText('probe took 2.1 s')).toBeTruthy()
    expect(tiles.getAllByText('checked 30 s ago').length).toBeGreaterThan(0)
    expect(screen.getByText('Downloads may go to NCBI PMC.')).toBeTruthy()
  })

  it('reads a source status older than 5 minutes as unknown, not as up', async () => {
    const sources = { ...STATUS_FULL.sources, checked_at: '2026-12-18T09:50:00Z' }
    serve(ok({ ...STATUS_FULL, sources }))
    render(<PerformanceTab />)
    const tiles = within(await screen.findByRole('list', { name: 'Paper sources' }))
    expect(tiles.getAllByText('Unknown')).toHaveLength(2)
    expect(tiles.getAllByText('Last checked 10 min ago')).toHaveLength(2)
    expect(tiles.getByText('Disabled')).toBeTruthy()
    expect(tiles.queryByText('Up')).toBeNull()
  })

  it('says "Not checked yet" three times, and "Capacity not reported", when they are null', async () => {
    serve(ok(STATUS_EMPTY))
    render(<PerformanceTab />)
    expect(await screen.findAllByText('Not checked yet')).toHaveLength(3)
    expect(screen.getByText('Capacity not reported')).toBeTruthy()
  })

  it('shows throttling as information, with the budget as a number', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    expect(await screen.findByText('Throttled')).toBeTruthy()
    expect(screen.getByText('2 / 4 in flight')).toBeTruthy()
    expect(screen.getByText('1 waiting for rate budget')).toBeTruthy()
    expect(screen.getByText('budget 85%')).toBeTruthy()
    expect(screen.getByText('Throttling explains slow runs; it is not a fault.')).toBeTruthy()
  })

  it('says "Free" when nothing waits and the budget is low', async () => {
    serve(ok({ ...STATUS_FULL, limiter: { max_concurrent: 4, inflight: 0, blocked: 0, budget_use: null } }))
    render(<PerformanceTab />)
    expect(await screen.findByText('Free')).toBeTruthy()
    expect(screen.getByText('rate budget unused')).toBeTruthy()
  })
})

describe('is work getting done', () => {
  it('shows the queue, the 24 h outcome breakdown and the run time against usual', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    const tiles = within(await screen.findByRole('list', { name: 'Is work getting done' }))
    expect(tiles.getByText('1 running, 1 queued')).toBeTruthy()
    expect(tiles.getByText('oldest wait 2 min')).toBeTruthy()
    expect(tiles.getByText('27.3%')).toBeTruthy()
    expect(tiles.getByText('3 failed of 11, last 24 h')).toBeTruthy()
    expect(tiles.getByText('done 8 · failed 2 · interrupted 1 · cancelled 1')).toBeTruthy()
    expect(tiles.getByText('p50 10 min · p90 15 min')).toBeTruthy()
    expect(tiles.getByText('1.2x usual (30-day)')).toBeTruthy()
    expect(tiles.getByText('3 h ago')).toBeTruthy()
  })

  it('says "too few" and "no completed run", never a zero, where there is nothing to judge', async () => {
    serve(ok(STATUS_EMPTY))
    render(<PerformanceTab />)
    const tiles = within(await screen.findByRole('list', { name: 'Is work getting done' }))
    expect(tiles.getByText('Too few runs to judge (3)')).toBeTruthy()
    expect(tiles.getByText('Too few runs (n = 3)')).toBeTruthy()
    expect(tiles.getByText('No completed run on record')).toBeTruthy()
    expect(tiles.queryByText(/%/)).toBeNull()
    expect(screen.getByText('No assessments are running.')).toBeTruthy()
  })

  it('lists running and queued assessments with unknowns as words', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    const table = within(await screen.findByRole('table', { name: 'Running and queued assessments' }))
    expect(table.getByText('Skin project')).toBeTruthy()
    expect(table.getByText('Queued')).toBeTruthy()
    expect(table.getByText('cost unknown')).toBeTruthy()
    expect(table.queryByText('Progress')).toBeNull()
  })
})

describe('what is it costing', () => {
  it('shows today with the usual day, and the metering loss since restart', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    expect(await screen.findByText('$1.50 est.')).toBeTruthy()
    expect(screen.getByText('usual day $2.00')).toBeTruthy()
    expect(screen.getByText(/Metering lost data since restart \d\d:\d\d: 1 runs not recorded, 3 calls unattributed\./)).toBeTruthy()
    expect(screen.getByText(/price table of 2026-11-01\. Billing not available/)).toBeTruthy()
  })

  it('says "at least" when some tokens have no price, and "cost unknown" when none do', async () => {
    serve(ok({ ...STATUS_FULL, spend: { today_usd: 0.5, today_unpriced_tokens: 20, usual_day_usd: null } }))
    const { unmount } = render(<PerformanceTab />)
    expect(await screen.findByText('at least $0.50 est.')).toBeTruthy()
    expect(screen.getByText('20 tokens on unpriced models')).toBeTruthy()
    unmount()
    serve(ok({ ...STATUS_FULL, spend: { today_usd: null, today_unpriced_tokens: 20, usual_day_usd: null } }))
    render(<PerformanceTab />)
    expect((await screen.findAllByText('cost unknown')).length).toBeGreaterThan(0)
  })

  it('says "Nothing metered today" rather than $0.00, and shows no metering line when nothing was lost', async () => {
    serve(ok(STATUS_EMPTY))
    render(<PerformanceTab />)
    expect(await screen.findByText('Nothing metered today')).toBeTruthy()
    expect(within(screen.getByRole('list', { name: 'Spend' })).queryByText(/\$/)).toBeNull()
    expect(screen.queryByText(/Metering lost data/)).toBeNull()
  })

  it('warns when the price table is old', async () => {
    serve(ok({ ...STATUS_FULL, price_table: { as_of: '2026-01-01', stale: true } }))
    render(<PerformanceTab />)
    expect(await screen.findByText(/The price table is old/)).toBeTruthy()
  })
})

describe('this period', () => {
  it('asks for the status on open and the period only on its own tab, with a timeout and an abort signal', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await screen.findByText('1 problem, 1 warning')
    expect(get).toHaveBeenCalledWith('/api/admin/performance',
      expect.objectContaining({ params: { part: 'status' }, timeout: 10000, signal: expect.any(AbortSignal) }))
    expect(calls('period')).toHaveLength(0)
    await openPerformance()
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/admin/performance',
      expect.objectContaining({ params: { part: 'period', range: '7d' }, signal: expect.any(AbortSignal) })))
  })

  it('shows outcomes per kind, with "n < 5" and no judgement under 5 runs', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await openPerformance()
    const table = within(await screen.findByRole('table', { name: 'Outcomes per kind' }))
    const rows = table.getAllByRole('row')
    const cells = (r: HTMLElement) => Array.from(r.children).map((c) => c.textContent)
    expect(cells(rows[1])).toEqual(['KER assessment', '6', '1', '0', '0', '85.7%', '10 min'])
    expect(cells(rows[2])).toEqual(['AOP derivation', '1', '1', '1', '0', 'n < 5', '2 min'])
  })

  it('says what the full-text line counts, and "too few" under 10 papers', async () => {
    serve(ok(STATUS_FULL), (r) => Promise.resolve({ data: periodFor(r) }))
    const { unmount } = render(<PerformanceTab />)
    await openPerformance()
    expect(await screen.findByText(/Europe PMC 80, NCBI PMC 15, other 0, failed 5 \(95% retrieved, KER assessments in this period\)/)).toBeTruthy()
    unmount()
    serve(ok(STATUS_FULL), () => Promise.resolve({ data: { ...PERIOD, fulltext: { europepmc: 3, pmc: 0, other: 0, failed: 1, success_rate: null } } }))
    render(<PerformanceTab />)
    await openPerformance()
    expect(await screen.findByText(/failed 1 \(too few to judge, under 10 papers\)/)).toBeTruthy()
  })

  it('shows stage, model and costliest tables with their captions and unknowns', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await openPerformance()
    const stage = within(await screen.findByRole('table', { name: 'Time by stage' }))
    const cells = (r: HTMLElement) => Array.from(r.children).map((c) => c.textContent)
    const rows = stage.getAllByRole('row')
    expect(cells(rows[1])).toEqual(['Reading papers', '3', '-', '-', '-'])
    expect(rows[2].textContent).toContain('12, indicative')
    expect(screen.getByText(/Stages run in parallel/)).toBeTruthy()
    expect(screen.getByText(/2 runs had no stage timing\./)).toBeTruthy()
    const model = within(screen.getByRole('table', { name: 'Calls, tokens and cost by model' }))
    expect(model.getByText('10%')).toBeTruthy()
    expect(model.queryByText('Cache read')).toBeNull()
    const costly = within(screen.getByRole('table', { name: 'Costliest runs' }))
    expect(costly.getByText('cost unknown')).toBeTruthy()
    expect(screen.getByText('Top 2 of 9 runs: $3.50 of $3.50.')).toBeTruthy()
  })

  it('says so when the period is empty', async () => {
    serve(ok(STATUS_EMPTY), () => Promise.resolve({ data: PERIOD_EMPTY }))
    render(<PerformanceTab />)
    await openPerformance()
    expect((await screen.findAllByText('No runs in this period.')).length).toBeGreaterThan(0)
    expect(screen.getByText('7d: nothing priced.'.replace('7d', 'Last 7 days'))).toBeTruthy()
  })

  it('offers each chart as a table of the same rows', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await openPerformance()
    const user = userEvent.setup()
    await screen.findByText('Finished runs per day')
    await user.click(screen.getAllByRole('button', { name: 'View as table' })[0])
    expect(screen.getByRole('table', { name: 'Finished runs per day (table)' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'View as chart' })).toBeTruthy()
  })

  it('leaves a day with fewer than 5 assessments out of the run-time chart', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await openPerformance()
    expect(await screen.findByRole('img', { name: /2026-12-16: median 10 min, p90 15 min, 6 assessments/ })).toBeTruthy()
    expect(screen.queryByRole('img', { name: /2026-12-18: median/ })).toBeNull()
  })
})

describe('the Period select', () => {
  it('dims the old figures under "Loading ..." until the new period arrives, and never relabels the old ones', async () => {
    const slow = defer<unknown>()
    serve(ok(STATUS_FULL), (r) => (r === '30d' ? slow.promise : Promise.resolve({ data: periodFor(r) })))
    render(<PerformanceTab />)
    await openPerformance()
    expect(await screen.findByText(/Last 7 days: at least \$3\.50 est\./)).toBeTruthy()
    const user = userEvent.setup()
    await user.selectOptions(screen.getByLabelText('Period'), '30d')
    expect(await screen.findByText('Loading Last 30 days.')).toBeTruthy()
    const dimmed = document.querySelector('[aria-busy="true"]') as HTMLElement
    expect(dimmed.style.opacity).toBe('0.5')
    expect(screen.queryByText(/Last 30 days: /)).toBeNull()
    await act(async () => { slow.resolve({ data: periodFor('30d') }) })
    expect(await screen.findByText(/Last 30 days: \$9\.00 est\./)).toBeTruthy()
    expect(screen.queryByText(/Last 7 days: /)).toBeNull()
    expect(screen.queryByText('Loading Last 30 days.')).toBeNull()
    expect(document.querySelector('[aria-busy="true"]')).toBeNull()
  })

  it('ignores an older, slower answer that arrives after a newer one, and aborts it', async () => {
    const slow7 = defer<unknown>()
    serve(ok(STATUS_FULL), (r) => (r === '7d' ? slow7.promise : Promise.resolve({ data: periodFor(r) })))
    render(<PerformanceTab />)
    await openPerformance()
    const user = userEvent.setup()
    await user.selectOptions(screen.getByLabelText('Period'), '30d')
    expect(await screen.findByText(/Last 30 days: \$9\.00 est\./)).toBeTruthy()
    const first = calls('period').find((c) => (c[1] as Cfg).params.range === '7d')?.[1] as Cfg
    expect(first.signal.aborted).toBe(true)
    await act(async () => { slow7.resolve({ data: periodFor('7d') }) })
    expect(screen.getByText(/Last 30 days: \$9\.00 est\./)).toBeTruthy()
    expect(screen.queryByText(/Last 7 days: /)).toBeNull()
  })

  it('aborts the request in flight when the page is left, and when its tab is left', async () => {
    const never = new Promise<unknown>(() => undefined)
    serve(() => never, () => never)
    const { unmount } = render(<PerformanceTab />)
    await waitFor(() => expect(get).toHaveBeenCalledTimes(1))
    await openPerformance()
    await waitFor(() => expect(get).toHaveBeenCalledTimes(2))
    expect((get.mock.calls[0][1] as Cfg).signal.aborted).toBe(true)
    unmount()
    for (const c of get.mock.calls) expect((c[1] as Cfg).signal.aborted).toBe(true)
  })
})

describe('Refresh', () => {
  it('is disabled and says "Refreshing." while a load is under way, then re-enables', async () => {
    const slow = defer<unknown>()
    serve(() => slow.promise)
    render(<PerformanceTab />)
    const btn = await screen.findByRole('button', { name: 'Refreshing.' })
    expect((btn as HTMLButtonElement).disabled).toBe(true)
    await act(async () => { slow.resolve({ data: STATUS_FULL }) })
    const idle = await screen.findByRole('button', { name: 'Refresh now' })
    expect((idle as HTMLButtonElement).disabled).toBe(false)
  })

  it('loads the open part again, and shows when the data is from in UTC', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    expect(await screen.findByText('Data as of 10:00 UTC.')).toBeTruthy()
    const user = userEvent.setup()
    const before = get.mock.calls.length
    await user.click(await screen.findByRole('button', { name: 'Refresh now' }))
    await waitFor(() => expect(get.mock.calls.length).toBe(before + 1))
    expect(calls('period')).toHaveLength(0)
  })

  it('on the Performance tab, reloads the period only', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await openPerformance()
    expect(await screen.findByText('Days are UTC.')).toBeTruthy()
    await screen.findByText('Finished runs per day')
    const user = userEvent.setup()
    const status = calls('status').length
    await user.click(screen.getByRole('button', { name: 'Refresh now' }))
    await waitFor(() => expect(calls('period')).toHaveLength(2))
    expect(calls('status')).toHaveLength(status)
  })
})

describe('errors', () => {
  it('shows the message and "Retrying." for a network failure and a 5xx', async () => {
    serve(fail(), ok(PERIOD))
    const { unmount } = render(<PerformanceTab />)
    expect((await screen.findByRole('alert')).textContent).toBe('network down Retrying.')
    unmount()
    serve(fail(503, 'Service unavailable.'), ok(PERIOD))
    render(<PerformanceTab />)
    expect((await screen.findByRole('alert')).textContent).toBe('Service unavailable. Retrying.')
  })

  it('says a 403 plainly, without "Retrying."', async () => {
    serve(fail(403, 'Administrators only.'), ok(PERIOD))
    render(<PerformanceTab />)
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toBe('Administrators only.')
  })

  it('keeps the last good figures under the alert when a later load fails', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await screen.findByText('Skin project')
    serve(fail(500, 'Boom.'))
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Refresh now' }))
    expect((await screen.findByRole('alert')).textContent).toBe('Boom. Retrying.')
    expect(screen.getByText('Skin project')).toBeTruthy()
  })

  it('shows a failed period on its own tab, and the status is unaffected', async () => {
    serve(ok(STATUS_FULL), () => Promise.reject({ response: { status: 500, data: { detail: 'Period failed.' } } }))
    render(<PerformanceTab />)
    expect(await screen.findByText('1 problem, 1 warning')).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
    await openPerformance()
    expect((await screen.findByRole('alert')).textContent).toBe('Period failed.')
  })
})

describe('polling', () => {
  afterEach(() => {
    vi.useRealTimers()
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' })
  })
  const settle = () => act(async () => { await vi.advanceTimersByTimeAsync(0) })
  const tick = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms) })

  it('repeats the status every 15 s and never the period', async () => {
    vi.useFakeTimers()
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await settle()
    expect(calls('status')).toHaveLength(1)
    expect(calls('period')).toHaveLength(0)
    await tick(15000)
    expect(calls('status')).toHaveLength(2)
    await tick(15000)
    expect(calls('status')).toHaveLength(3)
    expect(calls('period')).toHaveLength(0)
  })

  it('stops polling the status once another tab is open', async () => {
    vi.useFakeTimers()
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await settle()
    act(() => { window.location.hash = '#/console/performance/usage' })
    await settle()
    await tick(60000)
    expect(calls('status')).toHaveLength(1)
  })

  it('stops while the tab is hidden', async () => {
    vi.useFakeTimers()
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await settle()
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' })
    await act(async () => { document.dispatchEvent(new Event('visibilitychange')) })
    await tick(60000)
    expect(calls('status')).toHaveLength(1)
  })

  it('skips a tick while the last status request is still in flight', async () => {
    vi.useFakeTimers()
    serve(() => new Promise(() => undefined))
    render(<PerformanceTab />)
    await settle()
    await tick(45000)
    expect(calls('status')).toHaveLength(1)
  })

  it('stops polling after a 403', async () => {
    vi.useFakeTimers()
    serve(fail(403, 'Administrators only.'))
    render(<PerformanceTab />)
    await settle()
    await tick(60000)
    expect(calls('status')).toHaveLength(1)
  })
})

describe('privacy', () => {
  it('never renders an email address, even one the server sent in an extra field', async () => {
    serve(ok(STATUS_FULL))
    render(<PerformanceTab />)
    await screen.findByText('Anna')
    expect(document.body.textContent).not.toMatch(/@example|anna@/)
    expect(screen.queryByText('Signed-in users')).toBeNull()
  })
})

describe('in the console', () => {
  const ADMIN: User = { id: 'me', name: 'Root', email: 'root@example.test', affiliation: '', role: 'admin', must_change_password: false }
  const session = (user: User): SessionState => ({
    loading: false, authEnabled: true, user, projects: [], activeProject: null, rights: 'full', signedIn: true,
    matrix: null, may: () => true, isAdmin: user.role === 'admin', setProject: () => undefined,
    refresh: async () => undefined, signOut: async () => undefined,
  })
  beforeEach(() => {
    window.location.hash = ''
    get.mockImplementation((url: string, cfg?: Cfg) => Promise.resolve({
      data: url === '/api/admin/performance' ? (cfg?.params.part === 'status' ? STATUS_EMPTY : PERIOD_EMPTY)
        : url === '/api/admin/overview' ? { users: [], projects: [], evaluations: [] }
        : url === '/api/projects' ? { projects: [] } : url === '/api/evaluations' ? [] : {} }))
  })
  const nav = () => within(screen.getByRole('navigation', { name: 'Console sections' }))

  it('shows the tab to an administrator only, and opens it', async () => {
    const { unmount } = render(<Console session={session(ADMIN)} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    const user = userEvent.setup()
    await user.click(nav().getByRole('link', { name: 'Platform health' }))
    expect(nav().getByRole('link', { name: 'Platform health' }).getAttribute('aria-current')).toBe('page')
    expect(await screen.findByRole('heading', { name: 'Platform health' })).toBeTruthy()
    unmount()
    render(<Console session={session({ ...ADMIN, id: 'u', role: 'user' })} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    expect(nav().queryByRole('link', { name: 'Platform health' })).toBeNull()
  })
})
