import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(), patch: vi.fn(), put: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import ProjectConsole, { type Summary, type SummaryRow } from '../ProjectConsole'
import type { SessionState } from '../../session'
import { parseHash, hashFor } from '../../useHashRoute'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const patch = axios.patch as unknown as ReturnType<typeof vi.fn>

const ALL = ['run', 'reassess', 'review', 'annotate', 'override', 'visualise', 'edit', 'export', 'share']

function row(over: Partial<SummaryRow>): SummaryRow {
  return { id: 'r1', ponder_id: '42', origin: 'aopwiki', title: 'A title', visibility: 'private',
    own_visibility: 'inherit', rating: null, last_run: null, blockers: [], actions: [], ...over }
}

function summary(over: Partial<Summary> = {}): Summary {
  return {
    project: { id: 'p1', public_id: 'PJ0001', name: 'Liver study', description: '', start_mode: 'ker',
      visibility: 'private', owner_id: 'u1' },
    rights: 'full', is_owner: true, capabilities: ['read', 'export', 'validate', 'assess', 'administer'],
    aops: [row({ id: 'aop-e1', ponder_id: '150', title: 'Steatosis AOP', rating: 'High',
      last_run: '2026-12-01T00:00:00', actions: ALL.filter((a) => a !== 'reassess') })],
    kers: [
      row({ id: 'ev1', ponder_id: 'uker:abc', origin: 'ponder', title: 'Custom KER', visibility: 'platform',
        rating: 'Moderate', last_run: '2026-12-02T00:00:00', blockers: ['Ratings are stale: reassess.'],
        actions: ALL.filter((a) => a !== 'run') }),
      row({ id: 'ev2', ponder_id: 'custom:old', origin: 'ponder', title: 'Old custom', actions: ['read'] }),
    ],
    kes: [row({ id: '99', ponder_id: '99', title: 'A KE', actions: ['annotate', 'visualise', 'share'],
      from_kers: [{ evaluation_id: 'ev1', ker_id: 'uker:abc' }], last_run: '2026-12-02T00:00:00' })],
    ...over,
  }
}

function session(over: Partial<SessionState> = {}): SessionState {
  return { loading: false, authEnabled: true, user: null, projects: [], activeProject: null,
    rights: 'full', signedIn: true, matrix: null, may: () => true, isAdmin: false,
    setProject: () => undefined, refresh: async () => undefined, signOut: async () => undefined, ...over }
}

function mount(s: Summary, sess = session(), extra: Record<string, unknown> = {}) {
  get.mockImplementation((url: string) => {
    if (url.endsWith('/summary')) return Promise.resolve({ data: s })
    if (url === '/api/annotate/ontologies') return Promise.resolve({ data: { ontologies: [{ id: 'GO', loaded: true }] } })
    return Promise.resolve({ data: { notes: [], terms: [] } })
  })
  const cb = { onBack: vi.fn(), onSettings: vi.fn(), onNewKer: vi.fn(), onAssembleAop: vi.fn(),
    onOpenAop: vi.fn(), onOpenEvaluation: vi.fn(), onJob: vi.fn() }
  render(<ProjectConsole projectId="p1" session={sess} {...cb} {...extra} />)
  return cb
}

const post = axios.post as unknown as ReturnType<typeof vi.fn>
beforeEach(() => { get.mockReset(); patch.mockReset(); post.mockReset() })

describe('reassess is gated on a key', () => {
  it('without a key the gate holds the run: nothing is posted', async () => {
    const beforeStart = vi.fn()   // never calls go(): the key step opened instead
    mount(summary(), session(), { beforeStart })
    await screen.findByRole('heading', { name: 'Liver study' })
    await userEvent.click(within(screen.getAllByTestId('row-ker')[0]).getByRole('button', { name: 'Reassess' }))
    expect(beforeStart).toHaveBeenCalledOnce()
    expect(post).not.toHaveBeenCalled()
  })

  it('with a key the run is posted and the job opened', async () => {
    post.mockResolvedValue({ data: { job_id: 'j1' } })
    const cb = mount(summary(), session(), { beforeStart: (go: () => void) => go() })
    await screen.findByRole('heading', { name: 'Liver study' })
    await userEvent.click(within(screen.getAllByTestId('row-ker')[0]).getByRole('button', { name: 'Reassess' }))
    await waitFor(() => expect(cb.onJob).toHaveBeenCalledWith('j1'))
    expect(post).toHaveBeenCalledWith('/api/evaluation/ev1/reassess')
  })
})

describe('the project console page', () => {
  it('shows the header facts', async () => {
    mount(summary())
    expect(await screen.findByRole('heading', { name: 'Liver study' })).toBeTruthy()
    expect(screen.getByText('PJ0001')).toBeTruthy()
    expect(screen.getByText('You own this project')).toBeTruthy()
    expect(screen.getByText('Your role: full')).toBeTruthy()
    expect(screen.getByText('Started as KER project')).toBeTruthy()
    expect(screen.getAllByTestId('visibility-badge')[0].getAttribute('data-level')).toBe('private')
    expect(screen.queryByTestId('demo-banner')).toBeNull()
    expect(document.body.textContent).not.toMatch(/console/i)
  })

  it('lists the three tables with id chip, origin, level and rating', async () => {
    mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    expect(screen.getAllByTestId('row-aop')).toHaveLength(1)
    expect(screen.getAllByTestId('row-ker')).toHaveLength(2)
    expect(screen.getAllByTestId('row-ke')).toHaveLength(1)
    const aop = screen.getByTestId('row-aop')
    expect(within(aop).getByTestId('ponder-id').textContent).toBe('150')
    expect(within(aop).getByTestId('origin-badge').textContent).toBe('AOP-Wiki')
    expect(within(aop).getByTestId('rating-pill').textContent).toBe('High')
    const [custom, legacy] = screen.getAllByTestId('row-ker')
    expect(within(custom).getByTestId('origin-badge').textContent).toBe('Ponder custom')
    expect(within(custom).getByTestId('level-badge').getAttribute('data-level')).toBe('platform')
    expect(within(custom).getByText('Ratings are stale: reassess.')).toBeTruthy()
    expect(within(legacy).getByTestId('origin-badge').textContent).toBe('Legacy custom')
  })

  it('enables an action only when the row lists it, and says why otherwise', async () => {
    mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    const [, legacy] = screen.getAllByTestId('row-ker')
    const annotate = within(legacy).getByRole('button', { name: 'Annotate' }) as HTMLButtonElement
    expect(annotate.disabled).toBe(true)
    expect(annotate.title).toMatch(/run an assessment first/i)
    const aop = screen.getByTestId('row-aop')
    expect((within(aop).getByRole('button', { name: 'Annotate' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('words the tooltip by the right the caller lacks', async () => {
    const s = summary({ rights: 'read_only', is_owner: false, capabilities: ['read', 'export'] })
    s.aops = [row({ actions: ['visualise', 'export'] })]
    s.kers = []; s.kes = []
    mount(s)
    await screen.findByRole('heading', { name: 'Liver study' })
    const run = screen.getByRole('button', { name: /Reassess|Run assessment/ }) as HTMLButtonElement
    expect(run.disabled).toBe(true)
    expect(run.title).toBe('Needs assess rights in this project.')
    expect((screen.getByRole('button', { name: 'Share on platform' }) as HTMLButtonElement).title)
      .toBe('Needs administer rights in this project.')
    expect(screen.queryByTestId('visibility-control-project')).toBeNull()
    expect((screen.getByRole('button', { name: 'New KER assessment' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('shows the read-only banner to a non-member of a public project', async () => {
    const s = summary({ rights: null, is_owner: false, capabilities: ['read', 'export'] })
    s.project.visibility = 'public'; s.project.owner_id = null
    mount(s)
    expect(await screen.findByTestId('demo-banner')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'New KER assessment' })).toBeNull()
  })

  it('mounts the visibility control for an administering member, public only for a tool admin', async () => {
    mount(summary())
    const ctl = await screen.findByTestId('visibility-control-project')
    const pub = within(ctl).getAllByRole('option').find((o) => /Public/.test(o.textContent || '')) as HTMLOptionElement
    expect(pub.disabled).toBe(true)
    patch.mockResolvedValue({ data: {} })
    await userEvent.selectOptions(within(ctl).getByRole('combobox'), 'platform')
    expect(patch).toHaveBeenCalledWith('/api/projects/p1/visibility', { visibility: 'platform' })
  })

  it('offers no way to share while sharing is switched off (QL-1)', async () => {
    mount(summary({ sharing_enabled: false }))
    await screen.findByRole('heading', { name: 'Liver study' })
    expect(screen.queryByTestId('visibility-control-project')).toBeNull()
    expect(screen.queryByRole('button', { name: /Share on platform|Make private/ })).toBeNull()
  })

  it('toggles a custom item through its authored route', async () => {
    patch.mockResolvedValue({ data: {} })
    mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    const [custom] = screen.getAllByTestId('row-ker')
    await userEvent.click(within(custom).getByRole('button', { name: 'Make private' }))
    expect(patch).toHaveBeenCalledWith('/api/authored/ker/uker%3Aabc/visibility', { visibility: 'private' })
  })

  it('deep-links the row actions and the project flows', async () => {
    const cb = mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    await userEvent.click(within(screen.getByTestId('row-aop')).getByRole('button', { name: 'Visualise' }))
    expect(cb.onOpenAop).toHaveBeenCalledWith('aop-e1')
    await userEvent.click(within(screen.getAllByTestId('row-ker')[0]).getByRole('button', { name: 'Review' }))
    expect(cb.onOpenEvaluation).toHaveBeenCalledWith('ev1')
    await userEvent.click(screen.getByRole('button', { name: 'New KER assessment' }))
    await userEvent.click(screen.getByRole('button', { name: 'Assemble an AOP' }))
    await userEvent.click(screen.getByRole('button', { name: 'Project settings' }))
    expect(cb.onNewKer).toHaveBeenCalled()
    expect(cb.onAssembleAop).toHaveBeenCalled()
    expect(cb.onSettings).toHaveBeenCalledWith('p1')
  })

  it('opens the annotation drawer from a row', async () => {
    mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    await userEvent.click(within(screen.getByTestId('row-aop')).getByRole('button', { name: 'Annotate' }))
    expect(await screen.findByRole('tab', { name: 'Ontology terms' })).toBeTruthy()
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/projects/p1/items/aop/150/notes'))
  })
})

describe('the project route', () => {
  it('parses #/project/<id>', () => {
    expect(parseHash('#/project/p%201')).toEqual({ route: 'project', params: ['p 1'] })
    expect(hashFor('project', ['p 1'])).toBe('#/project/p%201')
    expect(parseHash('#/project/p1/settings').params).toEqual(['p1', 'settings'])
  })
})
