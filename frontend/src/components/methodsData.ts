/**
 * The Methods tab's data shapes and its export.
 *
 * The server has already cut every quote for this reader (QL-1, the licence
 * rule), so an export built from what the screen holds carries nothing the
 * screen did not show.
 */

import { UNIT_ROWS } from './unitsData'

export interface MethodLink {
  ke_id: string
  ke_title: string
  ke_level: string
  relation: string
  polarity: string
  relevance: string
  /** True when the method measures a stand-in for the key event. */
  proxy_for_effect?: boolean
  status: string
  direction: string
}

/** The Methods2AOP "Endpoint Relationship" of a link: direct, indirect or proxy. */
export function endpointRelationship(l: Pick<MethodLink, 'relevance' | 'proxy_for_effect'>): string {
  if (l.proxy_for_effect) return 'proxy'
  return l.relevance === 'direct' || l.relevance === 'indirect' ? l.relevance : 'unrated'
}

export interface Attribution { credit: string; adaptation: string }

/** A stored paragraph id ("§12") shown as a plain word ("paragraph 12"). */
export const paragraphLabel = (id: string): string => id.replace(/^§\s*/, 'paragraph ')

/** The quote behind one extracted detail (catalogue phase 3). */
export interface FieldQuote { value: string; quote: string; paragraph_id: string }

export interface MethodRow {
  id: string
  public_id: string
  title: string
  description: string
  method_kind: string
  study_type: string | null
  detection_technology: string | null
  instrument?: string | null
  limit_of_detection?: string | null
  limit_of_quantification?: string | null
  /** Units are UCUM codes from the server's list, or flagged free text. Empty reads as "unit not recorded". */
  lod_unit?: string
  lod_unit_free?: boolean
  lod_unit_uo?: string
  loq_unit?: string
  loq_unit_free?: boolean
  loq_unit_uo?: string
  uloq?: string
  uloq_unit?: string
  uloq_unit_free?: boolean
  uloq_unit_uo?: string
  dynamic_range?: string
  dynamic_range_unit?: string
  dynamic_range_unit_free?: boolean
  dynamic_range_unit_uo?: string
  readout_unit?: string
  readout_unit_free?: boolean
  readout_unit_uo?: string
  readout_scale?: string
  readout_basis?: string
  readout_basis_note?: string
  controls?: string | null
  lod_basis?: string
  loq_basis?: string
  uloq_basis?: string
  saturation_note?: string
  interference_note?: string
  applicability_domain?: string
  precision_intra_assay?: string
  precision_inter_assay?: string
  tg_number?: string
  tg_version?: string
  gd_number?: string
  demonstrated_taxon?: string
  window_of_sensitivity?: string
  method_type?: string
  complexity_level?: string
  assay_term_id?: string
  assay_term_label?: string
  /** The extraction prompt generation the row was read under; 0 or absent when never extracted. */
  extraction_version?: number
  domain_match?: string
  validation_state?: string | null
  measurement_principle?: string | null
  analyte?: string | null
  sample_matrix?: string | null
  /** Shown in the provenance panel only (D7). */
  extractor_confidence?: string | null
  field_quotes?: Record<string, FieldQuote>
  endpoint: string
  endpoint_free_text?: string | null
  test_system: string
  test_guideline: string | null
  authority: string
  share_state?: string
  quote: string
  paragraph_id: string
  source_pmcid?: string | null
  source_pmid?: string | null
  source_doi?: string | null
  source_licence?: string
  seed_key?: string | null
  /** extracted | seeded | user_entered. A user-entered row is the user's own statement. */
  origin?: string
  /** catalogue (governed by the key-event rules) | private | projects | platform. */
  visibility?: string
  /** True for the author of a user-entered row; absent otherwise. */
  own?: boolean
  source_kind?: string | null
  source_url?: string | null
  source_basis?: string | null
  contribution_licence?: string | null
  licence_consent?: boolean
  /** draft until the required fields are filled; every other method is complete */
  entry_status?: string
  attribution?: Attribution
  links: MethodLink[]
}

export interface Facets { levels: string[]; method_kinds: string[]; study_types: string[] }

export interface ReferenceMethod {
  id: string
  public_id: string
  title: string
  description: string
  study_type: string | null
  detection_technology: string | null
  test_guideline: string | null
  endpoint: string
  locator: string
  authority: string
}

/** A draft waiting for a reviewer, with what the reviewer needs to decide. */
export interface Proposal {
  method: MethodRow
  field_quotes: Record<string, FieldQuote>
  missing_required: string[]
  source_licence: string
  links: (MethodLink & { quote: string; paragraph_id: string })[]
}

export type CoverageState = 'covered' | 'proposed_only' | 'gap'

export interface CoverageKe {
  ke_id: string
  title: string
  level: string
  aops: string[]
  methods: number
  drafts: number
  state: CoverageState
}

export interface Coverage {
  key_events: CoverageKe[]
  levels: { level: string; key_events: number; covered: number; proposed_only: number; gap: number }[]
  totals: { key_events: number; covered: number; proposed_only: number; gap: number }
}

/** Words, not colour alone: a state is always printed. */
export const COVERAGE_LABEL: Record<CoverageState, string> = {
  covered: 'Method on record',
  proposed_only: 'Drafts only, none accepted',
  gap: 'No method on record',
}

/** The details an extraction reads from a paper, as a reviewer sees them. */
export const FIELD_LABEL: Record<string, string> = {
  measurement_principle: 'Measurement principle', analyte: 'Analyte',
  sample_matrix: 'Sample matrix', limit_of_detection: 'Limit of detection',
  limit_of_quantification: 'Limit of quantification', controls: 'Controls the method requires',
  test_guideline: 'Study Test Guideline',
  window_of_sensitivity: 'Window of sensitivity',
  lod_basis: 'Basis of the limit of detection', loq_basis: 'Basis of the limit of quantification',
  uloq_basis: 'Basis of the upper limit of quantification',
  saturation_note: 'Saturation or hook effect', interference_note: 'Interference',
  applicability_domain: 'Applicability domain',
  precision_intra_assay: 'Intra-assay precision (CV)', precision_inter_assay: 'Inter-assay precision (CV)',
  tg_number: 'Test guideline number', demonstrated_taxon: 'Demonstrated in taxon',
  lod_unit: 'Unit of the limit of detection', loq_unit: 'Unit of the limit of quantification',
  uloq: 'Upper limit of quantification', uloq_unit: 'Unit of the upper limit of quantification',
  dynamic_range: 'Dynamic range', dynamic_range_unit: 'Unit of the dynamic range',
  readout_unit: 'Readout unit',
}

export const AUTHORITY_LABEL: Record<string, string> = {
  aopwiki_authoritative: 'AOP-Wiki authority',
  ponder_curated: 'Curated by a named person',
  ponder_proposed: 'Entered, not yet checked',
  ponder_llm_proposed: 'Draft: proposed by a model, not confirmed',
}

/** How a limit was obtained. The server holds the closed list; these are the words shown. */
export const PERFORMANCE_BASIS_OPTIONS: [string, string][] = [
  ['determined_here', 'Determined in the source'], ['cited_from_source', 'Cited from another source'],
  ['manufacturer_stated', 'Stated by the manufacturer'],
]

/** Whether the taxon the method was shown in matches the key event's. A person sets it. */
export const DOMAIN_MATCH_OPTIONS: [string, string][] = [
  ['match', 'Matches the key event'], ['mismatch', 'Does not match the key event'],
  ['unknown', 'Unknown'],
]

/** Text details of a method beyond the limits, shown and typed as plain text. */
export const DETAIL_FIELDS: [keyof MethodRow, string][] = [
  ['saturation_note', 'Saturation or hook effect'], ['interference_note', 'Interference'],
  ['applicability_domain', 'Applicability domain'],
  ['precision_intra_assay', 'Intra-assay precision (CV)'],
  ['precision_inter_assay', 'Inter-assay precision (CV)'],
  ['tg_number', 'Test guideline number'], ['tg_version', 'Guideline year or version'],
  ['gd_number', 'Guidance document number'], ['demonstrated_taxon', 'Demonstrated in taxon'],
  ['window_of_sensitivity', 'Window of sensitivity'],
  ['method_type', 'Method type'], ['complexity_level', 'Complexity level'],
  ['assay_term_id', 'Assay term id (OBI or BAO)'], ['assay_term_label', 'Assay term label'],
]

/** Fields an extraction fills from a quote. An empty one is "not stated" once extraction ran. */
export const EXTRACTED_FIELDS: ReadonlySet<string> = new Set([
  'limit_of_detection', 'limit_of_quantification', 'uloq', 'dynamic_range', 'controls',
  'saturation_note', 'interference_note', 'applicability_domain', 'precision_intra_assay',
  'precision_inter_assay', 'tg_number', 'demonstrated_taxon', 'window_of_sensitivity',
])

/**
 * What an empty extracted field says. "Not stated in the source" once an extraction has read the
 * paper (extraction_version above 0); "Not yet extracted" for an extracted row it has not
 * reached; nothing for a hand-entered or seeded row, whose author or source owns the gaps.
 */
export function absenceText(r: Pick<MethodRow, 'extraction_version' | 'origin'>): string | null {
  if ((r.extraction_version ?? 0) > 0) return 'Not stated in the source'
  return r.origin === 'extracted' ? 'Not yet extracted' : null
}

/** The closed list a user picks a validation state from. */
export const VALIDATION_OPTIONS: [string, string][] = [
  ['oecd_tg', 'OECD test guideline'], ['iso_or_cen', 'ISO or CEN standard'],
  ['validated_not_tg', 'Validated, not a test guideline'], ['published_method', 'Published method'],
  ['single_use', 'Used in one laboratory only'], ['unknown', 'Unknown'],
]

export const SOURCE_KIND_OPTIONS: [string, string][] = [
  ['publication', 'Publication'], ['in_house_sop', 'In-house SOP'],
  ['vendor', 'Vendor protocol'], ['other', 'Other (describe in Basis)'], ['none', 'None stated'],
]

export const VISIBILITY_LABEL: Record<string, string> = {
  catalogue: 'Catalogue', private: 'Private', projects: 'Shared with projects',
  platform: 'All users',
}

/** The licence a user grants on text shared with all users. */
export const CONTRIBUTION_LICENCE = 'CC BY 4.0'

export const isUserEntered = (r: { origin?: string }) => r.origin === 'user_entered'

export const isDraft = (authority: string) => authority === 'ponder_llm_proposed'

/** Per unit column the export carries the stored unit, its UO id and the free-text flag. */
const UNIT_COLUMNS: [string, (r: MethodRow) => string][] = UNIT_ROWS.flatMap(({ unit }) => [
  [unit, (r: MethodRow) => r[unit] || ''] as [string, (r: MethodRow) => string],
  [`${unit}_uo`, (r: MethodRow) => r[`${unit}_uo` as const] || ''] as [string, (r: MethodRow) => string],
  [`${unit}_free`, (r: MethodRow) => (r[`${unit}_free` as const] ? 'true' : 'false')] as [string, (r: MethodRow) => string],
])

const COLUMNS: [string, (r: MethodRow) => string][] = [
  ['public_id', (r) => r.public_id],
  ['title', (r) => r.title],
  ['study_type', (r) => r.study_type || ''],
  ['method_kind', (r) => r.method_kind],
  ['detection_technology', (r) => r.detection_technology || ''],
  ['endpoint', (r) => r.endpoint_free_text || r.endpoint],
  ['test_system', (r) => r.test_system],
  ['test_guideline', (r) => r.test_guideline || ''],
  ['measurement_principle', (r) => r.measurement_principle || ''],
  ['analyte', (r) => r.analyte || ''],
  ['sample_matrix', (r) => r.sample_matrix || ''],
  ['limit_of_detection', (r) => r.limit_of_detection || ''],
  ['limit_of_quantification', (r) => r.limit_of_quantification || ''],
  ['uloq', (r) => r.uloq || ''],
  ['dynamic_range', (r) => r.dynamic_range || ''],
  ...UNIT_COLUMNS,
  ['readout_scale', (r) => r.readout_scale || ''],
  ['readout_basis', (r) => r.readout_basis || ''],
  ['readout_basis_note', (r) => r.readout_basis_note || ''],
  ['controls', (r) => r.controls || ''],
  ...(['lod_basis', 'loq_basis', 'uloq_basis', 'domain_match'] as const).map(
    (k): [string, (r: MethodRow) => string] => [k, (r) => r[k] || '']),
  ...DETAIL_FIELDS.map((([k]): [string, (r: MethodRow) => string] => [k, (r) => String(r[k] ?? '')])),
  ['validation_state', (r) => r.validation_state || ''],
  ['key_events', (r) => r.links.map((l) => l.ke_id).join('; ')],
  ['endpoint_relationship', (r) => r.links.map((l) => `${l.ke_id}:${endpointRelationship(l)}`).join('; ')],
  ['authority', (r) => r.authority],
  ['origin', (r) => r.origin || ''],
  ['source', (r) => r.source_doi || r.source_pmcid || r.source_pmid || ''],
  ['source_licence', (r) => r.source_licence || ''],
  ['quote', (r) => r.quote],
  ['attribution', (r) => r.attribution ? `${r.attribution.credit} ${r.attribution.adaptation}` : ''],
]

/** One CSV cell. A leading = + - or @ is neutralised so a spreadsheet does not
 *  read a method's text as a formula. */
function cell(value: string): string {
  const safe = /^[=+\-@]/.test(value) ? `'${value}` : value
  return `"${safe.replace(/"/g, '""')}"`
}

export function toCsv(rows: MethodRow[]): string {
  const head = COLUMNS.map(([name]) => name).join(',')
  const body = rows.map((r) => COLUMNS.map(([, get]) => cell(get(r))).join(','))
  return [head, ...body].join('\r\n') + '\r\n'
}

export function toJson(rows: MethodRow[]): string {
  return JSON.stringify({ methods: rows }, null, 2)
}

/** Save text as a file. Only called from a click. */
export function download(filename: string, text: string, mime: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: `${mime};charset=utf-8` }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
