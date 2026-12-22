/**
 * The authoring screen: building an AOP here rather than reading one from
 * AOP-Wiki.
 *
 * Four things are tested because each of them is a rule the screen enforces
 * rather than a convenience:
 *
 *  - reconciliation. A typed key event is searched against AOP-Wiki, adopting
 *    a candidate is an explicit click per candidate, and declining records
 *    that a match was offered — `match_offered` reaches the PUT.
 *  - adjacency is chosen. The relationship cannot be added until the author
 *    says adjacent or non-adjacent; nothing defaults it.
 *  - a key event with no level, or no role, cannot be saved.
 *  - a relationship with an endpoint authored here is declared ineligible for
 *    the AOP-Wiki round-trip and the benchmark, before anything is spent.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import AopAuthor, { keyEventBlockers } from '../AopAuthor'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>
const put = axios.put as unknown as ReturnType<typeof vi.fn>

const AUTHORED_RECORD = {
  id: 'aopeval-user-0001',
  aop_id: 'user:9f3a2b1c',
  version: 1,
  title: 'Inhibition of X leads to Y',
  origin: 'user',
  key_events: [],
  ker_links: [],
  aop_topic_results: {},
  essentiality: null,
  progress_log: [],
  created_at: '2026-12-01T09:00:00Z',
}

const CANDIDATES = [
  {
    guid: 'g-177', aop_wiki_id: '177', title: 'Mitochondrial dysfunction',
    short_name: 'Mitochondrial dysfunction', biological_organization_level: 'Organelle',
    organ_term: null, cell_term: null, score: 0.94,
    match_reason: 'title contains the text entered',
  },
]

beforeEach(() => {
  get.mockReset(); post.mockReset(); put.mockReset()
  get.mockResolvedValue({ data: { results: CANDIDATES } })
  post.mockResolvedValue({ data: AUTHORED_RECORD })
  put.mockResolvedValue({ data: AUTHORED_RECORD })
})

function renderAuthor() {
  const onOpen = vi.fn()
  render(<AopAuthor onOpen={onOpen} onCancel={() => undefined} canAssess />)
  return { onOpen }
}

/** Create the AOP and land on the structure editor. */
async function createAop(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText(/^Title$/i), 'Inhibition of X leads to Y')
  await user.click(screen.getByText('Create and add key events'))
  await screen.findByText('Add a key event')
}

/** Type a title and wait for the AOP-Wiki candidates to be offered. */
async function typeAndSearch(user: ReturnType<typeof userEvent.setup>, title: string) {
  await user.type(screen.getByPlaceholderText(/Mitochondrial dysfunction/), title)
  return screen.findByTestId('ke-candidates', {}, { timeout: 3000 })
}

async function chooseRoleAndLevel(
  user: ReturnType<typeof userEvent.setup>, role: string, level: string,
) {
  await user.selectOptions(screen.getByLabelText('Role'), role)
  await user.selectOptions(screen.getByLabelText('Biological level'), level)
}

describe('creating the AOP', () => {
  it('posts the title to the author route and shows the user: identifier', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    expect(post.mock.calls[0][0]).toBe('/api/aop/author')
    expect(post.mock.calls[0][1]).toEqual({ title: 'Inhibition of X leads to Y' })
    expect(screen.getByText('user:9f3a2b1c')).toBeTruthy()
    expect(screen.getByText('authored here')).toBeTruthy()
  })
})

describe('reconciling a key event against AOP-Wiki', () => {
  it('searches the wiki as the title is typed', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    await typeAndSearch(user, 'Mitochondrial dysfunction')
    expect(get.mock.calls[get.mock.calls.length - 1][0]).toBe('/api/ke/search')
    expect(screen.getByText('title contains the text entered')).toBeTruthy()
  })

  it('adopts the AOP-Wiki key event only on an explicit click', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    const panel = await typeAndSearch(user, 'Mitochondrial dysfunction')
    // Nothing is adopted while the candidates are merely on screen.
    expect(screen.queryByTestId('adopted-ke')).toBeNull()

    await user.click(within(panel).getByText('Use this one'))
    expect((await screen.findByTestId('adopted-ke')).textContent).toMatch(/177/)

    await chooseRoleAndLevel(user, 'KE', 'Organelle')
    await user.click(screen.getByText('Add key event'))

    await waitFor(() => expect(put).toHaveBeenCalledTimes(1))
    expect(put.mock.calls[0][0]).toBe('/api/aop/aopeval-user-0001/structure')
    expect(put.mock.calls[0][1].key_events).toEqual([{
      id: '177',
      title: 'Mitochondrial dysfunction',
      short_name: 'Mitochondrial dysfunction',
      level: 'Organelle',
      role: 'KE',
      aopwiki_ke_id: '177',
      origin: 'aopwiki',
      custom_justification: null,
      match_offered: false,
    }])
  })

  it('keeps the author\'s key event when they decline, and records the offer', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    const panel = await typeAndSearch(user, 'Mitochondrial dysfunction of my own')

    await user.click(within(panel).getByText(/None of these is the same event/))
    const justification = await screen.findByLabelText(/Why this key event is defined here/)
    await user.type(justification, 'The published event is restricted to neurons.')
    await chooseRoleAndLevel(user, 'KE', 'Organelle')
    await user.click(screen.getByText('Add key event'))

    await waitFor(() => expect(put).toHaveBeenCalledTimes(1))
    const sent = put.mock.calls[0][1].key_events[0]
    expect(sent.origin).toBe('user')
    expect(sent.match_offered).toBe(true)
    expect(sent.aopwiki_ke_id).toBeNull()
    // The author's own title survives: nothing replaced it.
    expect(sent.title).toBe('Mitochondrial dysfunction of my own')
    expect(sent.custom_justification).toBe('The published event is restricted to neurons.')
  })

  it('will not save a declined key event with no reason given', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    const panel = await typeAndSearch(user, 'Mitochondrial dysfunction of my own')
    await user.click(within(panel).getByText(/None of these is the same event/))
    await chooseRoleAndLevel(user, 'KE', 'Organelle')

    expect(screen.getByText('Add key event').hasAttribute('disabled')).toBe(true)
    expect(screen.getByTestId('ke-blockers').textContent).toMatch(/a reason for defining/)
    expect(put).not.toHaveBeenCalled()
  })
})

describe('a key event is refused without a level or a role', () => {
  it('says what is missing and keeps the control disabled', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    const panel = await typeAndSearch(user, 'Mitochondrial dysfunction')
    await user.click(within(panel).getByText('Use this one'))
    await screen.findByTestId('adopted-ke')

    // Adopting carried the wiki's own level across, so clear it to test the rule.
    await user.selectOptions(screen.getByLabelText('Biological level'), '')
    expect(screen.getByTestId('ke-blockers').textContent).toMatch(/a role \(MIE, KE or AO\)/)
    expect(screen.getByTestId('ke-blockers').textContent).toMatch(/a biological level/)
    expect(screen.getByText('Add key event').hasAttribute('disabled')).toBe(true)

    await user.selectOptions(screen.getByLabelText('Role'), 'KE')
    expect(screen.getByTestId('ke-blockers').textContent).toMatch(/a biological level/)
    expect(screen.getByText('Add key event').hasAttribute('disabled')).toBe(true)
    expect(put).not.toHaveBeenCalled()
  })

  it('names every missing piece, as a pure rule', () => {
    expect(keyEventBlockers({
      title: '', short_name: '', role: '', level: '', origin: 'aopwiki',
      aopwiki_ke_id: null, custom_justification: '', match_offered: false,
    })).toEqual([
      'a title',
      'a role (MIE, KE or AO)',
      'a biological level',
      'an adopted AOP-Wiki key event, or the decision to define this one here',
    ])
    expect(keyEventBlockers({
      title: 'Mitochondrial dysfunction', short_name: '', role: 'KE', level: 'Organelle',
      origin: 'aopwiki', aopwiki_ke_id: '177', custom_justification: '', match_offered: false,
    })).toEqual([])
  })
})

describe('drawing a relationship', () => {
  /** Two key events: one adopted from AOP-Wiki, one authored here. */
  async function twoKeyEvents(user: ReturnType<typeof userEvent.setup>) {
    const panel = await typeAndSearch(user, 'Mitochondrial dysfunction')
    await user.click(within(panel).getByText('Use this one'))
    await screen.findByTestId('adopted-ke')
    await chooseRoleAndLevel(user, 'MIE', 'Molecular')
    await user.click(screen.getByText('Add key event'))
    await screen.findByTestId('authored-ke-177')

    get.mockResolvedValue({ data: { results: [] } })
    await user.type(screen.getByPlaceholderText(/Mitochondrial dysfunction/), 'Loss of gait')
    await user.click(await screen.findByText('Define it here'))
    await user.type(
      await screen.findByLabelText(/Why this key event is defined here/),
      'Not an AOP-Wiki event.',
    )
    await chooseRoleAndLevel(user, 'AO', 'Individual')
    await user.click(screen.getByText('Add key event'))
    await waitFor(() => expect(screen.getAllByText('Remove').length).toBe(2))
  }

  it('refuses to add one until adjacency has been stated', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    await twoKeyEvents(user)
    put.mockClear()

    const ups = screen.getByLabelText('Upstream key event') as HTMLSelectElement
    const downs = screen.getByLabelText('Downstream key event') as HTMLSelectElement
    await user.selectOptions(ups, '177')
    await user.selectOptions(downs, downs.options[2].value)

    // Both endpoints chosen, and still refused: adjacency is never defaulted.
    expect(screen.getByText('Add relationship').hasAttribute('disabled')).toBe(true)
    expect(screen.getByText(/adjacent or non-adjacent/)).toBeTruthy()
    const radios = screen.getAllByRole('radio') as HTMLInputElement[]
    expect(radios).toHaveLength(2)
    expect(radios.some((r) => r.checked)).toBe(false)

    await user.click(radios[1])
    await user.click(screen.getByText('Add relationship'))
    await waitFor(() => expect(put).toHaveBeenCalledTimes(1))
    expect(put.mock.calls[0][1].ker_links[0].adjacency).toBe('non-adjacent')
  })

  it('says a relationship with an endpoint authored here cannot be compared with AOP-Wiki', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    await twoKeyEvents(user)

    const ups = screen.getByLabelText('Upstream key event') as HTMLSelectElement
    const downs = screen.getByLabelText('Downstream key event') as HTMLSelectElement
    await user.selectOptions(ups, '177')
    await user.selectOptions(downs, downs.options[2].value)
    await user.click(screen.getAllByRole('radio')[0])

    const notice = await screen.findByTestId('pending-ker-ineligible')
    expect(notice.textContent).toMatch(/cannot be matched to an AOP-Wiki entry/)
    expect(notice.textContent).toMatch(/excluded from the benchmark/)

    await user.click(screen.getByText('Add relationship'))
    const saved = await screen.findByTestId('wiki-ineligible-notice')
    expect(saved.textContent).toMatch(/1 of 1 relationship cannot be compared with AOP-Wiki/)
  })
  it('asks before removing a key event, and saves only once it is confirmed', async () => {
    const user = userEvent.setup()
    renderAuthor()
    await createAop(user)
    await twoKeyEvents(user)
    put.mockClear()

    await user.click(screen.getAllByRole('button', { name: /^Remove / })[0])
    expect(screen.getByRole('alertdialog').textContent).toMatch(/Remove key event/)
    expect(put).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(put).not.toHaveBeenCalled()

    await user.click(screen.getAllByRole('button', { name: /^Remove / })[0])
    await user.click(screen.getByRole('button', { name: 'Yes, remove' }))
    await waitFor(() => expect(put).toHaveBeenCalledTimes(1))
    expect(put.mock.calls[0][1].key_events).toHaveLength(1)
  })
})
