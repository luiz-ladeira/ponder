import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => ({ default: { get: vi.fn(), post: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } } }))

import axios from 'axios'
import IndicatorsPanel from '../IndicatorsPanel'
import MaintenancePanel from '../MaintenancePanel'
import UsagePanel from '../UsagePanel'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>
const answer = (data: unknown) => get.mockImplementation(() => Promise.resolve({ data }))
beforeEach(() => { get.mockReset(); post.mockReset() })

const GEN = '2026-12-18T10:00:00Z'
const counts = { entities: 0, versions: 0, added_30d: 0, reference: null }
const INDICATORS = {
  generated_at: GEN,
  assessments: {
    ker: { ...counts, entities: 4, versions: 6, added_30d: 2, reference: 1200 },
    ke: { ...counts, incomplete: 3 }, aop: counts, authored: null, reference_release: null,
  },
  evidence: { banked: 10, validated: 4, unvalidated: 4, unresolved: 1, rejected: 2, decided: 6,
              rejection_pct: 33.333, merge_queue: 0, merge_oldest_at: null },
  methods: { total: 7, approved: 3, draft: 3, rejected: 1, added_30d: 2 },
  exports: null,
}
const USAGE = {
  generated_at: GEN,
  accounts: { approved: 12, admins: 2, pending: 0, oldest_pending_at: null, signups_30d: 3 },
  signed_in: { users: 5, session_days: 14 }, ran: { d7: 2, d30: 4 }, voters_30d: 3,
  votes_30d: { cast: 9, accepted: 7, rejected: 2 },
  projects: { total: 6, new_30d: 1, join_requests_pending: 0, oldest_request_at: null },
  metered_since: '2026-11-30T08:00:00Z',
  weekly_users: [{ week: '2026-12-07', users: 2 }, { week: '2026-12-14', users: 0 }],
}
const MAINT = {
  generated_at: GEN,
  backup: { last: null, count: 0, level: 'bad', warn_days: 7, bad_days: 30 },
  database: null, snapshot: null, price_table: { as_of: '2026-11-01', stale: false },
}

describe('IndicatorsPanel', () => {
  it('says unknown, Not measured yet and No decisions yet instead of zero', async () => {
    answer({ ...INDICATORS, evidence: { ...INDICATORS.evidence, decided: 0, rejection_pct: null } })
    render(<IndicatorsPanel />)
    const table = within(await screen.findByRole('table', { name: 'Assessments by kind' }))
    expect(table.getAllByText('unknown')).toHaveLength(2)          // KE and AOP have no AOP-Wiki total
    expect(table.getByText('1,200')).toBeTruthy()
    expect(table.getByText('3 incomplete')).toBeTruthy()
    expect(screen.getByText('Not measured yet')).toBeTruthy()
    expect(screen.getByText('No decisions yet')).toBeTruthy()
    expect(screen.getByText('of which 1 split votes (unresolved)')).toBeTruthy()
    expect(screen.getByText('Data as of 10:00 UTC.')).toBeTruthy()
  })

  it('shows a rejection percentage with its basis, and the exports block when counted', async () => {
    answer({ ...INDICATORS, exports: { counting_since: '2026-12-01T00:00:00Z', total: 0, last_30d: 0,
                                        by_format: [{ format: 'KER zip', downloads: 3 }] } })
    render(<IndicatorsPanel />)
    expect(await screen.findByText('33.3%')).toBeTruthy()
    expect(screen.getByText('2 of 6 decided')).toBeTruthy()
    const ex = within(screen.getByRole('list', { name: 'Exports' }))
    expect(ex.getByText('2026-12-01')).toBeTruthy()
    expect(ex.getAllByText('0')).toHaveLength(2)                    // a measured zero is a zero
    expect(screen.getByRole('table', { name: 'Downloads by format' })).toBeTruthy()
  })

  it('shows the methods by curation state, with a measured zero as a zero', async () => {
    answer(INDICATORS)
    const { unmount } = render(<IndicatorsPanel />)
    const m = within(await screen.findByRole('list', { name: 'Methods' }))
    expect(m.getByText('Awaiting curation')).toBeTruthy()
    expect(m.getByText('7')).toBeTruthy()
    expect(m.getByText('Approved').parentElement?.textContent).toContain('3')
    unmount()
    answer({ ...INDICATORS, methods: { total: 0, approved: 0, draft: 0, rejected: 0, added_30d: 0 } })
    render(<IndicatorsPanel />)
    expect(within(await screen.findByRole('list', { name: 'Methods' })).getAllByText('0')).toHaveLength(5)
  })

  it('says Not measured yet for methods when the server could not count them', async () => {
    answer({ ...INDICATORS, methods: null })
    render(<IndicatorsPanel />)
    await screen.findByRole('table', { name: 'Assessments by kind' })
    expect(screen.queryByRole('list', { name: 'Methods' })).toBeNull()
    expect(screen.getAllByText('Not measured yet')).toHaveLength(2)   // methods and exports
  })

  it('shows an alert for an answer it cannot read', async () => {
    answer({ nothing: true })
    render(<IndicatorsPanel />)
    expect((await screen.findByRole('alert')).textContent).toBe('The answer could not be read.')
  })

  it('reloads on Refresh', async () => {
    answer(INDICATORS)
    render(<IndicatorsPanel />)
    await screen.findByRole('table', { name: 'Assessments by kind' })
    await userEvent.click(screen.getByRole('button', { name: 'Refresh now' }))
    expect(get).toHaveBeenCalledTimes(2)
  })
})

describe('UsagePanel', () => {
  it('builds the session label from session_days and captions the chart with the metering date', async () => {
    answer(USAGE)
    render(<UsagePanel />)
    expect(await screen.findByText('Signed in within the last 14 days')).toBeTruthy()
    expect(screen.getByText('2 in 7 d, 4 in 30 d')).toBeTruthy()
    expect(screen.getByText(/Metered since 2026-11-30\./)).toBeTruthy()
    expect(screen.getByText('Votes in 30 d: 9 cast (7 accept, 2 reject) by 3 voters.')).toBeTruthy()
  })

  it('has one tab stop per week in the chart, and a measured zero week is still reachable', async () => {
    answer(USAGE)
    render(<UsagePanel />)
    expect(await screen.findByRole('img', { name: 'Week of 2026-12-07: 2 users' })).toBeTruthy()
    expect(screen.getByRole('img', { name: 'Week of 2026-12-14: 0 users' })).toBeTruthy()
    expect(document.querySelectorAll('svg [tabindex="0"]')).toHaveLength(2)
  })

  it('says "No runs metered yet" when there are no weeks', async () => {
    answer({ ...USAGE, metered_since: null, weekly_users: [] })
    render(<UsagePanel />)
    expect(await screen.findByText('No runs metered yet')).toBeTruthy()
  })
})

describe('MaintenancePanel', () => {
  it('says "No backup on record" and states that there is no schedule, never a date', async () => {
    answer(MAINT)
    render(<MaintenancePanel />)
    expect(await screen.findByText('No backup on record')).toBeTruthy()
    expect(screen.getByText('No schedule configured. Backups are taken manually.')).toBeTruthy()
    expect(screen.getByText('in-memory database')).toBeTruthy()
    expect(screen.getByText('No snapshot registered')).toBeTruthy()
  })

  it('shows the last backup with its age, time, label, size and file count', async () => {
    answer({ ...MAINT, backup: { last: { at: '2026-12-17T10:00:00Z', age_s: 86400, label: 'manual', size_bytes: 2500000, files: 3 },
                                 count: 2, level: 'ok', warn_days: 7, bad_days: 30 },
             database: { files: [{ role: 'assessments', size_bytes: 1000000 }, { role: 'wal', size_bytes: 0 }], total_bytes: 1000000 } })
    render(<MaintenancePanel />)
    expect(await screen.findByText('1 d ago (2026-12-17 10:00 UTC, manual, 2.5 MB, 3 files)')).toBeTruthy()
    expect(within(screen.getByRole('table', { name: 'Database files' })).getByText('0 B')).toBeTruthy()
  })

  it('writes the price table date as plain text, with no status mark, even when it is old', async () => {
    answer(MAINT)
    const { unmount } = render(<MaintenancePanel />)
    const cell = await screen.findByText('as of 2026-11-01')
    expect(cell.tagName).toBe('TD')                                 // text in the cell itself, not a badge
    expect(cell.querySelector('svg')).toBeNull()
    unmount()
    answer({ ...MAINT, price_table: { as_of: '2026-01-01', stale: true } })
    render(<MaintenancePanel />)
    const old = await screen.findByText('as of 2026-01-01, old: estimates may be off')
    expect(old.tagName).toBe('TD')
    expect(old.querySelector('svg')).toBeNull()
  })

  const WITH = (over: object = {}) => ({
    ...MAINT,
    backup: { last: null, count: 1, level: 'ok', warn_days: 7, bad_days: 30, retention_days: 90, last_attempt: null,
              items: [{ name: 'backup-1', created_at: '2026-12-20T10:00:00Z', label: 'manual', size_bytes: 2500000, files: 4, kek_id: 'k1',
                        download_count: 2, last_downloaded_at: '2026-12-21T09:00:00Z', last_downloaded_by: { id: 'u1', name: null } }],
              history: [{ at: '2026-12-20T10:00:00Z', event: 'backup', actor: { id: 'u1', name: 'Ana' }, backup: 'backup-1', detail: null }],
              ...over },
  })

  it('lists backups and history, shows retention, a deleted downloader by words', async () => {
    answer(WITH())
    render(<MaintenancePanel />)
    expect(await screen.findByText('90 days')).toBeTruthy()
    expect(screen.getByText('2026-12-21 09:00 UTC by a deleted user')).toBeTruthy()
    expect(within(screen.getByRole('table', { name: 'Backup history' })).getByText('Ana')).toBeTruthy()
  })

  it('backs up after a confirmation, reports the result and reloads', async () => {
    answer(WITH())
    post.mockResolvedValue({ data: { ok: true, directory: 'backup-2', size_bytes: 1000000, pruned: ['old'] } })
    render(<MaintenancePanel />)
    await userEvent.click(await screen.findByRole('button', { name: 'Back up now' }))
    expect(post).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Yes, back up' }))
    expect(await screen.findByText('Backup backup-2 done, 1.0 MB. 1 old backup removed.')).toBeTruthy()
    expect(post).toHaveBeenCalledWith('/api/admin/backup', {}, expect.anything())
    expect(get.mock.calls.length).toBeGreaterThan(1)
  })

  it('says plainly when another backup is running', async () => {
    answer(WITH())
    post.mockRejectedValue({ response: { status: 409, data: { detail: 'busy' } } })
    render(<MaintenancePanel />)
    await userEvent.click(await screen.findByRole('button', { name: 'Back up now' }))
    await userEvent.click(screen.getByRole('button', { name: 'Yes, back up' }))
    expect((await screen.findByText(/Another backup is already running/)).textContent).toContain('busy')
  })

  it('shows an alert at the top when the last attempt failed', async () => {
    answer(WITH({ last_attempt: { at: '2026-12-22T01:00:00Z', ok: false, error: 'disk full', trigger: 'manual', actor: null } }))
    render(<MaintenancePanel />)
    expect((await screen.findByRole('alert')).textContent).toBe('The last backup failed (2026-12-22 01:00 UTC): disk full')
  })

  describe('download dialog', () => {
    beforeEach(() => { URL.createObjectURL = vi.fn(() => 'blob:x'); URL.revokeObjectURL = vi.fn() })
    const open = async (name: string) => {
      answer(WITH())
      render(<MaintenancePanel />)
      await userEvent.click(await screen.findByRole('button', { name }))
      return screen.getByLabelText('Your password') as HTMLInputElement
    }

    it('keeps the dialog open on a wrong password, says why and clears the field', async () => {
      post.mockRejectedValue({ response: { status: 403, data: new Blob([JSON.stringify({ detail: { detail: 'Wrong password.', code: 'reauth_failed' } })]) } })
      const field = await open('Download zip of backup-1')
      expect(field.type).toBe('password')
      expect(field.autocomplete).toBe('current-password')
      await userEvent.type(field, 'nope')
      await userEvent.click(screen.getByRole('button', { name: 'Download' }))
      expect(await screen.findByText('Wrong password.')).toBeTruthy()
      expect(post).toHaveBeenCalledWith('/api/admin/backups/backup-1/download', { password: 'nope' }, expect.objectContaining({ responseType: 'blob' }))
      expect(field.value).toBe('')
      expect(screen.getByRole('dialog')).toBeTruthy()
    })

    it('downloads the KEK and closes the dialog', async () => {
      post.mockResolvedValue({ data: new Blob(['k']), headers: { 'content-disposition': 'attachment; filename="ponder-kek-k1.key"' } })
      const field = await open('Download KEK')
      await userEvent.type(field, 'secret')
      await userEvent.click(screen.getByRole('button', { name: 'Download' }))
      await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
      expect(post).toHaveBeenCalledWith('/api/admin/kek/download', { password: 'secret' }, expect.anything())
      expect(URL.createObjectURL).toHaveBeenCalled()
    })
  })

  it('shows an alert for an answer it cannot read', async () => {
    answer({ ...MAINT, backup: null })
    render(<MaintenancePanel />)
    expect((await screen.findByRole('alert')).textContent).toBe('The answer could not be read.')
  })
})
