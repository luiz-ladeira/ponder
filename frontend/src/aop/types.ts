/**
 * A-01 / the AOP workspace — the shape of an AOP evaluation as the backend
 * serves it, and the registry the view reads instead of inventing.
 *
 * The registry below is a transcription of something external and the only
 * place it is written down in the frontend:
 *
 *   BIOLOGICAL_LEVELS  — `biological-organization-level-type` from
 *                        reference/aop-wiki.xsd, in the schema's own order. The
 *                        order is the whole point: it is what makes a lane
 *                        layout, a level span and a "cross-level" KER mean
 *                        anything.
 */

/** The ladder, in AOP-Wiki schema order. Index is the lane index. */
export const BIOLOGICAL_LEVELS = [
  'Molecular', 'Organelle', 'Cellular', 'Tissue', 'Organ', 'Organ System',
  'Individual', 'Population', 'Species', 'Communities', 'Ecosystem', 'Biosphere',
] as const

export type BiologicalLevel = (typeof BIOLOGICAL_LEVELS)[number]

/**
 * Where a key event's level came from.
 *
 * A structured AOP-Wiki read, a model's inference, and a placement the user
 * made by hand are three different claims, and the rule the owner set is that
 * an inferred level must never be displayed as if it were a lookup.
 */
export type LevelOrigin = 'aopwiki' | 'inferred' | 'user'

export type KeRole = 'MIE' | 'KE' | 'AO'
export type Confidence = 'High' | 'Moderate' | 'Low' | 'Not Specified'
export type Adjacency = 'adjacent' | 'non-adjacent'
export type TopicKind = 'STRUCTURAL' | 'PROSE' | 'SYNTHESIS' | 'RATED'

/**
 * Whether an entity came from AOP-Wiki or was authored here.
 *
 * It decides three things and so is never inferred from the presence of an
 * identifier: whether an AOP-Wiki page exists to link to, whether the
 * relationship can be matched to an AOP-Wiki entry, and whether it is in the
 * benchmark.
 */
export type EntityOrigin = 'aopwiki' | 'user'

/**
 * The run status of one relationship, as the backend reports it.
 *
 * `cancelled` is its own member and not a flavour of `failed`: a run the
 * reader stopped produced no result and nothing went wrong, whereas a failed
 * run tried and could not. Conflating them would either invite a pointless
 * bug report or hide a real one.
 *
 * `unknown` is this module's, not the backend's. It is what an unrecognised
 * or absent status becomes, so that a word this frontend has never heard of
 * is displayed as unrecognised rather than quietly rendered as "not assessed"
 * — which would show a running, failed or finished relationship as pending.
 */
export const KER_LINK_STATUSES = ['pending', 'running', 'done', 'failed', 'cancelled'] as const

export type KerLinkStatus = (typeof KER_LINK_STATUSES)[number] | 'unknown'

export function isKnownKerLinkStatus(value: unknown): value is KerLinkStatus {
  return typeof value === 'string'
    && (KER_LINK_STATUSES as readonly string[]).includes(value)
}

/** A status that will never carry a result, so nothing is waiting on it. */
export function isTerminalKerStatus(status: KerLinkStatus): boolean {
  return status === 'done' || status === 'failed' || status === 'cancelled'
}

export interface AopKeyEvent {
  id: string
  title: string
  short_name?: string | null
  role: KeRole
  level: BiologicalLevel | null
  level_origin: LevelOrigin
  organ_term?: string | null
  cell_term?: string | null
  order_index: number
  /** Free placement on the lane grid. Null until the reader has moved the card. */
  grid_col?: number | null
  grid_row?: number | null
  /** AOP-Wiki key event, or authored here. Decides whether a page exists. */
  origin: EntityOrigin
  /**
   * The AOP-Wiki key event id, where there is one. Kept separate from `id`
   * because `id` is the event's identity inside this AOP and an authored
   * event has one of those without having a wiki page.
   */
  aopwiki_ke_id?: string | null
  /** Why no existing AOP-Wiki key event was adopted. Required when authored. */
  custom_justification?: string | null
  /**
   * True when AOP-Wiki candidates were offered for this event and the author
   * declined them. Recorded rather than discarded: "no match exists" and "a
   * match was offered and refused" are different claims about the same event.
   */
  match_offered?: boolean
}

export interface KerRatings {
  biological_plausibility: Confidence
  empirical_support: Confidence
  quantitative_understanding: Confidence
  ker_confidence_summary: string
}

export interface AopKerLink {
  ker_id: string
  /** The KER assessment this link points at, null until it has been assessed. */
  evaluation_id: string | null
  /**
   * An earlier KER assessment of the same relationship, found by the backend
   * and not yet attached to this AOP. Open uses `evaluation_id` first, then this.
   */
  existing_evaluation_id?: string | null
  order_index: number
  adjacency: Adjacency
  status: KerLinkStatus
  upstream_ke_id: string
  downstream_ke_id: string
  crosses_levels: boolean
  level_span: number
  title?: string | null
  ratings?: KerRatings | null
  /**
   * Why an indirect link carries no rating. The backend writes it for every
   * non-adjacent KER; the view renders it and never hides it.
   */
  non_adjacent_caveat?: string | null
  /**
   * True when this relationship closes a loop in the pathway (NU-07).
   *
   * A structured field, deliberately, rather than a second arrowhead: a
   * two-headed arrow says the relationship runs both ways, which is not what
   * a feedback loop is. The pathway draws a small glyph on the edge when this
   * is set, and nothing at all when it is absent.
   *
   * Nothing in the backend writes it yet, so the glyph does not appear in any
   * current record. The field is here so the drawing rule exists before the
   * data does, instead of the loop being inferred from the geometry.
   */
  feedback_loop?: boolean | null
  /** AOP-Wiki relationship, or drawn here. Decides whether a page exists. */
  origin: EntityOrigin
  /** Why this relationship was drawn rather than taken from AOP-Wiki. */
  custom_justification?: string | null
  /** The status word the backend actually sent, when it was not recognised. */
  status_raw?: string | null
  /** Why the run stopped, when it failed. Reported, never hidden. */
  error?: string | null
}

export interface AopTopicResult {
  key: string
  label: string
  kind: TopicKind
  rated: boolean
  handbook_section: string
  non_handbook: boolean
  rating: Confidence | null
  narrative: string
  uncertainties: string
  /** e.g. "rolls up 8 KERs" — said in the backend's words, not recomputed here. */
  provenance: string
}

/**
 * One row of the per-key-event essentiality evidence table.
 *
 * There is deliberately no rating field of any kind: the Handbook rates
 * essentiality once for the AOP (§4B), and a per-KE confidence column would
 * invent twelve ratings the method does not produce.
 */
export interface EssentialityEvidence {
  ke_id: string
  ke_title: string
  study_type: string
  what_was_manipulated: string
  observed_impact: string
  statement_ids: string[]
  has_no_data: boolean
}

export interface AopEssentiality {
  /** Exactly one, for the whole AOP. */
  confidence: Confidence
  /** Exactly one. */
  rationale: string
  /** Required, and its own narrative rather than a tail of the rationale. */
  uncertainties: string
  evidence: EssentialityEvidence[]
}

export type DevelopmentStrategyOrigin = '' | 'user' | 'model_draft'

export interface AopStatus {
  oecd_status?: string | null
  saaop_status?: string | null
  wiki_development_status?: string | null
}

export interface AopEvaluationRecord {
  id: string
  aop_id: string
  version: number
  snapshot_version?: string | null
  title: string
  short_name?: string | null
  abstract?: string | null
  background?: string | null
  status?: AopStatus | null
  oecd_project?: string | null
  /** The AOP-Wiki "development strategy" element; editable and draftable here. */
  development_strategy?: string | null
  /** Who wrote it: '' (nothing yet), the author, or the model's draft not yet edited. */
  development_strategy_origin?: DevelopmentStrategyOrigin
  /** 'user' for an AOP built here; its `aop_id` then begins `user:`. */
  origin?: EntityOrigin
  key_events: AopKeyEvent[]
  ker_links: AopKerLink[]
  aop_topic_results: Record<string, AopTopicResult>
  essentiality: AopEssentiality | null
  progress_log: string[]
  created_at: string
  last_recomputed_at?: string | null
}

/** `GET /aop/{aop_id}/preview` — structure only, nothing assessed. */
export interface AopPreview {
  aop_id: string
  title: string
  short_name?: string | null
  abstract?: string | null
  status?: AopStatus | null
  oecd_project?: string | null
  snapshot_version?: string | null
  key_events: AopKeyEvent[]
  ker_links: AopKerLink[]
}

/** One row of `GET /aops`. */
export interface AopEvaluationSummary {
  id: string
  aop_id: string
  title: string
  version: number
  created_at: string
  n_kers: number
  n_done: number
}

/* ───────────────────────── authoring an AOP ───────────────────────────────
 *
 * The bodies of `POST /aop/author` and `PUT /aop/{aop_eval_id}/structure`.
 * They are declared here, beside the record they produce, so the authoring
 * screen and the pathway screen cannot drift into two different ideas of what
 * a key event is.
 */

export interface AopAuthorRequest {
  title: string
  short_name?: string
  abstract?: string
  background?: string
}

/** One key event in the structure PUT. */
export interface AuthoredKeyEvent {
  id: string
  title: string
  short_name?: string
  level?: BiologicalLevel | null
  role: KeRole
  aopwiki_ke_id?: string | null
  origin: EntityOrigin
  custom_justification?: string | null
  match_offered?: boolean
}

/** One relationship in the structure PUT. Adjacency is never defaulted. */
export interface AuthoredKerLink {
  ker_id?: string
  upstream_ke_id: string
  downstream_ke_id: string
  adjacency: Adjacency
  title?: string
  origin: EntityOrigin
  custom_justification?: string | null
}

export interface AopStructurePayload {
  key_events: AuthoredKeyEvent[]
  ker_links: AuthoredKerLink[]
}

/** One row of `GET /ke/search` — an AOP-Wiki key event offered as a match. */
export interface KeSearchCandidate {
  guid: string
  aop_wiki_id: string | null
  title: string
  short_name: string
  biological_organization_level: string | null
  organ_term: string | null
  cell_term: string | null
  score: number
  match_reason: string
}

/**
 * Whether a relationship can be matched to an AOP-Wiki entry and counted in the
 * benchmark.
 *
 * The test is on the ENDPOINTS, not on who drew the relationship. An AOP-Wiki
 * XML `relationship` element names its two key events by their wiki
 * identifiers, so a relationship drawn here between two wiki key events can
 * still be written out and compared; one with an endpoint authored here names
 * an event the wiki has never heard of and cannot. The benchmark follows the
 * same line, for the same reason. The authoring screen states this before
 * anything is spent.
 */
export function kerIsWikiEligible(
  link: Pick<AuthoredKerLink, 'upstream_ke_id' | 'downstream_ke_id'>,
  keyEvents: Pick<AuthoredKeyEvent, 'id' | 'origin'>[],
): boolean {
  const byId = new Map(keyEvents.map((ke) => [ke.id, ke]))
  const up = byId.get(link.upstream_ke_id)
  const down = byId.get(link.downstream_ke_id)
  return !!up && !!down && up.origin === 'aopwiki' && down.origin === 'aopwiki'
}

/* ───────────────────── workspace revision routes ───────────────────────────
 *
 * Bodies and replies of the routes added for the AOP workspace revision. The
 * page, anchor and statement payloads are served by the backend and rendered
 * as sent, so they are typed loosely here and tightened by the packages that
 * consume them.
 */

/** One key event position in `PUT /aop/{id}/layout`. */
export interface KeLayoutPosition {
  ke_id: string
  col: number
  row: number
}

/**
 * Body of `PUT /aop/{id}/ke/{ke_id}/annotations`. The field set is owned by
 * the backend (P1); every field is optional so a partial save is expressible.
 */
export type KeAnnotationsBody = Record<string, unknown>

/** `GET /aop/{id}/page` — the page sections as the schema names them. */
export interface AopPage {
  aop_eval_id?: string
  sections: AopPageSection[]
}

/** `GET /aop/{id}/anchors` — evidence anchors over the statements of the linked relationship assessments. */
export type AopAnchors = Array<Record<string, unknown>>

/**
 * One statement cited by an AOP topic. It belongs to a linked relationship assessment,
 * so `evaluation_id` says where validation must be posted.
 */
export interface AopStatement {
  id: string
  /** The assessment that owns it; absent for the AOP's own essentiality statements. */
  evaluation_id?: string | null
  ker_id?: string
  owner?: 'ker' | 'aop'
  [key: string]: unknown
}

/** One section of `GET /aop/{id}/page`; `html` is built from escaped text. */
export interface AopPageSection {
  id: string
  title: string
  html: string
  subsections: { id: string; title: string; html: string }[]
}

/** The sentence shown wherever an ineligible relationship appears. */
export const WIKI_INELIGIBLE_NOTICE =
  'This relationship has a key event authored here, so it has no AOP-Wiki counterpart: it '
  + 'cannot be matched to an AOP-Wiki entry and it is excluded from the benchmark. It is '
  + 'still assessed by the same engine, against the same rubrics.'
