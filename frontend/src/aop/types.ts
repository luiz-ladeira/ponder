/**
 * A-01 / the AOP workspace — the shape of an AOP evaluation as the backend
 * serves it, and the two registries the view reads instead of inventing.
 *
 * Both registries are transcriptions of something external and are the only
 * place either is written down in the frontend:
 *
 *   BIOLOGICAL_LEVELS  — `biological-organization-level-type` from
 *                        schema/aop-wiki.xsd, in the schema's own order. The
 *                        order is the whole point: it is what makes a lane
 *                        layout, a level span and a "cross-level" KER mean
 *                        anything.
 *   AOP_TOPICS         — the AOP-level topics and their OECD Handbook
 *                        sections (contract item A-03). `rated` is the
 *                        Handbook fidelity that matters most: key event
 *                        essentiality (§4B) is the only rated AOP topic, and
 *                        §4C weight of evidence is narrative with no rolled-up
 *                        High/Moderate/Low.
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
  /** AOP-Wiki's author fields. Absent until the server sends them; the workspace then says "Not completed". */
  point_of_contact?: string | null
  contributors?: string[] | string | null
  coaches?: string[] | string | null
  development_strategy?: string | null
  references?: string[] | string | null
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

export interface AopTopicMeta {
  key: string
  label: string
  kind: TopicKind
  rated: boolean
  /** Handbook section, or '' where the topic is AOP-Wiki structure, not Handbook. */
  handbook_section: string
}

/**
 * The AOP-level topics, in page order (contract item A-03, as corrected).
 *
 * Only `key_event_essentiality` is rated. `aop_weight_of_evidence` is
 * §4C narrative: the Handbook asks for a reasoned account across the pathway,
 * not an arithmetic of the per-KER ratings, so no High/Moderate/Low is rolled
 * up here and the view must not draw a pill for it.
 */
export const AOP_TOPICS: AopTopicMeta[] = [
  { key: 'aop_overview', label: 'AOP overview',
    kind: 'STRUCTURAL', rated: false, handbook_section: '' },
  // Stressors sit with the summary, as on the AOP-Wiki page.
  { key: 'aop_stressors', label: 'Stressors',
    kind: 'STRUCTURAL', rated: false, handbook_section: '' },
  { key: 'aop_overall_description', label: 'Overall description',
    kind: 'SYNTHESIS', rated: false, handbook_section: '4' },
  { key: 'aop_domain_of_applicability', label: 'Domain of applicability',
    kind: 'SYNTHESIS', rated: false, handbook_section: '4A' },
  { key: 'key_event_essentiality', label: 'Key event essentiality',
    kind: 'RATED', rated: true, handbook_section: '4B' },
  { key: 'aop_weight_of_evidence', label: 'Weight of evidence',
    kind: 'SYNTHESIS', rated: false, handbook_section: '4C' },
  { key: 'aop_known_modulating_factors', label: 'Known modulating factors',
    kind: 'PROSE', rated: false, handbook_section: '4D' },
  { key: 'aop_quantitative_considerations', label: 'Quantitative considerations',
    kind: 'SYNTHESIS', rated: false, handbook_section: '4E' },
  { key: 'potential_applications', label: 'Potential applications',
    kind: 'PROSE', rated: false, handbook_section: '4F' },
]

/** topic key -> registry entry, for rendering a result the backend sent. */
export const AOP_TOPIC_BY_KEY: Record<string, AopTopicMeta> =
  Object.fromEntries(AOP_TOPICS.map((t) => [t.key, t]))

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

/** The sentence shown wherever an ineligible relationship appears. */
export const WIKI_INELIGIBLE_NOTICE =
  'This relationship has a key event authored here, so it has no AOP-Wiki counterpart: it '
  + 'cannot be matched to an AOP-Wiki entry and it is excluded from the benchmark. It is '
  + 'still assessed by the same engine, against the same rubrics.'
