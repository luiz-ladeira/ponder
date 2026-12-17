/**
 * "Add a method": the form in the Methods tab, the badges, and edit and delete of
 * the user's own entries.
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
import type { MethodRow } from '../methodsData'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>
const patch = axios.patch as unknown as ReturnType<typeof vi.fn>
const del = axios.delete as unknown as ReturnType<typeof vi.fn>

const MINE: MethodRow = {
  id: 'u1', public_id: 'PMO00001', title: 'My ELISA', description: 'Reads estradiol.',
  method_kind: 'other', study_type: null, detection_technology: '', endpoint: '',
  test_system: 'MCF-7', test_guideline: null, authority: 'ponder_proposed', quote: '',
  paragraph_id: '', origin: 'user_entered', visibility: 'private', share_state: 'draft',
  source_kind: 'in_house_sop', source_basis: 'SOP 12', validation_state: 'single_use',
  own: true,
  links: [{ ke_id: '398', ke_title: 'Cell activation', ke_level: 'Cellular', relation: 'measures',
            polarity: 'supports', relevance: 'unrated', status: 'proposed', direction: '' }],
}

function serve(rows: MethodRow[] = [], canChange = true) {
  get.mockImplementation((url: string) => {
    if (url === '/api/projects') {
      return Promise.resolve({ data: { projects: [
        { id: 'p1', name: 'Thyroid' }, { id: 'p2', name: 'Liver' }] } })
    }
    if (url === '/api/kes') {
      return Promise.resolve({ data: [
        { ke_id: '398', title: 'Cell activation', level: 'Cellular' },
        { ke_id: '400', title: 'Receptor binding', level: 'Molecular' }] })
    }
    if (url === '/api/catalogue/explore') {
      return Promise.resolve({ data: { methods: rows, total: rows.length,
        facets: { levels: [], method_kinds: [], study_types: [] } } })
    }
    if (url.startsWith('/api/catalogue/methods/')) {
      return Promise.resolve({ data: {
        method: rows[0], missing_required: [], test_systems: [], references: [],
        links: rows[0]?.links ?? [], provenance: [], can_change: canChange } })
    }
    return Promise.resolve({ data: {} })
  })
}

beforeEach(() => {
  get.mockReset(); post.mockReset(); patch.mockReset(); del.mockReset()
  post.mockResolvedValue({ data: { method: { id: 'new', public_id: 'PMO00002' } } })
  patch.mockResolvedValue({ data: {} })
  del.mockResolvedValue({ data: { outcome: 'deleted' } })
})

async function openForm() {
  serve()
  render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
  await userEvent.click(await screen.findByRole('button', { name: 'Add a method' }))
  return screen.findByRole('form', { name: 'Add a method' })
}

describe('Add a method', () => {
  it('has every field the steward asked for, and private is the default', async () => {
    const form = await openForm()
    for (const label of ['Name of the method', 'Description and principle', 'Analyte',
      'Sample matrix', 'Test system', 'Limit of detection', 'Limit of quantification',
      'Controls', 'Validation state', 'Source kind', 'DOI', 'Link', 'Basis']) {
      expect(within(form).getByLabelText(label)).toBeTruthy()
    }
    expect((within(form).getByLabelText(/Private: only you/) as HTMLInputElement).checked).toBe(true)
    // The key events come from the directory of the caller's projects.
    expect(await within(form).findByText(/KE 400 · Receptor binding/)).toBeTruthy()
    const options = within(within(form).getByLabelText('Validation state')).getAllByRole('option')
    expect(options.map((o) => (o as HTMLOptionElement).value)).toEqual(
      ['oecd_tg', 'iso_or_cen', 'validated_not_tg', 'published_method', 'single_use', 'unknown'])
  })

  it('refuses an entry with no key event, or no source, before it reaches the server', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/at least one key event/)
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect(screen.getByRole('alert').textContent).toMatch(/where the method comes from/)
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'in_house_sop')
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect(screen.getByRole('alert').textContent).toMatch(/DOI, a link or a short basis/)
    expect(post).not.toHaveBeenCalled()
  })

  it('saves a private method into the chosen project', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
    await userEvent.type(within(form).getByLabelText('Limit of detection'), '0.1 nM')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'in_house_sop')
    await userEvent.type(within(form).getByLabelText('Basis'), 'SOP 12')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    const [url, body] = post.mock.calls[0]
    expect(url).toBe('/api/catalogue/projects/p1/custom-methods')
    expect(body).toMatchObject({ title: 'My ELISA', limit_of_detection: '0.1 nM',
      source_kind: 'in_house_sop', source_basis: 'SOP 12', ke_ids: ['398'],
      validation_state: 'unknown' })
    // Private is the server default: no second call is made.
    expect(post).toHaveBeenCalledTimes(1)
  })

  it('needs the consent line for the whole platform, and sends it', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'none')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByLabelText(/Whole platform/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/consent line/)
    expect(post).not.toHaveBeenCalled()
    const consent = within(form).getByLabelText(/I agree that the text of this method/)
    expect(consent.parentElement?.textContent).toMatch(/CC BY 4\.0/)
    await userEvent.click(consent)
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(2))
    expect(post.mock.calls[1][0]).toBe('/api/catalogue/custom-methods/new/visibility')
    expect(post.mock.calls[1][1]).toEqual({ visibility: 'platform', project_ids: [], consent: true })
  })

  it('shares with the projects picked', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'none')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByLabelText(/Share with projects/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/Pick the projects/)
    const group = within(form).getByRole('group', { name: 'Projects to share with' })
    await userEvent.click(within(group).getByLabelText('Liver'))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(2))
    expect(post.mock.calls[1][1]).toEqual({ visibility: 'projects', project_ids: ['p2'], consent: false })
  })

  it('shows the server refusal', async () => {
    post.mockRejectedValue({ response: { status: 400, data: { detail: 'The DOI is not in the form 10.xxxx/yyyy' } } })
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'publication')
    await userEvent.type(within(form).getByLabelText('DOI'), 'nonsense')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/The DOI is not in the form/)
  })
})

describe('own entries', () => {
  it('shows the badges on the list: visibility, user-entered, not reviewed', async () => {
    serve([MINE])
    render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
    const row = await screen.findByTestId('method-row')
    expect(within(row).getByTestId('visibility-badge').textContent).toBe('Private')
    expect(within(row).getByTestId('user-badge').textContent).toBe('User-entered')
    expect(within(row).getByTestId('review-badge').textContent).toBe('Not reviewed')
  })

  it('an extracted row shows the catalogue badge and no user badge', async () => {
    serve([{ ...MINE, origin: 'extracted', visibility: 'catalogue', own: undefined }])
    render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
    const row = await screen.findByTestId('method-row')
    expect(within(row).getByTestId('visibility-badge').textContent).toBe('Catalogue')
    expect(within(row).queryByTestId('user-badge')).toBeNull()
  })

  it('edits an own entry', async () => {
    serve([MINE])
    render(<MethodsPanel methodId="PMO00001" onOpen={() => undefined} onClose={() => undefined} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Edit or share' }))
    const form = await screen.findByRole('form', { name: 'Edit a method' })
    const name = within(form).getByLabelText('Name of the method')
    await userEvent.clear(name)
    await userEvent.type(name, 'My ELISA v2')
    await userEvent.click(within(form).getByRole('button', { name: 'Save changes' }))
    await waitFor(() => expect(patch).toHaveBeenCalledTimes(1))
    expect(patch.mock.calls[0][0]).toBe('/api/catalogue/custom-methods/u1')
    expect(patch.mock.calls[0][1]).toMatchObject({ title: 'My ELISA v2', ke_ids: ['398'] })
    expect(post).not.toHaveBeenCalled()      // visibility did not change
  })

  it('asks before deleting, and says what a shared row loses', async () => {
    const onClose = vi.fn()
    serve([{ ...MINE, visibility: 'platform' }])
    render(<MethodsPanel methodId="PMO00001" onOpen={() => undefined} onClose={onClose} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Delete' }))
    const group = await screen.findByRole('group', { name: 'Confirm delete' })
    expect(group.textContent).toMatch(/blanks its content/)
    expect(del).not.toHaveBeenCalled()
    await userEvent.click(within(group).getByRole('button', { name: 'Confirm' }))
    await waitFor(() => expect(del).toHaveBeenCalledWith('/api/catalogue/custom-methods/u1'))
    await waitFor(() => expect(onClose).toHaveBeenCalled())
  })

  it('offers no edit or delete on a method the caller may not change', async () => {
    serve([{ ...MINE, own: false, visibility: 'platform' }], false)
    render(<MethodsPanel methodId="PMO00001" onOpen={() => undefined} onClose={() => undefined} />)
    await screen.findByText('My ELISA')
    expect(screen.queryByRole('button', { name: 'Edit or share' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Delete' })).toBeNull()
    expect(screen.getByTestId('visibility-badge').textContent).toBe('Whole platform')
  })
})
