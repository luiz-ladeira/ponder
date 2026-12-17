/**
 * The Methods tab's data shapes and its export.
 *
 * The server has already cut every quote for this reader (QL-1, the licence
 * rule), so an export built from what the screen holds carries nothing the
 * screen did not show.
 */

export interface MethodLink {
  ke_id: string
  ke_title: string
  ke_level: string
  relation: string
  polarity: string
  relevance: string
  status: string
  direction: string
}

export interface Attribution { credit: string; adaptation: string }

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
  controls?: string | null
  validation_state?: string | null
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

export const AUTHORITY_LABEL: Record<string, string> = {
  aopwiki_authoritative: 'AOP-Wiki authority',
  ponder_curated: 'Curated by a named person',
  ponder_proposed: 'Entered, not yet checked',
  ponder_llm_proposed: 'Draft: proposed by a model, not confirmed',
}

export const isDraft = (authority: string) => authority === 'ponder_llm_proposed'

const COLUMNS: [string, (r: MethodRow) => string][] = [
  ['public_id', (r) => r.public_id],
  ['title', (r) => r.title],
  ['study_type', (r) => r.study_type || ''],
  ['method_kind', (r) => r.method_kind],
  ['detection_technology', (r) => r.detection_technology || ''],
  ['endpoint', (r) => r.endpoint_free_text || r.endpoint],
  ['test_system', (r) => r.test_system],
  ['test_guideline', (r) => r.test_guideline || ''],
  ['key_events', (r) => r.links.map((l) => l.ke_id).join('; ')],
  ['authority', (r) => r.authority],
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
