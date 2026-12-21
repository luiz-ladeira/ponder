/**
 * The AOP API, exactly as the contract defines it.
 *
 * Every call goes through axios, never a bare fetch: only the request
 * interceptor in session.ts attaches the bearer token, and these are all
 * signed-in routes (P-11 is the same mistake made once already).
 *
 * The record is normalised on arrival — a missing `key_events`, a missing
 * `ker_links` or an absent `essentiality` becomes an empty list or null rather
 * than an exception several components deep. Nothing is invented: a field the
 * backend did not send stays absent, and the view says so.
 */
import axios from 'axios'
import {
  isKnownKerLinkStatus,
  type AopAuthorRequest, type AopEvaluationRecord, type AopEvaluationSummary,
  type AopAnchors, type AopKerLink, type AopKeyEvent, type AopPage, type AopPageSection, type AopPreview,
  type AopStatement, type AopStructurePayload, type BiologicalLevel, type EntityOrigin,
  type DevelopmentStrategyOrigin, type KeAnnotationsBody, type KeLayoutPosition, type KeSearchCandidate,
} from './types'
import { type LevelPlacement } from './lanes'

/**
 * Where an entity came from, when the payload says.
 *
 * Absent means AOP-Wiki: every record served before the authoring routes
 * existed is an AOP-Wiki read, and the backend marks an authored entity
 * explicitly. The guard against getting that wrong is not here but in
 * `links.ts`, which issues no AOP-Wiki URL for an identifier that is not a
 * bare wiki number, whatever the origin field claims.
 */
function originOf(value: unknown): EntityOrigin {
  return value === 'user' ? 'user' : 'aopwiki'
}

function normaliseKeyEvents(raw: unknown): AopKeyEvent[] {
  if (!Array.isArray(raw)) return []
  return raw.map((ke: Partial<AopKeyEvent>, i: number) => ({
    id: String(ke.id ?? ''),
    title: ke.title ?? '',
    short_name: ke.short_name ?? null,
    role: ke.role ?? 'KE',
    level: (ke.level ?? null) as BiologicalLevel | null,
    level_origin: ke.level_origin ?? 'inferred',
    organ_term: ke.organ_term ?? null,
    cell_term: ke.cell_term ?? null,
    order_index: typeof ke.order_index === 'number' ? ke.order_index : i,
    grid_col: typeof ke.grid_col === 'number' ? ke.grid_col : null,
    grid_row: typeof ke.grid_row === 'number' ? ke.grid_row : null,
    origin: originOf(ke.origin),
    aopwiki_ke_id: ke.aopwiki_ke_id ?? null,
    custom_justification: ke.custom_justification ?? null,
    match_offered: ke.match_offered === true,
  }))
}

function normaliseLinks(raw: unknown): AopKerLink[] {
  if (!Array.isArray(raw)) return []
  return raw.map((l: Partial<AopKerLink>, i: number) => ({
    ker_id: String(l.ker_id ?? ''),
    evaluation_id: l.evaluation_id ?? null,
    existing_evaluation_id: l.existing_evaluation_id ?? null,
    order_index: typeof l.order_index === 'number' ? l.order_index : i,
    // NU-07 asked for this default to be confirmed before the pathway made
    // the dash pattern mean adjacency and nothing else, so: a link that
    // arrives without an `adjacency` field is drawn as ADJACENT, which is a
    // claim the record did not make. Every link authored in Ponder states it
    // (the author screen refuses to add one until it does), so the default
    // only applies to backend data that omits the field. It is left as it
    // was and raised as a decision, rather than changed underneath a lane
    // that does not own the type.
    adjacency: l.adjacency ?? 'adjacent',
    feedback_loop: l.feedback_loop === true,
    // A word this frontend does not know is reported as unrecognised, never
    // folded into 'pending': a cancelled or finished relationship shown as
    // 'not assessed' is a false statement about the run.
    status: isKnownKerLinkStatus(l.status) ? l.status : 'unknown',
    status_raw: typeof l.status === 'string' ? l.status : null,
    upstream_ke_id: String(l.upstream_ke_id ?? ''),
    downstream_ke_id: String(l.downstream_ke_id ?? ''),
    crosses_levels: !!l.crosses_levels,
    level_span: typeof l.level_span === 'number' ? l.level_span : 0,
    title: l.title ?? null,
    ratings: l.ratings ?? null,
    non_adjacent_caveat: l.non_adjacent_caveat ?? null,
    origin: originOf(l.origin),
    custom_justification: l.custom_justification ?? null,
    error: l.error ?? null,
  }))
}

export function normaliseRecord(data: Partial<AopEvaluationRecord>): AopEvaluationRecord {
  return {
    ...(data as AopEvaluationRecord),
    key_events: normaliseKeyEvents(data.key_events),
    ker_links: normaliseLinks(data.ker_links),
    aop_topic_results: data.aop_topic_results ?? {},
    essentiality: data.essentiality ?? null,
    progress_log: Array.isArray(data.progress_log) ? data.progress_log : [],
  }
}

/** `GET /aop/{aop_id}/preview` — structure only, nothing assessed. */
export async function fetchAopPreview(aopId: string): Promise<AopPreview> {
  const r = await axios.get(`/api/aop/${encodeURIComponent(aopId)}/preview`)
  return {
    ...r.data,
    aop_id: String(r.data?.aop_id ?? aopId),
    title: r.data?.title ?? '',
    key_events: normaliseKeyEvents(r.data?.key_events),
    ker_links: normaliseLinks(r.data?.ker_links),
  }
}

/** One earlier assembly of the same AOP that the caller may open. */
export interface ExistingAopVersion {
  id: string
  version: number
  created_at: string
}

/**
 * The two outcomes of `POST /aop/evaluate`.
 *
 * A discriminated union, not a record, because the old return type was the
 * bug: a repeat assembly came back as an envelope with no `id`, was typed as
 * a record, and `record.id` was `undefined` at the call site with nothing to
 * say so. Here `.id` exists only after `kind` has been narrowed to
 * 'created'; reading it off the 'existing' case does not compile.
 */
export type AssembleOutcome =
  | { kind: 'created'; record: AopEvaluationRecord }
  | { kind: 'existing'; aopId: string; message: string; versions: ExistingAopVersion[] }

/**
 * `POST /aop/evaluate` — creates the record with every KER link pending, or
 * reports the versions the caller already has (409 `aop_already_assembled`).
 * `forceNew` is the explicit "assemble as a new version" the 409 offers; the
 * new version starts from the AOP-Wiki structure, not from the earlier one's
 * placements.
 */
export async function createAopEvaluation(
  aopId: string, opts: { forceNew?: boolean } = {},
): Promise<AssembleOutcome> {
  try {
    const r = await axios.post('/api/aop/evaluate', {
      aop_id: aopId, ...(opts.forceNew ? { force_new: true } : {}),
    })
    return { kind: 'created', record: normaliseRecord(r.data) }
  } catch (e) {
    const resp = (e as { response?: { status?: number; data?: { detail?: unknown } } })?.response
    const d = resp?.data?.detail as
      { code?: string; message?: string; aop_id?: string; evaluations?: unknown } | undefined
    if (resp?.status === 409 && d && typeof d === 'object'
        && d.code === 'aop_already_assembled' && Array.isArray(d.evaluations)) {
      return {
        kind: 'existing',
        aopId: String(d.aop_id ?? aopId),
        message: String(d.message ?? ''),
        versions: (d.evaluations as ExistingAopVersion[]).map((v) => ({
          id: String(v.id), version: Number(v.version), created_at: String(v.created_at),
        })),
      }
    }
    throw e
  }
}

/** `GET /aop/{aop_eval_id}` — the full record. */
export async function fetchAopRecord(aopEvalId: string): Promise<AopEvaluationRecord> {
  const r = await axios.get(`/api/aop/${encodeURIComponent(aopEvalId)}`)
  return normaliseRecord(r.data)
}

/** `GET /aops` — the stored AOP evaluations. */
export async function listAopEvaluations(): Promise<AopEvaluationSummary[]> {
  const r = await axios.get('/api/aops')
  const rows = r.data?.aops ?? r.data?.evaluations ?? r.data
  return Array.isArray(rows) ? rows : []
}

/** `POST /aop/{id}/ker/{ker_id}/evaluate` — the unmodified KER engine. */
export async function evaluateKer(aopEvalId: string, kerId: string): Promise<string> {
  const r = await axios.post(
    `/api/aop/${encodeURIComponent(aopEvalId)}/ker/${encodeURIComponent(kerId)}/evaluate`, {},
  )
  return String(r.data?.job_id ?? '')
}

/** `POST /aop/{id}/assess` — (re)derive the AOP-level assessment. */
export async function assessAop(aopEvalId: string): Promise<string> {
  const r = await axios.post(`/api/aop/${encodeURIComponent(aopEvalId)}/assess`, {})
  return String(r.data?.job_id ?? '')
}

/**
 * `PUT /aop/{id}/levels` — persist the reader's placements.
 *
 * Returns the updated record, which is what the view then renders: the
 * placement comes back with `level_origin: 'user'` from the server rather than
 * being assumed locally, so a placement the backend refused does not linger on
 * screen looking saved.
 */
export async function putLevels(
  aopEvalId: string, placements: LevelPlacement[],
): Promise<AopEvaluationRecord> {
  const r = await axios.put(
    `/api/aop/${encodeURIComponent(aopEvalId)}/levels`, { placements },
  )
  return normaliseRecord(r.data)
}

/* ───────────────────── workspace revision routes ───────────────────────────
 *
 * Each of these takes the AOP evaluation id. Writes return nothing: the caller
 * re-reads the record, so a value the server refused is never left on screen.
 */

/** `PUT /aop/{id}/overview` — the author-entered overview fields. */
export async function saveOverview(
  aopEvalId: string, body: { development_strategy: string },
): Promise<void> {
  await axios.put(`/api/aop/${encodeURIComponent(aopEvalId)}/overview`, body)
}

/**
 * `POST /aop/{id}/development-strategy/draft` — a proposed text, labelled a
 * model draft until the author edits it.
 *
 * A 409 means the server declined to draft (a relationship is not assessed
 * yet); its message is thrown as the Error message so `apiError` shows it
 * unchanged.
 */
export async function draftDevelopmentStrategy(
  aopEvalId: string,
): Promise<{ development_strategy: string; development_strategy_origin: DevelopmentStrategyOrigin }> {
  try {
    const r = await axios.post(
      `/api/aop/${encodeURIComponent(aopEvalId)}/development-strategy/draft`, {},
    )
    return {
      development_strategy: String(r.data?.development_strategy ?? ''),
      development_strategy_origin: (r.data?.development_strategy_origin ?? 'model_draft') as DevelopmentStrategyOrigin,
    }
  } catch (e) {
    const resp = (e as { response?: { status?: number; data?: { detail?: unknown } } })?.response
    const d = resp?.data?.detail as { message?: string } | string | undefined
    if (resp?.status === 409) {
      const message = typeof d === 'string' ? d : d?.message
      throw new Error(message || 'A development strategy cannot be drafted for this AOP yet.')
    }
    throw e
  }
}

/** `PUT /aop/{id}/layout` — grid positions of the key events the reader moved. */
export async function saveLayout(
  aopEvalId: string, positions: KeLayoutPosition[],
): Promise<void> {
  await axios.put(`/api/aop/${encodeURIComponent(aopEvalId)}/layout`, { positions })
}

/** `PUT /aop/{id}/ke/{ke_id}/annotations` — the annotation panel's fields. */
export async function saveKeAnnotations(
  aopEvalId: string, keId: string, body: KeAnnotationsBody,
): Promise<void> {
  await axios.put(
    `/api/aop/${encodeURIComponent(aopEvalId)}/ke/${encodeURIComponent(keId)}/annotations`, body,
  )
}

/** `GET /aop/{id}/page` — the page sections, in AOP-Wiki schema terms. */
export async function fetchAopPage(aopEvalId: string): Promise<AopPage> {
  const r = await axios.get(`/api/aop/${encodeURIComponent(aopEvalId)}/page`)
  const sections = Array.isArray(r.data?.sections) ? r.data.sections : []
  return {
    aop_eval_id: r.data?.aop_eval_id,
    sections: sections.map((s: Partial<AopPageSection>) => ({
      id: String(s.id ?? ''), title: s.title ?? '', html: s.html ?? '',
      subsections: Array.isArray(s.subsections) ? s.subsections : [],
    })),
  }
}

/** `GET /aop/{id}/anchors` — anchors over the statements of the linked relationship assessments. */
export async function fetchAopAnchors(aopEvalId: string): Promise<AopAnchors> {
  const r = await axios.get(`/api/aop/${encodeURIComponent(aopEvalId)}/anchors`)
  const rows = r.data?.anchors ?? r.data
  return Array.isArray(rows) ? rows : []
}

/** `GET /aop/{id}/statements` — each carries the evaluation that owns it. */
export async function fetchAopStatements(aopEvalId: string): Promise<AopStatement[]> {
  const r = await axios.get(`/api/aop/${encodeURIComponent(aopEvalId)}/statements`)
  const rows = r.data?.statements ?? r.data
  return Array.isArray(rows) ? (rows as AopStatement[]) : []
}

/**
 * User-triggered essentiality extraction: may call the model on cached papers,
 * so it is only ever run from a button, never on load. Returns the job id.
 */
export async function extractEssentiality(aopEvalId: string): Promise<string> {
  const r = await axios.post(
    `/api/aop/${encodeURIComponent(aopEvalId)}/essentiality/extract`, {},
  )
  return String(r.data?.job_id ?? '')
}

/** Export links. Followed by the authenticated click handler in session.ts. */
export const aopReportHref = (aopEvalId: string, format: 'md' | 'html') =>
  `/api/aop/${encodeURIComponent(aopEvalId)}/report?format=${format}`

/* ───────────────────────── authoring an AOP ───────────────────────────────
 *
 * The second way into the workspace. `POST /aop/author` creates the record —
 * `aop_id` comes back as `user:<short-uuid>` and `origin` as 'user' — and the
 * structure is then written whole by `PUT /aop/{id}/structure`. Writing it
 * whole rather than per key event is deliberate: a relationship names two key
 * events, so a part-applied structure is one that can reference an endpoint
 * that is not there.
 */

/** `POST /aop/author` — a new, empty AOP with no AOP-Wiki counterpart. */
export async function authorAop(req: AopAuthorRequest): Promise<AopEvaluationRecord> {
  const r = await axios.post('/api/aop/author', req)
  return normaliseRecord(r.data)
}

/** `PUT /aop/{aop_eval_id}/structure` — the key events and the relationships. */
export async function putAopStructure(
  aopEvalId: string, payload: AopStructurePayload,
): Promise<AopEvaluationRecord> {
  const r = await axios.put(
    `/api/aop/${encodeURIComponent(aopEvalId)}/structure`, payload,
  )
  return normaliseRecord(r.data)
}

/** `DELETE /aop/{aop_eval_id}/ker/{ker_id}` — drop one relationship. */
export async function deleteAopKer(
  aopEvalId: string, kerId: string,
): Promise<AopEvaluationRecord> {
  const r = await axios.delete(
    `/api/aop/${encodeURIComponent(aopEvalId)}/ker/${encodeURIComponent(kerId)}`,
  )
  return normaliseRecord(r.data)
}

/** `DELETE /aop/{aop_eval_id}/ke/{ke_id}` — drop one key event. */
export async function deleteAopKe(
  aopEvalId: string, keId: string,
): Promise<AopEvaluationRecord> {
  const r = await axios.delete(
    `/api/aop/${encodeURIComponent(aopEvalId)}/ke/${encodeURIComponent(keId)}`,
  )
  return normaliseRecord(r.data)
}

/**
 * `GET /ke/search` — AOP-Wiki key events that may be the one being typed.
 *
 * The same route CustomKerBuilder reconciles a manually entered relationship
 * endpoint against, used here for the same reason: re-typing an event that
 * already exists creates a second entity that can never be exported against
 * the authored page or matched to the same event assessed earlier.
 */
export async function searchKeyEvents(q: string): Promise<KeSearchCandidate[]> {
  const r = await axios.get('/api/ke/search', { params: { q } })
  const rows = r.data?.results
  return Array.isArray(rows) ? (rows as KeSearchCandidate[]) : []
}
