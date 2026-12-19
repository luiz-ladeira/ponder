import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within, waitFor } from '@testing-library/react'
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

const money = { input_tokens: 1000, output_tokens: 500, cache_read_tokens: 10, cache_write_tokens: 20, total_tokens: 1530 }
const FULL = {
  generated_at: '2026-12-18T10:00:00Z', range: '7d',
  sources: {
    checked_at: '2026-12-18T10:00:00Z',
    europe_pmc: { search: 'up', fulltext: 'degraded', detail: 'Full text is slow' },
    ncbi_pmc: { fulltext: 'disabled', detail: 'Fallback is off' },
    fallback_enabled: false, assessment_possible: true, message: '',
  },
  users: { signed_in_now: 2, rows: [{ display_name: 'Anna', role: 'user', signed_in_since: '2026-12-18T08:00:00Z', last_active: '2026-12-18T09:55:00Z' }] },
  running: { running: 1, queued: 1, rows: [
    { job_id: 'j1', kind: 'ker', label: 'KER 2002', project_name: 'Skin project', run_by: 'Anna', status: 'running',
      stage: 'Reading papers', progress_done: 4, progress_total: 9, running_for_s: 300, queue_wait_s: 12,
      tokens_input: 1000, tokens_output: 500, est_usd: 0.04, model: 'claude-haiku-4-5' },
    { job_id: 'j2', kind: 'ker', label: 'KER 9', project_name: null, run_by: null, status: 'queued', stage: null,
      progress_done: null, progress_total: null, running_for_s: 0, queue_wait_s: null,
      tokens_input: 0, tokens_output: 0, est_usd: null, model: null }] },
  kpis: { runs: 12, failed: 2, error_rate: 0.1667, tokens_total: 2_400_000, est_usd: 3.5, median_duration_s: 600,
          median_papers_per_ker: 8,
          previous: { runs: 10, tokens_total: 3_000_000, est_usd: 0, median_duration_s: null, error_rate: 0.1 } },
  time: {
    by_stage: [{ stage: 'Reading papers', runs: 3, mean_s: 100, p50_s: 90, p90_s: 150, max_s: 160 },
               { stage: 'Synthesis', runs: 12, mean_s: 50, p50_s: 45, p90_s: 80, max_s: 90 }],
    by_ker: [{ ker_id: '2002', runs: 25, mean_s: 70, p50_s: 60, p90_s: 120, max_s: 200 }],
    run_durations_s: [300, 600, 900],
  },
  cost: {
    by_model: [{ model: 'claude-haiku-4-5', ...money, est_usd: 3.5 }],
    by_day: [{ day: '2026-12-16', ...money, est_usd: 1, model_breakdown: [
      { model: 'claude-haiku-4-5', input_tokens: 1000, output_tokens: 500, est_usd: 1 }] },
      { day: '2026-12-18', ...money, est_usd: 2.5, model_breakdown: [
      { model: 'claude-haiku-4-5', input_tokens: 800, output_tokens: 400, est_usd: 2 },
      { model: 'claude-sonnet-4-5', input_tokens: 200, output_tokens: 100, est_usd: null }] }],
    by_run: [{ run_id: 'r1', kind: 'ker', label: 'KER 2002', model: 'claude-haiku-4-5', started_at: '2026-12-18T09:00:00Z',
               duration_s: 300, status: 'done', papers_read: 8, calls: 5, retries: 0, errors: 0, ...money, est_usd: 0.75 }],
  },
  sources_usage: { rows: [{ source: 'europepmc', fulltexts: 80, share: 0.8, failures: 1 },
                          { source: 'pmc', fulltexts: 20, share: 0.2, failures: 0 }] },
  attention: [{ severity: 'critical', code: 'epmc', label: 'Europe PMC full text is slow', link: '#/console/settings' },
              { severity: 'warning', code: 'q', label: 'Two assessments are queued', link: null }],
  price_table: { as_of: '2026-11-01', models: {}, note: 'List prices, not billing.' },
  unattributed: { calls: 3 }, limiter: {},
}

const EMPTY = {
  generated_at: '2026-12-18T10:00:00Z', range: '7d', sources: null,
  users: { signed_in_now: 0, rows: [] }, running: { running: 0, queued: 0, rows: [] },
  kpis: { runs: 0, failed: 0, error_rate: null, tokens_total: 0, est_usd: null, median_duration_s: null,
          median_papers_per_ker: null, previous: { runs: 0, tokens_total: 0, est_usd: null, median_duration_s: null, error_rate: null } },
  time: { by_stage: [], by_ker: [], run_durations_s: [] }, cost: { by_model: [], by_day: [], by_run: [] },
  sources_usage: { rows: [] }, attention: [], price_table: { as_of: null, models: {}, note: '' },
  unattributed: { calls: 0 }, limiter: {},
}

beforeEach(() => { get.mockReset() })

describe('with a full payload', () => {
  beforeEach(() => { get.mockResolvedValue({ data: FULL }) })

  it('asks for the range, with a timeout, and shows when it was updated', async () => {
    render(<PerformanceTab />)
    expect(await screen.findByText(/^Updated \d\d:\d\d:\d\d/)).toBeTruthy()
    expect(get).toHaveBeenCalledWith('/api/admin/performance', { params: { range: '7d' }, timeout: 10000 })
    const user = userEvent.setup()
    await user.selectOptions(screen.getByLabelText('Period'), '30d')
    await waitFor(() => expect(get).toHaveBeenLastCalledWith('/api/admin/performance', { params: { range: '30d' }, timeout: 10000 }))
  })

  it('gives each source a word as well as a mark', async () => {
    render(<PerformanceTab />)
    const tiles = within(await screen.findByRole('list', { name: 'Paper sources' }))
    expect(tiles.getByText('Slow')).toBeTruthy()
    expect(tiles.getByText('Disabled')).toBeTruthy()
    expect(tiles.getByText('Up')).toBeTruthy()
    expect(tiles.getByText('Fallback is off')).toBeTruthy()
  })

  it('shows the key figures, deltas where they exist, and the estimate footnote', async () => {
    render(<PerformanceTab />)
    const kpis = within(await screen.findByRole('list', { name: 'Key figures' }))
    expect(kpis.getByText('+20% vs previous')).toBeTruthy()
    expect(kpis.getByText('-20% vs previous')).toBeTruthy()
    expect(kpis.getByText('$3.50 est.')).toBeTruthy()
    expect(kpis.getByText('16.7% error rate')).toBeTruthy()
    expect(kpis.getByText('n = 12, indicative')).toBeTruthy()
    expect(screen.getByText(/price table of 2026-11-01\. Billing not available/)).toBeTruthy()
    // previous cost is zero and previous median is null: no delta for either.
    expect(kpis.getAllByText(/vs previous/)).toHaveLength(3)
  })

  it('lists what needs attention in words, with the count alone in the live region', async () => {
    render(<PerformanceTab />)
    expect(await screen.findByText(/Europe PMC full text is slow/)).toBeTruthy()
    expect(screen.getByText('Critical')).toBeTruthy()
    expect(screen.getByText('Warning')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Open' }).getAttribute('href')).toBe('#/console/settings')
    const live = document.querySelector('[aria-live="polite"]') as HTMLElement
    expect(live.textContent).toBe('2 items need attention')
  })

  it('shows running assessments with progress and unknowns', async () => {
    render(<PerformanceTab />)
    const table = within(await screen.findByRole('table', { name: 'Running and queued assessments' }))
    expect(table.getByText('4 of 9')).toBeTruthy()
    expect(table.getByText('Skin project')).toBeTruthy()
    expect(table.getByText('Queued')).toBeTruthy()
    expect(table.getByText('cost unknown')).toBeTruthy()
  })

  it('hides p90 for a stage with under 5 runs, and marks 5 to 19 indicative', async () => {
    render(<PerformanceTab />)
    const table = within(await screen.findByRole('table', { name: 'Time by stage' }))
    const rows = table.getAllByRole('row')
    const cells = (r: HTMLElement) => Array.from(r.children).map((c) => c.textContent)
    expect(cells(rows[1])).toEqual(['Reading papers', '3', '2 min', '2 min', '-', '3 min'])
    expect(rows[2].textContent).toContain('12, indicative')
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'By KER' }))
    expect(screen.getByRole('table', { name: 'Time by KER' })).toBeTruthy()
  })

  it('switches the cost table between model, day and run', async () => {
    render(<PerformanceTab />)
    const user = userEvent.setup()
    expect(await screen.findByRole('table', { name: 'Tokens and estimated cost by model' })).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Day' }))
    expect(screen.getByRole('table', { name: 'Tokens and estimated cost by day' })).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Run' }))
    expect(screen.getByRole('table', { name: 'Tokens and estimated cost by run' })).toBeTruthy()
    expect(screen.getByText('3 model calls could not be attributed to a run.')).toBeTruthy()
  })

  it('draws marks that are focusable, labelled, and show a tooltip that Escape closes', async () => {
    render(<PerformanceTab />)
    const user = userEvent.setup()
    const mark = await screen.findByRole('img', { name: /2026-12-18, haiku-4-5: 1,200 tokens/ })
    expect(mark.getAttribute('tabindex')).toBe('0')
    mark.focus()
    const tip = await screen.findByRole('tooltip')
    expect(tip.textContent).toBe(mark.getAttribute('aria-label'))
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('tooltip')).toBeNull()
    // the empty day between the two is a column with no bar.
    expect(screen.getByRole('img', { name: '2026-12-17: no runs' })).toBeTruthy()
  })

  it('offers each chart as a table of the same rows', async () => {
    render(<PerformanceTab />)
    const user = userEvent.setup()
    await screen.findByText('Tokens per day, by model')
    await user.click(screen.getAllByRole('button', { name: 'View as table' })[0])
    expect(screen.getByRole('table', { name: 'Tokens per day, by model (table)' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'View as chart' })).toBeTruthy()
  })

  it('never shows an email address', async () => {
    render(<PerformanceTab />)
    await screen.findAllByText('Anna')
    expect(document.body.textContent).not.toMatch(/@/)
  })
})

describe('with nothing in it', () => {
  it('says so, section by section, and has no attention list', async () => {
    get.mockResolvedValue({ data: EMPTY })
    render(<PerformanceTab />)
    expect(await screen.findByText('No assessments are running.')).toBeTruthy()
    expect(screen.getAllByText('No runs in this period').length).toBeGreaterThan(0)
    expect(screen.getByText('Nobody is signed in.')).toBeTruthy()
    expect(screen.queryByText('Needs attention')).toBeNull()
    expect(screen.getAllByText('Unknown')).toHaveLength(3)
    expect(screen.getByText('cost unknown')).toBeTruthy()
  })

  it('copes with an answer that is missing every part', async () => {
    get.mockResolvedValue({ data: {} })
    render(<PerformanceTab />)
    expect(await screen.findByText('No assessments are running.')).toBeTruthy()
  })
})

describe('when the call fails', () => {
  it('says so when nothing was ever loaded', async () => {
    get.mockRejectedValue(new Error('down'))
    render(<PerformanceTab />)
    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(screen.queryByText('Running assessments')).toBeNull()
  })

  it('keeps the last good figures under the banner and says since when', async () => {
    get.mockResolvedValueOnce({ data: FULL })
    render(<PerformanceTab />)
    await screen.findByText('Skin project')
    get.mockRejectedValue(new Error('down'))
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Refresh now' }))
    expect((await screen.findByRole('alert')).textContent).toBe('Could not load. Retrying.')
    expect(screen.getByText('Skin project')).toBeTruthy()
    expect(screen.getByText(/stale since \d\d:\d\d/)).toBeTruthy()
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
    get.mockImplementation((url: string) => Promise.resolve({
      data: url === '/api/admin/performance' ? EMPTY
        : url === '/api/admin/overview' ? { users: [], projects: [], evaluations: [] }
        : url === '/api/projects' ? { projects: [] } : url === '/api/evaluations' ? [] : {} }))
  })
  const nav = () => within(screen.getByRole('navigation', { name: 'Console sections' }))

  it('shows the tab to an administrator only, and opens it', async () => {
    const { unmount } = render(<Console session={session(ADMIN)} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    const user = userEvent.setup()
    await user.click(nav().getByRole('button', { name: 'Platform health' }))
    expect(nav().getByRole('button', { name: 'Platform health' }).getAttribute('aria-current')).toBe('page')
    expect(await screen.findByRole('heading', { name: 'Platform health' })).toBeTruthy()
    unmount()
    render(<Console session={session({ ...ADMIN, id: 'u', role: 'user' })} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    expect(nav().queryByRole('button', { name: 'Platform health' })).toBeNull()
  })
})
