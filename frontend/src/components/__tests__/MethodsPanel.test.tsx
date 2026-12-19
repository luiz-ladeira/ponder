/**
 * The Methods tab (phase 1): render, filter, empty state, keyboard, detail,
 * the hash route, the project section and the export.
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
import Console from '../Console'
import MethodsPanel from '../MethodsPanel'
import ProjectMethods from '../ProjectMethods'
import { toCsv, toJson, type MethodRow } from '../methodsData'
import { forgetUnits } from '../unitsData'
import type { SessionState, User } from '../../session'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

const ATTRIBUTION = {
  credit: 'Methods2AOP Extended Data (Karmaus et al.), doi:10.5281/zenodo.18400991, CC BY 4.0.',
  adaptation: 'Adapted by Ponder: workbook cells mapped to catalogue columns.',
}

function method(over: Partial<MethodRow> = {}): MethodRow {
  return {
    id: 'm1', public_id: 'PM00001A', title: 'hCLAT assay', description: 'Reads CD86.',
    method_kind: 'assay', study_type: 'in vitro', detection_technology: 'flow cytometry',
    endpoint: 'CD86 expression', test_system: 'THP-1', test_guideline: 'OECD TG 442E',
    authority: 'ponder_curated', quote: 'A short quote.', paragraph_id: 'methods2aop:x',
    source_licence: 'CC-BY-4.0', seed_key: 'methods2aop:hCLAT', attribution: ATTRIBUTION,
    links: [{ ke_id: '398', ke_title: 'Cell activation', ke_level: 'Cellular', relation: 'measures',
              polarity: 'supports', relevance: 'indirect', status: 'confirmed', direction: 'increased' }],
    ...over,
  }
}

function serve(rows: MethodRow[] = [method()]) {
  get.mockImplementation((url: string) => {
    if (url === '/api/projects') return Promise.resolve({ data: { projects: [] } })
    if (url === '/api/evaluations') return Promise.resolve({ data: [] })
    if (url === '/api/catalogue/explore') {
      return Promise.resolve({ data: {
        methods: rows, total: rows.length,
        facets: { levels: ['Cellular'], method_kinds: ['assay'], study_types: ['in vitro'] } } })
    }
    if (url.startsWith('/api/catalogue/methods/')) {
      return Promise.resolve({ data: {
        method: rows[0], missing_required: [], test_systems: [], references: [],
        links: rows[0]?.links ?? [], provenance: [{ id: 'p1', activity: 'seed', agent: 'seed', generated_at: '', note: '' }] } })
    }
    return Promise.resolve({ data: {} })
  })
}

beforeEach(() => { forgetUnits(); get.mockReset(); window.location.hash = '' })

describe('the Methods tab', () => {
  it('lists the methods with their attribution and no separate reference list', async () => {
    serve()
    render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
    const row = await screen.findByTestId('method-row')
    expect(within(row).getByText('hCLAT assay')).toBeTruthy()
    expect(within(row).getByText('KE 398')).toBeTruthy()
    expect(within(row).getByTestId('authority-badge').textContent).toMatch(/Curated by a named person/)
    expect(within(row).getByTestId('attribution').textContent)
      .toMatch(/CC BY 4\.0[\s\S]*Adapted by Ponder/)
    // The Methods2AOP reference list is gone: its content sits in the catalogue rows.
    expect(screen.queryByTestId('reference-row')).toBeNull()
    expect(screen.queryByText(/Methods2AOP reference methods/)).toBeNull()
  })

  it('says the list is empty until a key event is assessed', async () => {
    serve([])
    render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
    expect((await screen.findByTestId('methods-empty')).textContent)
      .toMatch(/appears here once a project you belong to has assessed it/)
    expect((screen.getByRole('button', { name: 'Export CSV' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('gives every filter a bound label and sends the filter to the server', async () => {
    serve()
    const user = userEvent.setup()
    render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
    await screen.findByTestId('method-row')
    for (const name of ['Key event (id or title)', 'Level of organisation', 'Test system',
                        'Method type', 'Study type', 'Has a test guideline']) {
      expect(screen.getByLabelText(name)).toBeTruthy()
    }
    await user.type(screen.getByLabelText('Key event (id or title)'), '398')
    await user.selectOptions(screen.getByLabelText('Level of organisation'), 'Cellular')
    await user.click(screen.getByLabelText('Has a test guideline'))
    await waitFor(() => {
      const calls = get.mock.calls.filter((c) => c[0] === '/api/catalogue/explore')
      expect(calls[calls.length - 1][1].params).toEqual({ ke: '398', level: 'Cellular', guideline: true })
    })
  })

  it('says no method matches when a filter finds nothing', async () => {
    serve([])
    const user = userEvent.setup()
    render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
    await user.type(await screen.findByLabelText('Test system'), 'zebrafish')
    expect((await screen.findByText('No method matches these filters.'))).toBeTruthy()
  })

  it('opens a method from the keyboard', async () => {
    serve()
    const onOpen = vi.fn()
    const user = userEvent.setup()
    render(<MethodsPanel methodId="" onOpen={onOpen} onClose={() => undefined} />)
    const open = await screen.findByRole('button', { name: 'hCLAT assay' })
    open.focus()
    await user.keyboard('{Enter}')
    expect(onOpen).toHaveBeenCalledWith('PM00001A')
  })

  it('shows a method in full, with its key events, and goes back', async () => {
    serve([method({ limit_of_detection: '0.4 ng/mL', limit_of_quantification: '1.2 ng/mL',
                   controls: 'Vehicle and blank', validation_state: 'Validated' })])
    const onClose = vi.fn()
    const user = userEvent.setup()
    // A pasted link has no page behind it, so back leads to the list.
    vi.spyOn(window.history, 'length', 'get').mockReturnValue(1)
    render(<MethodsPanel methodId="PM00001A" onOpen={() => undefined} onClose={onClose} />)
    expect(await screen.findByRole('heading', { name: 'hCLAT assay' })).toBeTruthy()
    expect(get).toHaveBeenCalledWith('/api/catalogue/methods/PM00001A')
    expect(screen.getByText(/KE 398 · Cell activation/)).toBeTruthy()
    expect(screen.getByText('A short quote.')).toBeTruthy()
    for (const label of ['Limit of detection', 'Limit of quantification', 'Controls the method requires',
                         'Validation state']) expect(screen.getByText(label)).toBeTruthy()
    expect(screen.getByText('0.4 ng/mL')).toBeTruthy()
    expect(screen.getByTestId('attribution').textContent).toMatch(/Adapted by Ponder/)
    await user.click(screen.getByRole('button', { name: /All methods/ }))
    expect(onClose).toHaveBeenCalled()
  })

  it('marks a model-drafted row as a draft in words', async () => {
    serve([method({ authority: 'ponder_llm_proposed', seed_key: null, attribution: undefined })])
    render(<MethodsPanel methodId="" onOpen={() => undefined} onClose={() => undefined} />)
    expect((await screen.findByTestId('authority-badge')).textContent).toMatch(/^Draft/)
  })
})

describe('units in the method view', () => {
  const UNITS = { groups: [], fields: {}, readout_scales: [], readout_bases: [],
    units: [{ ucum: 'ng/mL', label: 'ng/mL', uo: 'UO:0000275', group: 'mass_concentration' }] }
  function serveUnits(row: MethodRow) {
    serve([row])
    const base = get.getMockImplementation() as (url: string) => Promise<unknown>
    get.mockImplementation((url: string) =>
      url === '/api/catalogue/units' ? Promise.resolve({ data: UNITS }) : base(url))
  }

  it('shows a value with its unit, the UO id as a link, and a marker for free text', async () => {
    serveUnits(method({
      limit_of_detection: '0.4', lod_unit: 'ng/mL', lod_unit_uo: 'UO:0000275',
      limit_of_quantification: '3', loq_unit: 'ug per 10^6 cells', loq_unit_free: true,
      readout_unit: 'ng/mL', readout_unit_uo: 'UO:0000275', readout_scale: 'ratio',
      readout_basis: 'relative_to_control', readout_basis_note: 'fold of vehicle' }))
    render(<MethodsPanel methodId="PM00001A" onOpen={() => undefined} onClose={() => undefined} />)
    expect(await screen.findByRole('heading', { name: 'hCLAT assay' })).toBeTruthy()
    const links = await screen.findAllByRole('link', { name: 'UO:0000275' })
    expect(links[0].getAttribute('href')).toBe('http://purl.obolibrary.org/obo/UO_0000275')
    expect(screen.getByText('ug per 10^6 cells')).toBeTruthy()
    expect(screen.getByText('free-text unit')).toBeTruthy()
    expect(screen.getByText('Ratio (true zero)')).toBeTruthy()
    expect(screen.getByText('Relative to a control: fold of vehicle')).toBeTruthy()
    expect(screen.queryByText('unit not recorded')).toBeNull()
  })

  it('shows the basis, the precision, the guideline number and the domain match, and exports them', async () => {
    const row = method({ lod_basis: 'cited_from_source', precision_inter_assay: 'CV 8% (n=5)',
                         interference_note: 'biotin', tg_number: '442D', demonstrated_taxon: 'rat',
                         domain_match: 'mismatch',
                         field_quotes: { interference_note: { value: 'biotin', quote: 'Biotin interfered.',
                                                              paragraph_id: '§3' } } })
    serveUnits(row)
    render(<MethodsPanel methodId="PM00001A" onOpen={() => undefined} onClose={() => undefined} />)
    expect(await screen.findByText('Cited from another source')).toBeTruthy()
    for (const text of ['CV 8% (n=5)', '442D', 'Does not match the key event']) {
      expect(screen.getByText(text)).toBeTruthy()
    }
    expect(screen.getByText('Biotin interfered.', { exact: false })).toBeTruthy()
    const [head, line] = toCsv([row]).trim().split('\r\n')
    for (const col of ['lod_basis', 'precision_inter_assay', 'tg_number', 'gd_number', 'domain_match']) {
      expect(head.split(',')).toContain(col)
    }
    expect(line).toContain('"cited_from_source"')
  })

  it('says "unit not recorded" for a row that has a value and no unit', async () => {
    serveUnits(method({ limit_of_detection: '0.4 ng/mL' }))
    render(<MethodsPanel methodId="PM00001A" onOpen={() => undefined} onClose={() => undefined} />)
    expect(await screen.findByText('unit not recorded')).toBeTruthy()
    expect(screen.getByText('0.4 ng/mL')).toBeTruthy()
  })

  it('exports the units, their UO ids and the free-text flag', () => {
    const row = method({ lod_unit: 'ng/mL', lod_unit_uo: 'UO:0000275', readout_scale: 'ratio',
                         readout_unit: 'bananas', readout_unit_free: true })
    const [head, line] = toCsv([row]).trim().split('\r\n')
    for (const col of ['lod_unit', 'lod_unit_uo', 'lod_unit_free', 'uloq', 'dynamic_range_unit',
                       'readout_unit_free', 'readout_scale', 'readout_basis_note']) {
      expect(head.split(',')).toContain(col)
    }
    expect(line).toContain('"UO:0000275"')
    expect(line).toContain('"bananas","","true"')
    expect(JSON.parse(toJson([row])).methods[0].lod_unit_uo).toBe('UO:0000275')
  })
})

describe('the export', () => {
  it('writes a CSV with authority, licence and attribution, and defuses formulas', () => {
    const csv = toCsv([method({ title: '=HYPERLINK("x")', quote: 'say "hi"' })])
    const [head, line] = csv.trim().split('\r\n')
    expect(head).toContain('authority')
    expect(head).toContain('source_licence')
    expect(head).toContain('attribution')
    expect(line).toContain(`"'=HYPERLINK(""x"")"`)
    expect(line).toContain('"say ""hi"""')
    expect(line).toContain('CC-BY-4.0')
    expect(line).toContain('Adapted by Ponder')
    expect(line).toContain('"398"')
  })
})

describe('inside the console', () => {
  const USER: User = {
    id: 'u-7', name: 'M. Example', email: 'm@example.test', affiliation: '',
    role: 'user', must_change_password: false, memberships: [],
  }
  const session: SessionState = {
    loading: false, authEnabled: true, user: USER, projects: [], activeProject: null,
    rights: 'full', signedIn: true, matrix: null, may: () => true, isAdmin: false,
    setProject: () => undefined, refresh: async () => undefined, signOut: async () => undefined,
  }

  it('offers Methods to a user who is not an administrator', async () => {
    serve()
    const user = userEvent.setup()
    render(<Console session={session} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    await user.click(screen.getByRole('button', { name: 'Methods' }))
    expect(await screen.findByTestId('method-row')).toBeTruthy()
  })

  it('opens the method named in the hash', async () => {
    serve()
    window.location.hash = '#/console/methods/PM00001A'
    render(<Console session={session} onOpenProject={() => undefined} onOpenEvaluation={() => undefined} />)
    expect(await screen.findByRole('heading', { name: 'hCLAT assay' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Methods' }).getAttribute('aria-current')).toBe('page')
  })
})

describe('the project section', () => {
  it('lists methods under each assessed key event and names the gap', async () => {
    get.mockResolvedValue({ data: { key_events: [
      { ke_id: '398', title: 'Cell activation', level: 'Cellular',
        methods: [{ ...method(), link: method().links[0] }] },
      { ke_id: '5', title: 'Other event', level: 'Tissue', methods: [] },
    ] } })
    const onOpenMethod = vi.fn()
    const user = userEvent.setup()
    render(<ProjectMethods projectId="p1" onOpenMethod={onOpenMethod} />)
    const groups = await screen.findAllByTestId('project-ke-methods')
    expect(groups).toHaveLength(2)
    expect(get).toHaveBeenCalledWith('/api/catalogue/projects/p1/methods')
    expect(within(groups[1]).getByText('No method on record.')).toBeTruthy()
    await user.click(within(groups[0]).getByRole('button', { name: 'hCLAT assay' }))
    expect(onOpenMethod).toHaveBeenCalledWith('PM00001A')
  })

  it('says so when the project has assessed nothing', async () => {
    get.mockResolvedValue({ data: { key_events: [] } })
    render(<ProjectMethods projectId="p1" />)
    expect(await screen.findByText(/No key event has been assessed in this project yet/)).toBeTruthy()
  })
})

describe('absent details and the quantification limits', () => {
  const open = async (row: MethodRow) => {
    serve([row])
    render(<MethodsPanel methodId="PM00001A" onOpen={() => undefined} onClose={() => undefined} />)
    expect(await screen.findByRole('heading', { name: 'hCLAT assay' })).toBeTruthy()
  }

  it('says "not stated in the source" for an empty field once an extraction has read the paper', async () => {
    await open(method({ origin: 'extracted', extraction_version: 5, seed_key: null,
                        attribution: undefined, analyte: 'CD86' }))
    expect(screen.getAllByText('Not stated in the source').length).toBeGreaterThanOrEqual(5)
    expect(screen.queryByText('Not yet extracted')).toBeNull()
  })

  it('says "not yet extracted" for an extracted row no extraction has reached', async () => {
    await open(method({ origin: 'extracted', extraction_version: 0, seed_key: null,
                        attribution: undefined }))
    expect(screen.getAllByText('Not yet extracted').length).toBeGreaterThanOrEqual(5)
    expect(screen.queryByText('Not stated in the source')).toBeNull()
  })

  it('shows nothing for an empty field of a hand-entered or seeded row', async () => {
    await open(method({ origin: 'user_entered', extraction_version: 0 }))
    expect(screen.queryByText('Not stated in the source')).toBeNull()
    expect(screen.queryByText('Not yet extracted')).toBeNull()
  })

  it('never says a person-set field was not stated', async () => {
    await open(method({ origin: 'extracted', extraction_version: 5, seed_key: null, attribution: undefined }))
    const dt = screen.queryByText('Guidance document number')
    expect(dt).toBeNull()                     // a person sets it, so an empty one is simply hidden
  })

  it('shows both quantification limits side by side and never computes a range', async () => {
    await open(method({ limit_of_quantification: '1.5', uloq: '80' }))
    const both = screen.getByTestId('quantification-limits')
    expect(both.textContent).toMatch(/Lower: 1\.5.*Upper: 80/)
    expect(screen.queryByText('Dynamic range')).toBeNull()
    expect(screen.queryByText(/78\.5|53\.3/)).toBeNull()
  })

  it('names the Methods2AOP endpoint relationship and Study Test Guideline', async () => {
    await open(method({ links: [{ ...method().links[0], proxy_for_effect: true }] }))
    expect(screen.getByRole('columnheader', { name: 'Endpoint relationship' })).toBeTruthy()
    expect(screen.getByText('proxy')).toBeTruthy()
    expect(screen.getByText('Study Test Guideline')).toBeTruthy()
  })

  it('exports the endpoint relationship and the new details', () => {
    const row = method({ method_type: 'imaging', assay_term_id: 'OBI:0000070',
                         links: [{ ...method().links[0], relevance: 'direct' }] })
    const [head, line] = toCsv([row]).trim().split('\r\n')
    for (const col of ['endpoint_relationship', 'method_type', 'assay_term_id', 'window_of_sensitivity']) {
      expect(head.split(',')).toContain(col)
    }
    expect(line).toContain('"398:direct"')
  })
})
