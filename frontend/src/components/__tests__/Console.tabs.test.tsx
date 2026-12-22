/**
 * The console's shell as the owner set it on 2026-12-17: the tab order and who
 * sees which tab, the hover names, the header, and the two tabs that were
 * reworked or added (AOP, KE).
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import { HEADER_BUTTON } from '../headerButton'
import Console from '../Console'
import KeTab, { KePage, assessmentLabel, ratingSummary, type KeRow } from '../KeTab'
import type { SessionState, User } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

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
  { id: '', ke_id: '1700', version: 0, complete: false, title: 'Increase, Liver injury',
    level: 'Organ', aops: ['277'], kers: ['2002'], projects: [{ id: 'p1', name: 'Legacy' }] },
  { id: 'k-new', ke_id: '398', version: 2, complete: true, created_at: '2026-12-01',
    title: 'Cell activation', short_name: 'Activation', level: 'Cellular', public_id: 'KE-398-2',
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
    if (url === '/api/kes') return Promise.resolve({ data: KE_ROWS })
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
  .getAllByRole('link').map((b) => b.textContent)

describe('the left panel', () => {
  it('lists the tabs in the owner\'s order, and Platform health, Users and Rights for an administrator only', () => {
    const { unmount } = render(<Console session={session(ADMIN)} onOpenProject={() => undefined}
                                        onOpenEvaluation={() => undefined} />)
    expect(names()).toEqual(['Projects', 'KERs', 'KEs', 'AOPs', 'Evidence', 'Methods', 'Account', 'Settings', 'Prompt manager', 'Users', 'Rights', 'Platform health'])
    unmount()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    expect(names()).toEqual(['Projects', 'KERs', 'KEs', 'AOPs', 'Evidence', 'Methods', 'Account', 'Settings', 'Prompt manager'])
  })

  it('gives the abbreviations their full names on hover', () => {
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    const tab = (n: string) => screen.getByRole('link', { name: n })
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
  it('holds Ponder, About and Logout, and no Docs link', async () => {
    const onAbout = vi.fn()
    const signOut = vi.fn(async () => undefined)
    const user = userEvent.setup()
    render(<Console session={session(MEMBER, signOut)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} onAbout={onAbout} />)
    const header = within(screen.getByRole('banner'))
    expect(header.getByText('Ponder')).toBeTruthy()
    expect(header.queryByRole('link', { name: /^Docs/ })).toBeNull()
    const about = header.getByRole('button', { name: 'About' })
    const probe = document.createElement('button')   // a button in the shared header style
    Object.assign(probe.style, HEADER_BUTTON)
    expect(about.style.borderColor).toBe(probe.style.borderColor)
    expect(about.style.color).toBe(probe.style.color)
    await user.click(about)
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
    expect(nav.textContent).not.toMatch(/Platform health|Users|Rights/)
  })
  it('adds a line before Users and another before Performance, which is last, for an administrator only', () => {
    render(<Console session={session(ADMIN)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    expect(rules()).toHaveLength(3)
    expect(rules()[1].nextElementSibling?.textContent).toBe('Users')
    expect(rules()[2].nextElementSibling?.textContent).toBe('Platform health')
  })
})

describe('the Settings tab', () => {
  it('offers a member the API-key step and Account no longer holds the key', async () => {
    const user = userEvent.setup()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    await user.click(screen.getByRole('link', { name: 'Settings' }))
    expect(await screen.findByLabelText(/Anthropic API key/)).toBeTruthy()
    await user.click(screen.getByRole('link', { name: 'Account' }))
    expect(screen.queryByText('Anthropic API key')).toBeNull()
  })
})

describe('the AOP tab', () => {
  it('opens the AOP through the caller, with its project', async () => {
    const onOpenAop = vi.fn()
    const user = userEvent.setup()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} onOpenAop={onOpenAop} />)
    await user.click(screen.getByRole('link', { name: 'AOPs' }))
    expect(await screen.findByText('Liver project')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Table' }))
    await user.click(screen.getByRole('link', { name: /Open the AOP An AOP/ }))
    expect(onOpenAop).toHaveBeenCalledWith(expect.objectContaining({ id: 'aop-1', project_id: 'p9' }))
  })
})

describe('the KE tab', () => {
  it('shows one row per key event, including those only in a KER or AOP, and the count', async () => {
    const user = userEvent.setup()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    await user.click(screen.getByRole('link', { name: 'KEs' }))
    expect(await screen.findAllByTestId('ke-row')).toHaveLength(3)
    expect(screen.getByTestId('ke-row-count').textContent).toContain('3 assessments in 3 key events')
    expect(screen.getAllByText(/AOP 277, KER 2002/).length).toBeGreaterThan(0)
    expect(get).toHaveBeenCalledWith('/api/kes')
  })

  it('Open goes to the key event\'s own address', async () => {
    const user = userEvent.setup()
    render(<KeTab rows={KE_ROWS} />)
    await user.click(screen.getByRole('button', { name: 'Table' }))
    await user.click(screen.getByRole('button', { name: 'Open KE 398 in its KE workspace' }))
    expect(window.location.hash).toBe('#/ke/398')
  })

  it('opens the KE tab at #/console/kes', async () => {
    window.location.hash = '#/console/kes'
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} />)
    expect(await screen.findAllByTestId('ke-row')).toHaveLength(3)
  })

  it('gives every key event Edit, the downloads and a code, assessed or not', async () => {
    const user = userEvent.setup()
    render(<KeTab rows={KE_ROWS} isAdmin projects={[{ id: 'p1', name: 'Skin project' }]} />)
    await user.click(screen.getByRole('button', { name: 'Table' }))
    const [bare, assessed] = screen.getAllByTestId('ke-row')
    for (const label of ['Edit', 'Open', 'PDF', 'TXT', 'Log', 'Zip']) {
      expect(within(bare).getByText(label)).toBeTruthy()
      expect(within(assessed).getByText(label)).toBeTruthy()
    }
    // A key event with no assessment downloads its structure, by key-event id.
    expect(within(bare).getByText('PDF').getAttribute('href')).toBe('/api/ke/1700/report.pdf')
    expect(within(bare).getByText('Zip').getAttribute('href')).toBe('/api/ke/1700/export.zip')
    expect(within(bare).getByText('KE-1700')).toBeTruthy()
    expect(within(assessed).getByText('TXT').getAttribute('href')).toBe('/api/ke-eval/k-new/report?format=md')
    expect(within(assessed).getByText('Log').getAttribute('href')).toBe('/api/ke-eval/k-new/session-log')
    expect(within(assessed).getByText('Zip').getAttribute('href')).toBe('/api/ke-eval/k-new/export.zip')
  })

  it('Edit on a key event with no assessment lists what holds it', async () => {
    const user = userEvent.setup()
    render(<KeTab rows={KE_ROWS} />)
    await user.click(screen.getByRole('button', { name: 'Table' }))
    await user.click(within(screen.getAllByTestId('ke-row')[0]).getByText('Edit'))
    expect(screen.getByRole('dialog', { name: 'KE 1700' })).toBeTruthy()
    expect(screen.getByText(/no assessment of its own/)).toBeTruthy()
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

  it('writes states in words', () => {
    expect(assessmentLabel(KE_ROWS[0])).toBe('not assessed on its own')
    expect(assessmentLabel(KE_ROWS[1])).toBe('complete')
    expect(assessmentLabel(KE_ROWS[2])).toBe('partial, 1 topic failed')
    expect(ratingSummary(KE_ROWS[1].ratings)).toBe('2 high, 1 low')
    expect(ratingSummary(undefined)).toBe('none rated')
  })
})

describe('the key event card', () => {
  it('shows version, id, date and time, and the same buttons as a KER card, with no statement count', async () => {
    const user = userEvent.setup()
    render(<KeTab rows={KE_ROWS} isAdmin projects={[{ id: 'p1', name: 'Skin project' }]} />)
    await user.click(screen.getByRole('button', { name: 'Table' }))
    const assessed = screen.getAllByTestId('ke-row')[1]
    expect(within(assessed).getByText('v2')).toBeTruthy()
    expect(within(assessed).getByText('KE-398-2')).toBeTruthy()
    expect(within(assessed).getByText(new Date('2026-12-01').toLocaleString())).toBeTruthy()
    expect(within(assessed).getByText('Edit')).toBeTruthy()
    expect(within(assessed).getByText('Open')).toBeTruthy()
    expect(assessed.textContent).not.toMatch(/statement/i)
    expect(assessed.textContent).not.toMatch(/high|low/i)
  })
})

describe('the key event workspace', () => {
  const mockKes = (extra: Record<string, unknown> = {}) => get.mockImplementation((url: string) => Promise.resolve({
    data: url === '/api/kes' ? KE_ROWS
      : url.startsWith('/api/catalogue/key-events/') ? { methods: [{ id: 'm1', public_id: 'PM00001A', title: 'hCLAT assay', study_type: 'in vitro' }] }
      : url.startsWith('/api/ke-eval/') ? { id: 'k-new', ke_id: '398', version: 2, complete: true,
          fields: { description: { text: 'Ponder wrote this.', policy: 'llm', label: 'Drafted by Ponder.', author_kind: 'llm' } }, ...extra }
      : {} }))

  it('shows every AOP-Wiki section, and says Not completed where there is no data', async () => {
    mockKes()
    render(<KePage keId="398" />)
    expect(await screen.findByText('Drafted by Ponder.')).toBeTruthy()
    for (const heading of ['Title and short name', 'Key event components (process, object, action)',
      'AOPs including this key event', 'Stressors', 'Biological context',
      'Taxonomic, life stage and sex applicability', 'Description', 'How it is measured or detected',
      'Domain of applicability', 'References']) {
      expect(screen.getByRole('heading', { name: heading })).toBeTruthy()
    }
    expect(screen.getAllByText('Not completed').length).toBeGreaterThan(3)
    // MIE and AO sections only where the role applies.
    expect(screen.queryByRole('heading', { name: 'Evidence for chemical initiation' })).toBeNull()
    expect(screen.getByText('Cellular')).toBeTruthy()
  })

  it('shows organ and cell terms from the list row for a key event with no assessment', async () => {
    get.mockImplementation((url: string) => Promise.resolve({
      data: url === '/api/kes'
        ? [{ id: '', ke_id: '1700', version: 0, complete: false, title: 'Liver injury', level: 'Tissue',
             organ_term: 'liver', cell_term: 'hepatocyte', projects: [] }]
        : url.startsWith('/api/catalogue/key-events/') ? { methods: [] } : {} }))
    render(<KePage keId="1700" />)
    expect(await screen.findByText('hepatocyte')).toBeTruthy()
    expect(screen.getByText('liver')).toBeTruthy()
    expect(screen.getByText('Tissue')).toBeTruthy()
  })

  it('offers the initiation section to an MIE and the regulatory one to an AO', async () => {
    mockKes({ structure: {
      components: [{ process: 'increase', object: 'cytokine', action: '' }], stressors: ['amiodarone'],
      organ_term: 'lung', cell_term: '',
      aops: [{ aop_id: '1', title: 'Fibrosis', role: 'MIE', status: 'Under development' }, { aop_id: '2', role: 'AO', status: '' }] } })
    render(<KePage keId="398" />)
    expect(await screen.findByRole('heading', { name: 'Evidence for chemical initiation' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Regulatory significance of the adverse outcome' })).toBeTruthy()
    expect(screen.getByText('AOP 1 (MIE, Under development): Fibrosis')).toBeTruthy()
    expect(screen.getByText('amiodarone')).toBeTruthy()
    expect(screen.getByText('process: increase; object: cytokine')).toBeTruthy()
    expect(screen.getByText('lung')).toBeTruthy()
  })

  it('lists methods as links, with their study type, on the Methods section', async () => {
    mockKes()
    render(<KePage keId="398" section="methods" />)
    const link = await screen.findByRole('link', { name: 'hCLAT assay' })
    expect(link.getAttribute('href')).toBe('#/console/methods/PM00001A')
    expect(screen.getByText(/In vitro/)).toBeTruthy()
  })

  it('a method link remembers the KE page as the way back', async () => {
    mockKes()
    sessionStorage.clear()
    window.location.hash = '#/ke/398'
    render(<KePage keId="398" section="methods" />)
    const link = await screen.findByRole('link', { name: 'hCLAT assay' })
    link.addEventListener('click', (e) => e.preventDefault())
    await userEvent.setup().click(link)
    expect(sessionStorage.getItem('ponder.origin')).toBe('#/ke/398')
  })

  it('a ctrl-click on a method link leaves the remembered origin alone', async () => {
    mockKes()
    sessionStorage.clear()
    window.location.hash = '#/ke/398'
    render(<KePage keId="398" section="methods" />)
    const link = await screen.findByRole('link', { name: 'hCLAT assay' })
    link.addEventListener('click', (e) => e.preventDefault())
    fireEvent.click(link, { ctrlKey: true })
    expect(sessionStorage.getItem('ponder.origin')).toBeNull()
  })

  it('exports through the one menu, with the report beside it', async () => {
    const user = userEvent.setup()
    mockKes()
    render(<KePage keId="398" />)
    expect((await screen.findByRole('link', { name: /View full report/ })).getAttribute('href'))
      .toBe('/api/ke-eval/k-new/report.html')
    await user.click(screen.getByRole('button', { name: /Export/ }))
    expect(screen.getByTestId('export-pdf').getAttribute('href')).toBe('/api/ke-eval/k-new/report.pdf')
    expect(screen.getByTestId('export-zip').getAttribute('href')).toBe('/api/ke-eval/k-new/export.zip')
    expect(screen.getByTestId('export-log').getAttribute('href')).toBe('/api/ke-eval/k-new/session-log')
  })

  it('has no export for a key event without an assessment of its own', async () => {
    mockKes()
    render(<KePage keId="1700" />)
    expect(await screen.findByText(/nothing to export/)).toBeTruthy()
    expect(get.mock.calls.some(([u]) => String(u).startsWith('/api/ke-eval/'))).toBe(false)
  })

  it('reports itself to the left panel, with the assessment its Edit card opens', async () => {
    mockKes()
    const onHeader = vi.fn()
    render(<KePage keId="398" onHeader={onHeader} />)
    await screen.findByText('Drafted by Ponder.')
    expect(onHeader).toHaveBeenLastCalledWith(expect.objectContaining({ title: 'KE 398 · v2', evalId: 'k-new' }))
  })

  it('says so when the key event is not in the caller\'s projects', async () => {
    render(<KePage keId="nope" />)
    expect(await screen.findByRole('alert')).toBeTruthy()
  })
})

describe('the Prompt manager tab', () => {
  it.each([['a member', MEMBER], ['an administrator', ADMIN]])(
    'is in the console for %s: prompts are read-only for everyone, with no edit control', async (_who, who) => {
      const user = userEvent.setup()
      const base = get.getMockImplementation()!
      get.mockImplementation((url: string) => url === '/api/prompts' ? Promise.resolve({ data: [
        { prompt_id: 'p-1', title: 'Query builder', phase: 'retrieval', purpose: 'Builds queries.',
          builder: 'build_q', topics: [], editable: false }] }) : base(url))
      render(<Console session={session(who)} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
      await user.click(within(screen.getByRole('navigation', { name: 'Console sections' }))
        .getByRole('link', { name: 'Prompt manager' }))
      expect(window.location.hash).toBe('#/console/prompts')
      expect(await screen.findByText('Query builder')).toBeTruthy()
      expect(screen.getByText(/read-only for everyone/)).toBeTruthy()
      expect(screen.getByText(/search query is edited when you start a KER assessment/)).toBeTruthy()
      expect(screen.getByText('locked rubric')).toBeTruthy()
      await user.click(screen.getByRole('button', { name: /show prompt text/i }))
      expect(screen.queryByRole('textbox')).toBeNull()
      expect(screen.queryByRole('button', { name: /edit|save|change|delete|reset/i })).toBeNull()
    })
})

describe('the New buttons on the KER and AOP tabs', () => {
  it('start an assessment of the matching kind', async () => {
    const user = userEvent.setup()
    const newKer = vi.fn(); const newAop = vi.fn()
    render(<Console session={session(MEMBER)} onOpenProject={() => undefined}
                    onOpenEvaluation={() => undefined} onNewKer={newKer} onNewAop={newAop} />)
    await user.click(screen.getByRole('link', { name: 'KERs' }))
    await user.click(screen.getByRole('button', { name: 'New KER assessment' }))
    expect(newKer).toHaveBeenCalled()
    await user.click(screen.getByRole('link', { name: 'AOPs' }))
    await user.click(screen.getByRole('button', { name: 'New AOP assessment' }))
    expect(newAop).toHaveBeenCalled()
  })
})

describe('the Settings tab', () => {
  it('holds the API keys panel only: no steps, no AOP-Wiki snapshot', async () => {
    const user = userEvent.setup()
    const base = get.getMockImplementation()!
    get.mockImplementation((url: string) => url === '/api/settings/status'
      ? Promise.resolve({ data: { ncbi_api_key_set: false, aopwiki_snapshot_exists: true,
          aopwiki_snapshot_size_mb: 1, aopwiki_snapshot_mtime: null, aopwiki_snapshot_release: null,
          is_configured: true, anthropic_api_key_set: true } }) : base(url))
    post.mockResolvedValue({ data: {} })
    render(<Console session={session(ADMIN)} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    await user.click(within(screen.getByRole('navigation', { name: 'Console sections' })).getByRole('link', { name: 'Settings' }))
    expect(await screen.findByRole('heading', { name: 'API Keys' })).toBeTruthy()
    expect(screen.queryByTitle('Go to AOP-Wiki')).toBeNull()
    expect(screen.queryByText('AOP-Wiki Snapshot')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByText(/Settings saved/)).toBeTruthy()
    expect(window.location.hash).not.toBe('#/console/projects')
  })
})
