/**
 * The console's shell as the owner set it on 2026-12-17: the tab order and who
 * sees which tab, the hover names, the header, and the two tabs that were
 * reworked or added (AOP, KE).
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import Console from '../Console'
import KeTab, { assessmentLabel, latestPerKe, ratingSummary, type KeRow } from '../KeTab'
import type { SessionState, User } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

const ADMIN: User = {
  id: 'me', name: 'Root', email: 'root@example.test', affiliation: '',
  role: 'admin', must_change_password: false,
}
const MEMBER: User = { ...ADMIN, id: 'u-7', name: 'M. Example', role: 'user', memberships: [] }

function session(user: User = ADMIN, signOut = async () => undefined): SessionState {
  return {
    loading: false, authEnabled: true, user, projects: [], activeProject: null,
    rights: 'full', signedIn: true, matrix: null, may: () => true,
    isAdmin: user.role === 'admin', setProject: () => undefined,
    refresh: async () => undefined, signOut,
  }
}

const KE_ROWS: KeRow[] = [
  { id: 'k-old', ke_id: '398', version: 1, complete: false, created_at: '2026-11-01',
    title: 'Cell activation', level: 'Cellular' },
  { id: 'k-new', ke_id: '398', version: 2, complete: true, created_at: '2026-12-01',
    title: 'Cell activation', short_name: 'Activation', level: 'Cellular', n_statements: 14,
    ratings: { description: 'High', sex_applicability: 'Low', life_stage_applicability: 'High' },
    projects: [{ id: 'p1', name: 'Skin project' }] },
  { id: 'k-3', ke_id: '1496', version: 1, complete: false, created_at: '2026-12-02',
    title: 'Other event', failed_topics: ['sex_applicability'], projects: [] },
]

beforeEach(() => {
  get.mockReset()
  window.location.hash = ''
  get.mockImplementation((url: string) => {
    if (url === '/api/admin/overview') return Promise.resolve({ data: { users: [], projects: [], evaluations: [] } })
    if (url === '/api/projects') return Promise.resolve({ data: { projects: [] } })
    if (url === '/api/evaluations') return Promise.resolve({ data: [] })
    if (url === '/api/ke-evals') return Promise.resolve({ data: KE_ROWS })
    if (url === '/api/aops') return Promise.resolve({ data: [
      { id: 'aop-1', aop_id: '42', title: 'An AOP', version: 1, n_kers: 2, n_done: 2,
        project_id: 'p9', project_name: 'Liver project', created_at: '2026-12-01' }] })
    if (url === '/api/ke-eval/k-new') return Promise.resolve({ data: {
      id: 'k-new', ke_id: '398', version: 2, complete: true,
      fields: {
        description: { text: 'Drafted by Ponder.', policy: 'llm_draft_grounded', label: 'AI-drafted, not expert reviewed', author_kind: 'llm' },
        how_it_is_measured: { text: 'Prose that must not be repeated.', policy: 'llm_draft_grounded', label: 'x', author_kind: 'llm' },
        organ_term: { text: 'AOP-Wiki term', policy: 'structured_lookup', label: 'y', author_kind: 'system' },
      } } })
    if (url === '/api/ke/topics') return Promise.resolve({ data: { topics: [{ key: 'description', label: 'Key Event Description' }] } })
    if (url.startsWith('/api/catalogue/key-events/')) return Promise.resolve({ data: { methods: [
      { id: 'm1', public_id: 'PM00001A', title: 'hCLAT assay', study_type: 'in vitro' }] } })
    return Promise.resolve({ data: {} })
  })
})

const names = () => within(screen.getByRole('navigation', { name: 'Console sections' }))
  .getAllByRole('button').map((b) => b.textContent)

describe('the left panel', () => {
  it('lists the tabs in the owner\'s order, and Users and Rights for an administrator only', () => {
    const { unmount } = render(<Console session={session(ADMIN)} onOpenProject={() => undefined}
                                        onOpenEvaluation={() => undefined} />)
    expect(names()).toEqual(['Projects', 'KERs', 'KEs', 'AOPs', 'Evidence', 'Methods', 'Account', 'Settings', 'Users', 'Rights'])
    unmount()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    expect(names()).toEqual(['Projects', 'KERs', 'KEs', 'AOPs', 'Evidence', 'Methods', 'Account', 'Settings'])
  })

  it('gives the abbreviations their full names on hover', () => {
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    const tab = (n: string) => screen.getByRole('button', { name: n })
    expect(tab('KERs').getAttribute('title')).toBe('Key Event Relationships')
    expect(tab('KEs').getAttribute('title')).toBe('Key Events')
    expect(tab('AOPs').getAttribute('title')).toBe('Adverse Outcome Pathways')
  })

  it('carries no note about API keys', () => {
    render(<Console session={session(ADMIN)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    expect(screen.queryByText(/API keys are never shown/)).toBeNull()
  })
})

describe('the header', () => {
  it('holds Ponder, About, Docs and Logout', async () => {
    const onAbout = vi.fn()
    const signOut = vi.fn(async () => undefined)
    const user = userEvent.setup()
    render(<Console session={session(MEMBER, signOut)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} onAbout={onAbout} />)
    const header = within(screen.getByRole('banner'))
    expect(header.getByText('Ponder')).toBeTruthy()
    expect(header.getByRole('link', { name: 'Docs' }).getAttribute('href')).toBe('/api/docs-page')
    await user.click(header.getByRole('button', { name: 'About' }))
    expect(onAbout).toHaveBeenCalled()
    await user.click(header.getByRole('button', { name: 'Logout' }))
    expect(signOut).toHaveBeenCalled()
    expect(header.queryByText('Sign out')).toBeNull()
  })
})

describe('the separators', () => {
  const rules = () => screen.getByRole('navigation', { name: 'Console sections' }).querySelectorAll('hr')
  it('puts one light line before Account for a member', () => {
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    const nav = screen.getByRole('navigation', { name: 'Console sections' })
    expect(rules()).toHaveLength(1)
    expect(rules()[0].nextElementSibling?.textContent).toBe('Account')
    expect(nav.textContent).not.toMatch(/Users|Rights/)
  })
  it('adds a second line before Users and Rights for an administrator only', () => {
    render(<Console session={session(ADMIN)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    expect(rules()).toHaveLength(2)
    expect(rules()[1].nextElementSibling?.textContent).toBe('Users')
  })
})

describe('the Settings tab', () => {
  it('offers a member the API-key step and Account no longer holds the key', async () => {
    const user = userEvent.setup()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    await user.click(screen.getByRole('button', { name: 'Settings' }))
    expect(await screen.findByLabelText(/Anthropic API key/)).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Account' }))
    expect(screen.queryByText('Anthropic API key')).toBeNull()
  })
})

describe('the AOP tab', () => {
  it('opens the AOP through the caller, with its project', async () => {
    const onOpenAop = vi.fn()
    const user = userEvent.setup()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} onOpenAop={onOpenAop} />)
    await user.click(screen.getByRole('button', { name: 'AOPs' }))
    expect(await screen.findByText('Liver project')).toBeTruthy()
    await user.click(screen.getByRole('link', { name: /Open the AOP An AOP/ }))
    expect(onOpenAop).toHaveBeenCalledWith(expect.objectContaining({ id: 'aop-1', project_id: 'p9' }))
  })
})

describe('the KE tab', () => {
  it('shows one row per key event, its latest assessment, and the count', async () => {
    const user = userEvent.setup()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    await user.click(screen.getByRole('button', { name: 'KEs' }))
    expect(await screen.findAllByTestId('ke-row')).toHaveLength(2)
    expect(screen.getByTestId('ke-row-count').textContent).toContain('2 of 2')
    expect(get).toHaveBeenCalledWith('/api/ke-evals')
  })

  it('opens a key event: structure, Ponder text, ratings, and methods as links only', async () => {
    const user = userEvent.setup()
    render(<KeTab rows={KE_ROWS} />)
    await user.click(screen.getByRole('button', { name: 'Open key event 398' }))
    expect(await screen.findByText('Drafted by Ponder.')).toBeTruthy()
    expect(screen.getByText('Level of biological organisation')).toBeTruthy()
    expect(screen.getByText('Cellular')).toBeTruthy()
    // Not repeated as text: the measurement prose, and any structured AOP-Wiki term.
    expect(screen.queryByText(/must not be repeated/)).toBeNull()
    expect(screen.queryByText('AOP-Wiki term')).toBeNull()
    const link = await screen.findByRole('link', { name: 'hCLAT assay' })
    expect(link.getAttribute('href')).toBe('#/console/methods/PM00001A')
  })

  it('says why it is empty, and filters', async () => {
    const user = userEvent.setup()
    const { unmount } = render(<KeTab rows={[]} />)
    expect(screen.getByText(/appears here once a project has assessed it/)).toBeTruthy()
    unmount()
    render(<KeTab rows={KE_ROWS} />)
    await user.type(screen.getByLabelText('Filter key events'), 'other')
    expect(screen.getAllByTestId('ke-row')).toHaveLength(1)
  })

  it('keeps the latest version per key event and writes states in words', () => {
    expect(latestPerKe(KE_ROWS).map((r) => r.id)).toEqual(['k-3', 'k-new'])
    expect(assessmentLabel(KE_ROWS[1])).toBe('complete')
    expect(assessmentLabel(KE_ROWS[2])).toBe('partial, 1 topic failed')
    expect(ratingSummary(KE_ROWS[1].ratings)).toBe('2 high, 1 low')
    expect(ratingSummary(undefined)).toBe('none rated')
  })
})
