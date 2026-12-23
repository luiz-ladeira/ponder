/**
 * Catalogue phases 3 to 5 in the project page: coverage in words, the reviewer's
 * queue (accept, edit, reject), proposing methods, and the export.
 */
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
import MethodsPanel from '../MethodsPanel'
import ProjectMethods from '../ProjectMethods'
import type { MethodRow, Proposal } from '../methodsData'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

const DRAFT: MethodRow = {
  id: 'm1', public_id: 'PMA00001', title: 'Guaiac assay', description: 'Reads TPO activity.',
  method_kind: 'assay', study_type: 'in vitro', detection_technology: '', endpoint: 'TPO activity',
  test_system: 'rat microsomes', test_guideline: null, authority: 'ponder_llm_proposed',
  quote: 'TPO activity was measured by the guaiac assay.', paragraph_id: '§0',
  source_pmcid: 'PMC123', links: [],
}

const PROPOSAL: Proposal = {
  method: DRAFT, source_licence: 'CC BY', missing_required: ['detection_technology'],
  field_quotes: { limit_of_detection: { value: '0.5 nM', quote: 'The limit of detection was 0.5 nM', paragraph_id: '§1' } },
  links: [{ ke_id: '279', ke_title: 'TPO inhibition', ke_level: 'Cellular', relation: 'measures',
            polarity: 'supports', relevance: 'unrated', status: 'proposed', direction: '',
            quote: 'q', paragraph_id: '§0' }],
}

const COVERAGE = {
  key_events: [
    { ke_id: '279', title: 'TPO inhibition', level: 'Cellular', aops: ['1'], methods: 0, drafts: 1, state: 'proposed_only' },
    { ke_id: '281', title: 'T4 decreased', level: 'Cellular', aops: ['1'], methods: 0, drafts: 0, state: 'gap' },
  ],
  levels: [{ level: 'Cellular', key_events: 2, covered: 0, proposed_only: 1, gap: 1 }],
  totals: { key_events: 2, covered: 0, proposed_only: 1, gap: 1 },
}

function serve(opts: { proposals?: Proposal[] | 'forbidden' } = {}) {
  get.mockImplementation((url: string) => {
    if (url.endsWith('/coverage')) return Promise.resolve({ data: COVERAGE })
    if (url.endsWith('/drafts')) {
      return opts.proposals === 'forbidden'
        ? Promise.reject({ response: { status: 403, data: { detail: 'No.' } } })
        : Promise.resolve({ data: { proposals: opts.proposals ?? [] } })
    }
    if (url.endsWith('/summary')) {
      return Promise.resolve({ data: { kers: [
        { id: 'e1', title: 'KE 279 to KE 281', actions: ['reassess', 'review'] },
        { id: 'e2', title: 'Read only', actions: ['review'] }] } })
    }
    if (url.endsWith('/methods')) {
      return Promise.resolve({ data: { key_events: [
        { ke_id: '279', title: 'TPO inhibition', level: 'Cellular', methods: [] },
        { ke_id: '281', title: 'T4 decreased', level: 'Cellular', methods: [] }] } })
    }
    return Promise.resolve({ data: {} })
  })
}

beforeEach(() => { get.mockReset(); post.mockReset() })

describe('coverage in the project page', () => {
  it('says in words how far each key event is covered', async () => {
    serve()
    render(<ProjectMethods projectId="p1" />)
    const summary = await screen.findByTestId('coverage')
    expect(summary.textContent).toMatch(/Of 2 assessed key events, 0 have a method on record, 1 have drafts only and 1 have none/)
    expect(within(summary).getByText('Cellular')).toBeTruthy()
    const states = await screen.findAllByTestId('coverage-state')
    expect(states.map((s) => s.textContent)).toEqual(['Drafts only, none accepted', 'No method on record'])
  })
})

describe('the reviewer queue', () => {
  it('shows a draft with its quotes and sends an accept in the reviewer\'s own terms', async () => {
    serve({ proposals: [PROPOSAL] })
    post.mockResolvedValue({ data: {} })
    const user = userEvent.setup()
    render(<ProjectMethods projectId="p1" />)
    const card = await screen.findByTestId('proposal')
    expect(within(card).getByText('Guaiac assay')).toBeTruthy()
    expect(within(card).getByTestId('authority-badge').textContent).toMatch(/^Draft/)
    expect(card.textContent).toMatch(/The limit of detection was 0\.5 nM/)
    expect(card.textContent).toMatch(/Not yet recorded: detection_technology/)
    await user.type(within(card).getByLabelText('Detection technology'), 'absorbance')
    await user.selectOptions(within(card).getByLabelText('Relevance to the key event'), 'indirect')
    await user.click(within(card).getByRole('button', { name: 'Accept' }))
    await waitFor(() => expect(post).toHaveBeenCalled())
    expect(post.mock.calls[0][0]).toBe('/api/catalogue/projects/p1/methods/PMA00001/decision')
    expect(post.mock.calls[0][1]).toMatchObject({
      decision: 'accept', relevance: 'indirect', edits: { detection_technology: 'absorbance' } })
  })

  it('shows the server\'s reason when an accept is refused', async () => {
    serve({ proposals: [PROPOSAL] })
    post.mockRejectedValue({ response: { status: 422, data: { detail: {
      message: 'method m1 is missing detection_technology', missing_required: ['detection_technology'] } } } })
    const user = userEvent.setup()
    render(<ProjectMethods projectId="p1" />)
    await user.click(await screen.findByRole('button', { name: 'Accept' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/missing detection_technology/)
  })

  it('sends a rejection and an edit', async () => {
    serve({ proposals: [PROPOSAL] })
    post.mockResolvedValue({ data: {} })
    const user = userEvent.setup()
    render(<ProjectMethods projectId="p1" />)
    await user.type(await screen.findByLabelText('Validation state (you enter it)'), 'TG 456')
    await user.click(screen.getByRole('button', { name: 'Save edits' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({ decision: 'edit', edits: { validation_state: 'TG 456' } })
    await user.click(screen.getByRole('button', { name: 'Reject' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(2))
    expect(post.mock.calls[1][1]).toMatchObject({ decision: 'reject' })
  })

  it('hides the queue and the draft export from somebody who may not decide', async () => {
    serve({ proposals: 'forbidden' })
    render(<ProjectMethods projectId="p1" />)
    await screen.findByTestId('coverage')
    expect(screen.queryByRole('region', { name: 'Proposed methods' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeTruthy()
    expect(screen.queryByLabelText('Include drafts')).toBeNull()
  })
})

describe('proposing and exporting', () => {
  it('offers to propose methods only for relationships the caller may reassess', async () => {
    serve()
    post.mockResolvedValue({ data: { proposed: 3, unavailable: ['PMC9'] } })
    const user = userEvent.setup()
    render(<ProjectMethods projectId="p1" />)
    await user.click(await screen.findByText(/Propose methods from an assessment/))
    expect(screen.queryByText('Read only')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Propose methods' }))
    expect(post).toHaveBeenCalledWith('/api/catalogue/evaluations/e1/extract')
    expect((await screen.findByRole('status')).textContent).toMatch(/3 draft method\(s\) proposed\..*1 paper\(s\)/)
  })

  it('asks the server for the format and the drafts choice', async () => {
    serve({ proposals: [] })
    get.mockImplementationOnce(() => Promise.resolve({ data: {} }))
    const user = userEvent.setup()
    URL.createObjectURL = vi.fn(() => 'blob:x')
    URL.revokeObjectURL = vi.fn()
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)
    render(<ProjectMethods projectId="p1" />)
    await user.click(await screen.findByLabelText('Include drafts'))
    await user.click(screen.getByRole('button', { name: 'Export EMOD view' }))
    await waitFor(() => {
      const call = get.mock.calls.find((c) => String(c[0]).endsWith('/export'))
      expect(call?.[1].params).toEqual({ format: 'emod', include_drafts: true })
    })
  })
})

describe('the method page', () => {
  it('shows each extracted detail beside its quote and the confidence in words', async () => {
    get.mockImplementation(() => Promise.resolve({ data: {
      method: { ...DRAFT, limit_of_detection: '0.5 nM', extractor_confidence: 'high',
                field_quotes: PROPOSAL.field_quotes },
      missing_required: [], test_systems: [], references: [], links: [], provenance: [] } }))
    render(<MethodsPanel methodId="PMA00001" onOpen={() => undefined} onClose={() => undefined} />)
    const quotes = await screen.findByTestId('field-quotes')
    expect(quotes.textContent).toMatch(/Limit of detection:.*0\.5 nM.*The limit of detection was 0\.5 nM.*paragraph 1/)
    expect(screen.getByText(/Extractor confidence: high/)).toBeTruthy()
  })
})
