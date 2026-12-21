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
import { forgetUnits } from '../unitsData'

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
    if (url === '/api/ke/search') {
      return Promise.resolve({ data: { results: [
        { guid: 'g1', aop_wiki_id: '1234', title: 'Aromatase inhibition', biological_organization_level: 'Molecular' },
        { guid: 'g2', aop_wiki_id: null, title: 'No number yet' }] } })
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
  forgetUnits()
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
      'Controls the method requires', 'Basis of the limit of detection', 'Interference', 'Inter-assay precision (CV)', 'Test guideline number', 'Demonstrated in taxon', 'Domain match', 'Validation state', 'Source kind', 'DOI', 'Link', 'Basis']) {
      expect(within(form).getByLabelText(label)).toBeTruthy()
    }
    expect((within(form).getByLabelText(/Only me/) as HTMLInputElement).checked).toBe(true)
    // The key events come from the directory of the caller's projects.
    expect(await within(form).findByText(/KE 400 · Receptor binding/)).toBeTruthy()
    const options = within(within(form).getByLabelText('Validation state')).getAllByRole('option')
    expect(options.map((o) => (o as HTMLOptionElement).value)).toEqual(
      ['oecd_tg', 'iso_or_cen', 'validated_not_tg', 'published_method', 'single_use', 'unknown'])
  })

  it('needs a name and a key event to save; anything else missing makes it a draft', async () => {
    const form = await openForm()
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/needs a name/)
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect(screen.getByRole('alert').textContent).toMatch(/at least one key event/)
    expect(post).not.toHaveBeenCalled()
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    expect(within(form).getByTestId('entry-status').textContent)
      .toMatch(/Saved as a draft until it has: measurement principle, source/)
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
  })

  it('marks the required fields with a red asterisk and says when it is complete', async () => {
    const form = await openForm()
    for (const label of ['Name of the method', 'Measurement principle', 'Source kind']) {
      const wrap = within(form).getByLabelText(label).closest('div') as HTMLElement
      expect(within(wrap).getByLabelText('required')).toBeTruthy()
    }
    await fillRequired(form)
    expect(within(form).getByTestId('entry-status').textContent).toMatch(/Complete: it can be shared/)
  })

  it('refuses sharing while a required field is missing, and allows it once filled', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByLabelText(/All users: every approved/))
    await userEvent.click(within(form).getByLabelText(/I agree that the text of this method/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/before sharing \(missing: measurement principle, source\)/)
    expect(post).not.toHaveBeenCalled()
  })

  it('saves a private method for the signed-in user', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
  await userEvent.type(within(form).getByLabelText('Measurement principle'), 'sandwich ELISA')
    await userEvent.type(within(form).getByLabelText('Limit of detection'), '0.1 nM')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'in_house_sop')
    await userEvent.type(within(form).getByLabelText('Basis'), 'SOP 12')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    const [url, body] = post.mock.calls[0]
    expect(url).toBe('/api/catalogue/custom-methods')
    expect(body).toMatchObject({ title: 'My ELISA', limit_of_detection: '0.1 nM',
      source_kind: 'in_house_sop', source_basis: 'SOP 12', ke_ids: ['398'],
      validation_state: 'unknown' })
    expect(body).toMatchObject({ visibility: 'private', project_ids: [], consent: false })
    expect(post).toHaveBeenCalledTimes(1)
  })

  it('offers the study types and sends the one chosen as study_type', async () => {
    const form = await openForm()
    const select = within(form).getByLabelText('Study type') as HTMLSelectElement
    expect([...select.options].map((o) => o.value)).toEqual(['', 'in vitro', 'in vivo', 'ex vivo',
      'in silico', 'in chemico', 'human observational', 'clinical', 'ecological', 'other/unclear'])
    await userEvent.selectOptions(select, 'in chemico')
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'DPRA')
    await userEvent.type(within(form).getByLabelText('Measurement principle'), 'peptide depletion')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'none')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({ study_type: 'in chemico' })
  })

  it('needs the consent line for all users, and sends it', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
  await userEvent.type(within(form).getByLabelText('Measurement principle'), 'sandwich ELISA')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'none')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByLabelText(/All users: every approved/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/consent line/)
    expect(post).not.toHaveBeenCalled()
    const consent = within(form).getByLabelText(/I agree that the text of this method/)
    expect(consent.parentElement?.textContent).toMatch(/shared with all users of Ponder under\s+CC BY 4\.0, and that they will see it as user-entered\.\s+User data is only available to platform administrators\./)
    await userEvent.click(consent)
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][0]).toBe('/api/catalogue/custom-methods')
    expect(post.mock.calls[0][1]).toMatchObject({ visibility: 'platform', project_ids: [], consent: true })
  })

  it('shares with the projects picked', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
  await userEvent.type(within(form).getByLabelText('Measurement principle'), 'sandwich ELISA')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'none')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    await userEvent.click(within(form).getByLabelText(/Share with projects/))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    expect((await screen.findByRole('alert')).textContent).toMatch(/Pick the projects/)
    const group = within(form).getByRole('group', { name: 'Projects to share with' })
    await userEvent.click(within(group).getByLabelText('Liver'))
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({ visibility: 'projects', project_ids: ['p2'], consent: false })
  })

  it('adds an AOP-Wiki key event nobody has assessed, found by the lookup', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
  await userEvent.type(within(form).getByLabelText('Measurement principle'), 'sandwich ELISA')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'none')
    await userEvent.type(within(form).getByLabelText('Look up in AOP-Wiki'), 'aromatase')
    expect(await within(form).findByText(/KE 1234 · Aromatase inhibition/)).toBeTruthy()
    expect(within(form).queryByText(/No number yet/)).toBeNull()
    await userEvent.click(within(form).getByRole('button', { name: 'Add KE 1234' }))
    expect((within(form).getByLabelText(/KE 1234/) as HTMLInputElement).checked).toBe(true)
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({ ke_ids: ['1234'] })
  })

  it('has a "?" with an explanation and an example beside every field', async () => {
    const form = await openForm()
    for (const topic of ['Limit of detection', 'Validation state', 'Source kind', 'Name of the method',
      'Key events it measures', 'Who can see it', 'Basis']) {
      expect(within(form).getByLabelText(`Help: ${topic}`).hasAttribute('title')).toBe(false)
    }
    const lod = within(form).getByLabelText('Help: Limit of detection')
    expect(lod.getAttribute('tabindex')).toBe('0')
    expect(within(form).queryByRole('tooltip')).toBeNull()
    await userEvent.hover(lod)
    expect((await within(form).findByRole('tooltip')).textContent).toMatch(/0\.5, with ng\/mL as the unit/)
    expect(within(form).getAllByRole('tooltip')).toHaveLength(1)   // one balloon, not two
    expect(form.querySelectorAll('[title]')).toHaveLength(0)
    await userEvent.unhover(lod)
    expect(within(form).queryByRole('tooltip')).toBeNull()
    lod.focus()
    expect(await within(form).findByRole('tooltip')).toBeTruthy()
  })

  it('"Other" as source kind without its basis leaves the entry a draft', async () => {
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
    await userEvent.type(within(form).getByLabelText('Measurement principle'), 'sandwich ELISA')
    await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'other')
    await userEvent.type(within(form).getByLabelText('DOI'), '10.1000/abc')
    await userEvent.click(await within(form).findByLabelText(/KE 398/))
    expect(within(form).getByTestId('entry-status').textContent).toMatch(/draft until it has: source/)
  })

  it('shows the server refusal', async () => {
    post.mockRejectedValue({ response: { status: 400, data: { detail: 'The DOI is not in the form 10.xxxx/yyyy' } } })
    const form = await openForm()
    await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
  await userEvent.type(within(form).getByLabelText('Measurement principle'), 'sandwich ELISA')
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

  it('an extracted row shows no visibility pill and no user badge', async () => {
    serve([{ ...MINE, origin: 'extracted', visibility: 'catalogue', own: undefined }])
    render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
    const row = await screen.findByTestId('method-row')
    expect(within(row).queryByTestId('visibility-badge')).toBeNull()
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
    expect(screen.getByTestId('visibility-badge').textContent).toBe('All users')
  })
})

const UNITS = {
  groups: [{ id: 'mass_concentration', label: 'Concentration, mass per volume' },
           { id: 'time', label: 'Time' }, { id: 'percent_ratio', label: 'Percent, ratio, fold' }],
  units: [
    { ucum: 'ng/mL', label: 'ng/mL', uo: 'UO:0000275', group: 'mass_concentration' },
    { ucum: 'h', label: 'h', uo: 'UO:0000032', group: 'time' },
    { ucum: '{fold}', label: 'fold', uo: '', group: 'percent_ratio' }],
  fields: { lod_unit: ['mass_concentration'], loq_unit: ['mass_concentration'],
            uloq_unit: ['mass_concentration'], dynamic_range_unit: ['mass_concentration'],
            readout_unit: null },
  readout_scales: ['ratio', 'ordinal'],
  readout_bases: ['absolute', 'relative_to_control', 'other'],
}

async function openFormWithUnits() {
  serve()
  const base = get.getMockImplementation() as (url: string) => Promise<unknown>
  get.mockImplementation((url: string) =>
    url === '/api/catalogue/units' ? Promise.resolve({ data: UNITS }) : base(url))
  render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
  await userEvent.click(await screen.findByRole('button', { name: 'Add a method' }))
  const form = await screen.findByRole('form', { name: 'Add a method' })
  await within(form).findAllByRole('option', { name: /ng\/mL · ng\/mL · UO:0000275/ })
  return form
}

async function fillRequired(form: HTMLElement) {
  await userEvent.type(within(form).getByLabelText('Name of the method'), 'My ELISA')
  await userEvent.type(within(form).getByLabelText('Measurement principle'), 'sandwich ELISA')
  await userEvent.selectOptions(within(form).getByLabelText('Source kind'), 'none')
  await userEvent.click(await within(form).findByLabelText(/KE 398/))
}

describe('units', () => {
  it('offers a unit list beside each number, filtered to the dimensions the field takes', async () => {
    const form = await openFormWithUnits()
    const lod = within(form).getByLabelText('Limit of detection unit')
    expect(within(lod).getAllByRole('option').map((o) => o.textContent)).toEqual(
      ['Not recorded', 'ng/mL · ng/mL · UO:0000275', 'Other unit (free text)'])   // no time unit
    const readout = within(form).getByLabelText('Readout unit')
    expect(within(readout).getByRole('option', { name: /fold · \{fold\} · no UO term/ })).toBeTruthy()
    expect(within(readout).getByRole('option', { name: /^h · h · UO:0000032/ })).toBeTruthy()
    // Grouped by dimension, and searchable.
    expect(within(readout).getAllByRole('group').map((g) => g.getAttribute('label'))).toEqual(
      ['Concentration, mass per volume', 'Time', 'Percent, ratio, fold'])
    await userEvent.type(within(form).getByLabelText('Search units for readout'), 'fold')
    expect(within(readout).queryByRole('option', { name: /^h · h/ })).toBeNull()
    expect(within(readout).getByRole('option', { name: /fold · \{fold\}/ })).toBeTruthy()
  })

  it('sends the chosen unit code, the scale and the basis', async () => {
    const form = await openFormWithUnits()
    await fillRequired(form)
    await userEvent.type(within(form).getByLabelText('Limit of detection'), '0.4')
    await userEvent.selectOptions(within(form).getByLabelText('Limit of detection unit'), 'ng/mL')
    await userEvent.selectOptions(within(form).getByLabelText('Readout unit'), '{fold}')
    await userEvent.selectOptions(within(form).getByLabelText('Readout scale'), 'ratio')
    await userEvent.selectOptions(within(form).getByLabelText('Readout basis'), 'relative_to_control')
    await userEvent.type(within(form).getByLabelText('Readout basis note'), 'fold of vehicle')
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({
      limit_of_detection: '0.4', lod_unit: 'ng/mL', lod_unit_free: false,
      readout_unit: '{fold}', readout_unit_free: false, readout_scale: 'ratio',
      readout_basis: 'relative_to_control', readout_basis_note: 'fold of vehicle',
      loq_unit: '', loq_unit_free: false })
  })

  it('sends the performance basis, the method details and the domain match', async () => {
    const form = await openFormWithUnits()
    await fillRequired(form)
    await userEvent.selectOptions(within(form).getByLabelText('Basis of the limit of detection'),
      'manufacturer_stated')
    await userEvent.type(within(form).getByLabelText('Interference'), 'biotin')
    await userEvent.type(within(form).getByLabelText('Intra-assay precision (CV)'), 'CV 4% (n=10)')
    await userEvent.type(within(form).getByLabelText('Test guideline number'), '442D')
    await userEvent.type(within(form).getByLabelText('Demonstrated in taxon'), 'Rattus norvegicus')
    await userEvent.selectOptions(within(form).getByLabelText('Domain match'), 'mismatch')
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({
      lod_basis: 'manufacturer_stated', interference_note: 'biotin',
      precision_intra_assay: 'CV 4% (n=10)', tg_number: '442D',
      demonstrated_taxon: 'Rattus norvegicus', domain_match: 'mismatch' })
  })

  it('keeps an unlisted unit as free text and flags it', async () => {
    const form = await openFormWithUnits()
    await fillRequired(form)
    await userEvent.selectOptions(within(form).getByLabelText('Limit of detection unit'),
      'Other unit (free text)')
    expect(within(form).getByText(/Saved as free text and flagged/)).toBeTruthy()
    await userEvent.type(within(form).getByLabelText('Free-text unit for limit of detection'),
      'ug per 10^6 cells')
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({
      lod_unit: 'ug per 10^6 cells', lod_unit_free: true })
  })

  it('has one "?" for the unit picker and no title attribute', async () => {
    const form = await openFormWithUnits()
    const help = within(form).getByLabelText('Help: Limit of detection unit')
    await userEvent.hover(help)
    expect((await within(form).findByRole('tooltip')).textContent).toMatch(/UCUM code/)
    expect(within(form).getAllByRole('tooltip')).toHaveLength(1)
    expect(form.querySelectorAll('[title]')).toHaveLength(0)
  })

  it('refills the unit and the free-text flag when editing', async () => {
    const mine = { ...MINE, limit_of_detection: '3', lod_unit: 'furlongs', lod_unit_free: true,
                   loq_unit: 'ng/mL', loq_unit_free: false }
    serve([mine])
    const base = get.getMockImplementation() as (url: string) => Promise<unknown>
    get.mockImplementation((url: string) =>
      url === '/api/catalogue/units' ? Promise.resolve({ data: UNITS }) : base(url))
    render(<MethodsPanel methodId="PMO00001" onOpen={() => undefined} onClose={() => undefined} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Edit or share' }))
    const form = await screen.findByRole('form', { name: 'Edit a method' })
    expect((within(form).getByLabelText('Free-text unit for limit of detection') as HTMLInputElement).value)
      .toBe('furlongs')
    await waitFor(() => expect((within(form).getByLabelText('Limit of quantification unit') as HTMLSelectElement).value)
      .toBe('ng/mL'))
  })
})

describe('protocol reference (sop)', () => {
  it('sends the reference typed, and refills it when editing', async () => {
    const form = await openFormWithUnits()
    await fillRequired(form)
    await userEvent.type(within(form).getByLabelText('Protocol reference (SOP)'),
      '10.17504/protocols.io.abc123')
    await userEvent.type(within(form).getByLabelText('Assay term id (OBI or BAO)'), 'OBI:0000070')
    await userEvent.click(within(form).getByRole('button', { name: 'Add method' }))
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1))
    expect(post.mock.calls[0][1]).toMatchObject({
      sop_reference: '10.17504/protocols.io.abc123', assay_term_id: 'OBI:0000070' })
  })

  it('shows the stored reference in the edit form', async () => {
    serve([MINE])
    const base = get.getMockImplementation() as (url: string) => Promise<unknown>
    get.mockImplementation((url: string) =>
      url.startsWith('/api/catalogue/methods/')
        ? Promise.resolve({ data: { method: MINE, missing_required: [], test_systems: [],
            references: [{ source_id: 's1', role: 'sop', locator: '', title: 'DB-ALM Protocol n° 115' }],
            links: MINE.links, provenance: [], can_change: true } })
        : base(url))
    render(<MethodsPanel methodId="PMO00001" onOpen={() => undefined} onClose={() => undefined} />)
    expect(await screen.findByText(/Protocol · DB-ALM Protocol n° 115/)).toBeTruthy()
    await userEvent.click(await screen.findByRole('button', { name: 'Edit or share' }))
    const form = await screen.findByRole('form', { name: 'Edit a method' })
    expect((within(form).getByLabelText('Protocol reference (SOP)') as HTMLInputElement).value)
      .toBe('DB-ALM Protocol n° 115')
  })
})
