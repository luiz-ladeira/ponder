import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen, within } from '@testing-library/react'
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

const ALL = ['run', 'reassess', 'open', 'annotate', 'override', 'edit', 'export', 'share']  // the server's own list

function row(over: Partial<SummaryRow>): SummaryRow {
  return { id: 'r1', ponder_id: '42', origin: 'aopwiki', title: 'A title', visibility: 'private',
    own_visibility: 'inherit', rating: null, last_run: null, blockers: [], actions: [], ...over }
}

function summary(over: Partial<Summary> = {}): Summary {
  return {
    project: { id: 'p1', public_id: 'PJ0001', name: 'Liver study', description: '',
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
    kes: [row({ id: '99', ponder_id: '99', title: 'A KE', actions: ['annotate', 'open', 'share'],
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
    return Promise.resolve({ data: { notes: [], terms: [] } })
  })
  const cb = { onBack: vi.fn(), onSettings: vi.fn(), onNewKer: vi.fn(), onAssembleAop: vi.fn(),
    onOpenAop: vi.fn(), onOpenEvaluation: vi.fn() }
  render(<ProjectConsole projectId="p1" session={sess} {...cb} {...extra} />)
  return cb
}

const post = axios.post as unknown as ReturnType<typeof vi.fn>
beforeEach(() => { get.mockReset(); patch.mockReset(); post.mockReset() })

describe('one Open action per row', () => {
  it('replaces Review and Visualise, once on every row', async () => {
    mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    expect(screen.queryByRole('button', { name: /^(Review|Visualise) / })).toBeNull()
    for (const id of ['row-aop', 'row-ke']) expect(within(screen.getByTestId(id)).getAllByRole('button', { name: /^Open / })).toHaveLength(1)
    for (const r of screen.getAllByTestId('row-ker')) expect(within(r).getAllByRole('button', { name: /^Open / })).toHaveLength(1)
  })

  it('is disabled, with the reason, on a KER whose server list allows it but has no assessment', async () => {
    const s = summary()
    s.kers = [row({ id: '', ponder_id: '7', actions: ['open'] })]
    mount(s)
    await screen.findByRole('heading', { name: 'Liver study' })
    const open = within(screen.getByTestId('row-ker')).getByRole('button', { name: /^Open / }) as HTMLButtonElement
    expect(open.disabled).toBe(true)
    expect(open.title).toMatch(/run an assessment first/i)
    // The reason is text in the page, named by the button, not the tooltip alone.
    const why = document.getElementById(open.getAttribute('aria-describedby') ?? '')
    expect(why?.textContent).toMatch(/run an assessment first/i)
    const exp = within(screen.getByTestId('row-ker')).getByRole('button', { name: /^Export / }) as HTMLButtonElement
    expect(document.getElementById(exp.getAttribute('aria-describedby') ?? '')?.textContent).toBeTruthy()
  })
})

describe('actions the project page no longer has', () => {
  it('offers neither Annotate nor Reassess, even where the server lists them', async () => {
    mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    expect(screen.queryByRole('button', { name: 'Annotate' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Reassess' })).toBeNull()
    expect(screen.queryByRole('tab', { name: 'Ontology terms' })).toBeNull()
  })

  it('shows Run assessment only on an item that has not been assessed', async () => {
    mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    const [assessed, never] = screen.getAllByTestId('row-ker')
    expect(within(assessed).queryByRole('button', { name: /^Run assessment / })).toBeNull()
    expect(within(never).getByRole('button', { name: /^Run assessment / })).toBeTruthy()
  })
})

describe('loading, error and empty', () => {
  it('says it is loading before the summary arrives', () => {
    get.mockReturnValue(new Promise(() => undefined))
    render(<ProjectConsole projectId="p1" session={session()} onBack={vi.fn()} onSettings={vi.fn()}
      onNewKer={vi.fn()} onAssembleAop={vi.fn()} onOpenAop={vi.fn()} onOpenEvaluation={vi.fn()} />)
    expect(screen.getByRole('status').textContent).toMatch(/Loading the project/)
  })

  it('shows the reason and a way to try again when the project cannot be opened', async () => {
    get.mockRejectedValueOnce({ response: { data: { detail: 'No such project.' } } })
    render(<ProjectConsole projectId="p1" session={session()} onBack={vi.fn()} onSettings={vi.fn()}
      onNewKer={vi.fn()} onAssembleAop={vi.fn()} onOpenAop={vi.fn()} onOpenEvaluation={vi.fn()} />)
    expect((await screen.findByRole('alert')).textContent).toBe('No such project.')
    get.mockResolvedValue({ data: summary() })
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('heading', { name: 'Liver study' })).toBeTruthy()
  })

  it('keeps the page and shows an alert when a share change is refused', async () => {
    patch.mockRejectedValue({ response: { data: { detail: 'Not allowed.' } } })
    mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    await userEvent.click(within(screen.getAllByTestId('row-ker')[0]).getByRole('button', { name: /^Make private / }))
    expect((await screen.findByRole('alert')).textContent).toBe('Not allowed.')
    expect(screen.getByRole('heading', { name: 'Liver study' })).toBeTruthy()
  })

  it('says what is missing in an empty project, and which button fills it', async () => {
    mount(summary({ aops: [], kers: [], kes: [] }))
    await screen.findByRole('heading', { name: 'Liver study' })
    expect(screen.queryAllByTestId('row-ker')).toHaveLength(0)
    expect(screen.getByText(/None in this project yet\. Use New KER assessment above\./)).toBeTruthy()
    expect(screen.getByText(/None in this project yet\. Use New AOP assessment above\./)).toBeTruthy()
  })
})

describe('the project console page', () => {
  it('shows the header facts', async () => {
    mount(summary())
    expect(await screen.findByRole('heading', { name: 'Liver study' })).toBeTruthy()
    expect(screen.getByText('PJ0001')).toBeTruthy()
    expect(screen.getByText('You own this project')).toBeTruthy()
    expect(screen.getByText('Your role: full')).toBeTruthy()
    expect(screen.queryByText(/Started as/)).toBeNull()
    expect(screen.getAllByTestId('visibility-badge')[0].getAttribute('data-level')).toBe('private')
    expect(screen.queryByTestId('demo-banner')).toBeNull()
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
    const open = within(legacy).getByRole('button', { name: /^Open / }) as HTMLButtonElement
    expect(open.disabled).toBe(true)
    expect(open.title).toMatch(/run an assessment first/i)
    const aop = screen.getByTestId('row-aop')
    expect((within(aop).getByRole('button', { name: /^Open / }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('words the tooltip by the right the caller lacks', async () => {
    const s = summary({ rights: 'read_only', is_owner: false, capabilities: ['read', 'export'] })
    s.aops = [row({ actions: ['open', 'export'] })]
    s.kers = []; s.kes = []
    mount(s)
    await screen.findByRole('heading', { name: 'Liver study' })
    const run = screen.getByRole('button', { name: /^Run assessment / }) as HTMLButtonElement
    expect(run.disabled).toBe(true)
    expect(run.title).toBe('Needs assess rights in this project.')
    expect((screen.getByRole('button', { name: /^Share on platform / }) as HTMLButtonElement).title)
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
    await userEvent.click(within(custom).getByRole('button', { name: /^Make private / }))
    expect(patch).toHaveBeenCalledWith('/api/authored/ker/uker%3Aabc/visibility', { visibility: 'private' })
  })

  it('deep-links the row actions and the project flows', async () => {
    const cb = mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    await userEvent.click(within(screen.getByTestId('row-aop')).getByRole('button', { name: /^Open / }))
    expect(cb.onOpenAop).toHaveBeenCalledWith('aop-e1')
    await userEvent.click(within(screen.getAllByTestId('row-ker')[0]).getByRole('button', { name: /^Open / }))
    expect(cb.onOpenEvaluation).toHaveBeenCalledWith('ev1')
    await userEvent.click(screen.getByRole('button', { name: 'New KER assessment' }))
    await userEvent.click(screen.getByRole('button', { name: 'New AOP assessment' }))
    await userEvent.click(screen.getByRole('button', { name: 'Project settings' }))
    expect(cb.onNewKer).toHaveBeenCalled()
    expect(cb.onAssembleAop).toHaveBeenCalled()
    expect(cb.onSettings).toHaveBeenCalledWith('p1')
  })
})

describe('the project route', () => {
  it('parses #/project/<id>', () => {
    expect(parseHash('#/project/p%201')).toEqual({ route: 'project', params: ['p 1'] })
    expect(hashFor('project', ['p 1'])).toBe('#/project/p%201')
    expect(parseHash('#/project/p1/settings').params).toEqual(['p1', 'settings'])
  })
})

describe('a key event row', () => {
  it('opens the KE workspace, not its first parent KER', async () => {
    window.location.hash = '#/project/p1'
    const cb = mount(summary())
    await screen.findByRole('heading', { name: 'Liver study' })
    await userEvent.click(within(screen.getByTestId('row-ke')).getByRole('button', { name: /^Open / }))
    expect(parseHash(window.location.hash)).toEqual({ route: 'ke', params: ['99'] })
    expect(cb.onOpenEvaluation).not.toHaveBeenCalled()
  })
})

describe('a late reply for another project', () => {
  it('is dropped when the project id has changed', async () => {
    let answerP1: (v: unknown) => void = () => undefined
    get.mockImplementation((url: string) => {
      if (url.includes('/p1/summary')) return new Promise((res) => { answerP1 = res })
      if (url.includes('/p2/summary')) {
        return Promise.resolve({ data: summary({ project: { ...summary().project, id: 'p2', name: 'Kidney study' } }) })
      }
      return Promise.resolve({ data: { notes: [], terms: [] } })
    })
    const cb = { onBack: vi.fn(), onSettings: vi.fn(), onNewKer: vi.fn(), onAssembleAop: vi.fn(),
      onOpenAop: vi.fn(), onOpenEvaluation: vi.fn() }
    const { rerender } = render(<ProjectConsole projectId="p1" session={session()} {...cb} />)
    rerender(<ProjectConsole projectId="p2" session={session()} {...cb} />)
    await screen.findByRole('heading', { name: 'Kidney study' })
    await act(async () => { answerP1({ data: summary() }) })
    expect(screen.queryByRole('heading', { name: 'Liver study' })).toBeNull()
    expect(screen.getByRole('heading', { name: 'Kidney study' })).toBeTruthy()
  })
})

