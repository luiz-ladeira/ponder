import React, { useEffect, useRef, useState, useCallback } from 'react'
import { EmptyState } from './UnderConstruction'
import RunConfiguration, { type RunFingerprint } from './RunConfiguration'
import StudyRecordTable, { type Apa, type StudyEvidenceRecord } from './StudyRecordTable'
import { aopRecordFor, useAopRows } from '../aopLinks'
import { hashFor } from '../useHashRoute'
import { aopWikiAopUrl, aopWikiKeUrl, aopWikiKerUrl, paperUrl } from '../links'
import { type NavIconName } from './NavIcon'
import axios from 'axios'
import { pillStyle, toneOf } from '../design/ratingTone'
import { openStream, detailText, apiError } from '../session'
import { usePersonNames } from '../personNames'
import StatementCard from './StatementCard'
import ConfirmAction from './ConfirmAction'
import ExportMenu, { srOnly, standardExportItems } from './ExportMenu'
import BoundNarrative from './BoundNarrative'
import ReferenceRows, { newRow, rowsReady, rowsToReferences, type RefRow } from './ReferenceRows'
import { useDialog } from './useDialog'
import OperationProgress, { useJobProgress } from './OperationProgress'
import { useAnchorContext } from './EvidencePanel'
import { onStatementsChanged } from './evidenceBus'
import {
  WoeExplainerButton, WoeExplainerCard, WoeModeSwitch, useRollupMode,
} from './WoeExplainer'

// Fallback date window if record doesn't carry the value (pre-v0.3 evaluations).
const DATE_WINDOW_YEARS_DEFAULT = 15

interface Consideration {
  rating: string
  /** Count-derived band, withdrawn from display (decision D-06); legacy rows only. */
  evidence_confidence?: string
  narrative: string
  uncertainties: string
  supporting_statement_ids: string[]
  counter_statement_ids: string[]
  // Additive fields from the roadmap; absent until their backend item lands.
  n_distinct_sources?: number | null          // the count the band is derived from
  evidence_appraisal?: {
    evidence_character?: string
    reasoning?: string
    what_would_strengthen_it?: string
    counts_caveat?: string
    model?: string | null
  } | null
  queries_issued?: number | null              // retrieval attributed to this axis
  counter_queries_issued?: number | null      // V-01
  counter_search_attempted?: boolean | null   // V-01
  n_accepted?: number | null                  // V-08
  n_admissible?: number | null                // V-08
  // V-06. The backend writes this as a finished sentence for the reader and has more
  // reasons than a closed union could list (for example, no Open Access full text was
  // indexed for the relationship). It is rendered verbatim and never switched on.
  empty_reason?: string | null
  contradiction?: { narrative: string; statement_ids: string[] } | null         // V-07
}

interface TailoredBH {
  biological_plausibility: Consideration
  empirical_support: Consideration
  quantitative_understanding?: Consideration | null
  essentiality?: Consideration | null  // legacy rows only
  overall_ker_woe: string
  rollup_rationale: string
  rollup_parts?: RollupParts | null
}

/** Structured form of the roll-up block (absent on records written earlier). */
interface RollupParts {
  method_note: string
  axes: { label: string; rating: string; qualifier?: string }[]
  indicator: { label: string; rating: string } | null
  integration_note: string
  cross_check: string[]
  override_notes: string[]
}

interface RatingOverride {
  consideration_key: string
  rating: string
  rationale: string
  overridden_by: string
  timestamp: string
  released: boolean
  /** One entry per supporting identifier the expert gave. */
  references?: { type?: string; kind?: string; value: string; apa7?: string | null; apa?: Apa | null; access?: string }[] | null
  doi?: string | null     // legacy single-reference fields
  pmid?: string | null
  apa7?: string | null
}

interface Statement {
  id: string
  public_id?: string | null
  stance?: string | null
  counter_reason?: string | null
  stance_status?: string | null
  consideration_key: string
  claim: string
  status: string
  supports: boolean
  study_type?: string
  paper_design?: Record<string, string | null> | null
  stance_basis?: string | null
  gate?: string[] | null
  entailment?: string | null
  origin?: string
  key_start?: number | null
  key_end?: number | null
  span: {
    pmcid: string
    verbatim_quote: string
    section_xpath: string
  }
}

interface TopicResult {
  topic_key: string
  kind: string
  rating?: string | null
  narrative: string
  table_rows: Record<string, any>[]
  methods: string
  uncertainties: string
  no_evidence: boolean
  extra: Record<string, any>
}

interface EvalData {
  id: string
  ker_id: string
  version: number
  upstream_ke: { id: string; title: string; aop_wiki_id?: string }
  downstream_ke: { id: string; title: string; aop_wiki_id?: string }
  tailored_bh: TailoredBH | null
  ker_structure?: { aop_wiki_id?: string | null } | null
  topic_results?: Record<string, TopicResult>
  ratings_stale: boolean
  rating_overrides: RatingOverride[]
  pmcids_retrieved: string[]
  articles_metadata: { pmcid: string; pmid?: string; title: string; authors: string[]; year: string; doi?: string; apa?: Apa }[]
  /** Used references in citation order, and the retrieved ones left out with a reason. */
  references?: {
    used: { pmcid: string; statement_ids?: string[]; via?: string; apa?: Apa }[]
    unused: { pmcid: string; reason: string; label?: string; detail?: string; title?: string }[]
  } | null
  search_terms_used: string[]
  prisma_counts?: Record<string, number>
  prisma_excluded?: Record<string, number>
  prisma_exclusion_reasons?: Record<string, string>
  grounding_acceptance_rate?: number
  filter_experimental_only?: boolean
  date_window_years?: number | null
  article_types?: string[] | null
  degradations?: string[] | null              // R-14
  // Reviews live in their own object and their own panel. Merging findings into
  // the assessment prose would give the record a second verdict with no
  // provenance, and a reader could not tell which sentences were assessed and
  // which were reviewed.
  reviews?: {
    id: string
    scope: string
    model: string
    no_findings: boolean
    /** How many model calls the review made and how many of those failed.
        Not stored yet (backend/assessment/reviewers.py swallows a failed call
        and returns {}); read here so the all-clear is withheld once it is. */
    calls_attempted?: number | null
    calls_failed?: number | null
    created_at: string
    findings: { question: string; subject: string; finding: string; quote: string;
                severity: string }[]
  }[] | null
  // Run completeness and the papers this run did not read (plan step 1.2).
  completeness?: {
    queued: number; indexed: number; contributed: number; unread: number
    full_text_cap?: number | null
    beyond_cap?: number
    retrieval_failed?: number
    threshold_fraction: number; partial: boolean
    accepted_as_complete_by?: string | null
    accepted_as_complete_at?: string | null
    accepted_as_complete_note?: string
  } | null
  unread_papers?: {
    pmcid: string; title: string; journal: string; year: string
    kind: string; detail: string; attempts: number; url: string
  }[] | null
  run_fingerprint?: RunFingerprint | null     // R-08
  corpus_diff?: Record<string, unknown> | null // R-10
  pubmed_coverage?: {
    query?: string
    identified?: number | null
    oa_full_text_available?: number | null
    assessed?: number | null
    error?: string | null
  } | null
  study_records?: StudyEvidenceRecord[] | null // H-03
}

/** One search, as the strategy payload lists it. */
interface StrategySearch {
  query: string
  database?: string
  filters?: string
  date_window?: string
  records_returned?: number | null
  run_date?: string
  /** 'ponder' for the pipeline's own search, 'user' for one a reviewer added. */
  source?: string
}

/** A search or reference a reviewer added. `who` is the member's name, `access` is set once a reassessment has read a reference. */
interface StrategyAddition { kind: 'search' | 'reference'; value: string; who?: string; when?: string; access?: string }

interface Strategy {
  narrative: string
  searches: StrategySearch[]
  counter_evidence: StrategySearch[]
  added_by_reviewers: StrategyAddition[]
}

const NO_STRATEGY: Strategy = { narrative: '', searches: [], counter_evidence: [], added_by_reviewers: [] }

/** The routes that read and change a strategy; each answers with the whole strategy. Kept together so a change of address touches one place. */
const STRATEGY_API = {
  get: (evalId: string) =>
    axios.get<Strategy>(`/api/evaluation/${evalId}/strategy`).then((r) => ({ ...NO_STRATEGY, ...r.data })),
  addSearch: (evalId: string, query: string) =>
    axios.post<Strategy>(`/api/evaluation/${evalId}/strategy/searches`, { query }).then((r) => ({ ...NO_STRATEGY, ...r.data })),
  addReferences: (evalId: string, references: Reference[]) =>
    axios.post<Strategy>(`/api/evaluation/${evalId}/strategy/references`, { references }).then((r) => ({ ...NO_STRATEGY, ...r.data })),
}

const SEARCH_COLUMNS = ['Query', 'Database', 'Filters', 'Date window', 'Records returned', 'Run date', 'Source']
const day = (iso?: string) => (iso ? iso.slice(0, 10) : 'n/a')

function SearchTable({ rows }: { rows: StrategySearch[] }) {
  const cell: React.CSSProperties = { padding: '4px 8px', borderBottom: '1px solid #f6f7f4', verticalAlign: 'top' }
  return (
    <div style={{ overflowX: 'auto' }}>
      <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12 }}>
        <thead><tr style={{ background: '#3f464c', color: '#ffffff' }}>
          {SEARCH_COLUMNS.map((c) => <th key={c} scope="col" style={{ padding: '4px 8px', textAlign: 'left' }}>{c}</th>)}
        </tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td style={cell}><code>{r.query}</code></td>
              <td style={cell}>{r.database || 'n/a'}</td>
              <td style={cell}>{r.filters || 'n/a'}</td>
              <td style={cell}>{r.date_window || 'n/a'}</td>
              <td style={cell}>{r.records_returned ?? 'n/a'}</td>
              <td style={cell}>{day(r.run_date)}</td>
              <td style={cell}>{r.source === 'user' ? 'User' : r.source === 'ponder' ? 'Ponder' : r.source || 'n/a'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

type AddForm = 'search' | 'references' | null

/** What reviewers added to the strategy, and the two ways to add more. */
function AddedByReviewers({ evalId, added, canAdd, onChanged }: {
  evalId: string
  added: StrategyAddition[]
  canAdd: boolean
  onChanged?: (strategy: Strategy) => void
}) {
  const [form, setForm] = useState<AddForm>(null)
  const [query, setQuery] = useState('')
  const [rows, setRows] = useState<RefRow[]>(() => [newRow()])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [updated, setUpdated] = useState(false)
  const cell: React.CSSProperties = { padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }
  const ready = form === 'search' ? query.trim() !== '' : rowsReady(rows)

  function open(next: AddForm) {
    setForm(next); setError(''); setUpdated(false); setQuery(''); setRows([newRow()])
  }

  async function submit() {
    setBusy(true); setError('')
    try {
      const next = form === 'search'
        ? await STRATEGY_API.addSearch(evalId, query.trim())
        : await STRATEGY_API.addReferences(evalId, rowsToReferences(rows))
      setForm(null); setUpdated(true); onChanged?.(next)
    } catch (e) {
      setError(apiError(e, 'The strategy was not changed.'))
    } finally { setBusy(false) }
  }

  const button: React.CSSProperties = {
    fontSize: 12.5, padding: '5px 12px', borderRadius: 6, border: '1px solid #c9ccc6',
    background: 'white', color: '#3f464c', cursor: 'pointer',
  }
  return (
    <div>
      {added.length === 0
        ? <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 8px' }}>No searches have been added by reviewers.</p>
        : (
          <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12, marginBottom: 8 }}>
            <thead><tr style={{ background: '#3f464c', color: '#ffffff' }}>
              {['Kind', 'Value', 'Added by', 'When', 'Access'].map((c) => <th key={c} scope="col" style={{ padding: '4px 8px', textAlign: 'left' }}>{c}</th>)}
            </tr></thead>
            <tbody>
              {added.map((a, i) => (
                <tr key={i}>
                  <td style={cell}>{a.kind === 'reference' ? 'Reference' : 'Search'}</td>
                  <td style={cell}><code>{a.value}</code></td>
                  <td style={cell}>{a.who || 'n/a'}</td>
                  <td style={cell}>{day(a.when)}</td>
                  <td style={cell}>{a.kind === 'reference' ? a.access || 'not read yet' : ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      {updated && <div role="status" style={{ fontSize: 12.5, color: '#27501a', margin: '0 0 8px' }}>Strategy updated. Reassess to include the new records.</div>}
      {canAdd && !form && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" style={button} onClick={() => open('search')}>Add a search</button>
          <button type="button" style={button} onClick={() => open('references')}>Add references by DOI or PMID</button>
        </div>
      )}
      {form && (
        <div style={{ border: '1px solid #e4e5e0', borderRadius: 8, padding: 12, background: '#fcfcfb', maxWidth: 680 }}>
          {form === 'search' ? (
            <>
              <label htmlFor="strategy-query" style={{ display: 'block', fontWeight: 700, marginBottom: 4 }}>Search query</label>
              <input id="strategy-query" value={query} onChange={(e) => setQuery(e.target.value)}
                style={{ width: '100%', boxSizing: 'border-box', fontSize: 12.5, padding: '5px 8px', borderRadius: 6, border: '1px solid #c9ccc6' }} />
            </>
          ) : (
            <>
              <div style={{ fontWeight: 700, marginBottom: 6 }}>References to add</div>
              <ReferenceRows rows={rows} setRows={setRows} idPrefix="strategy" />
            </>
          )}
          {error && <div role="alert" style={{ marginTop: 8, color: '#8d3621', fontSize: 12.5 }}>{error}</div>}
          <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
            <button type="button" style={button} onClick={() => setForm(null)}>Cancel</button>
            <button type="button" disabled={!ready || busy} onClick={() => void submit()}
              style={{ ...button, background: ready && !busy ? '#1f2328' : '#c9ccc6', color: 'white', border: 'none' }}>
              {busy ? 'Saving…' : form === 'search' ? 'Add search' : 'Add references'}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

/** Annex 1 footnote 3: designed-for-the-element evidence against inference from
 *  studies designed for other ends. */
const CHARACTER_HELP: Record<string, string> = {
  direct: 'Rests mainly on experiments specifically designed to consider this element.',
  indirect: 'Rests mainly on inference from studies designed for some other purpose, in which this element can be read off incidentally.',
  mixed: 'Both designed experiments and inference from studies designed for other ends carry weight here.',
  none: 'There is no admissible evidence on this axis to characterise.',
}

const RATINGS = ['High', 'Moderate', 'Low', 'Not Specified']

// consideration_key (override key) for each rated-axis panel entry
/**
 * Long-form prose on this page flows to the width of its container.
 *
 * The page previously had two measures by accident: the roll-up rationale was
 * capped at 720px while the axis narratives below it had no cap at all, so a wide
 * window showed a narrow 25-line column of rationale beside two-thirds of empty
 * space, then much longer lines of axis prose underneath. The inconsistency was
 * the defect; the resolution is fluid width everywhere rather than a fixed
 * measure (Luiz's call, 2026-10-23 — the text should adapt to the page).
 *
 * Kept as a named constant rather than deleted so the choice stays visible at every
 * block it governs: should over-long lines become a problem on a very wide monitor,
 * this is the single place to introduce a fluid bound such as `min(100%, 120ch)` —
 * which scales with the reader's font size rather than pinning a pixel width.
 *
 * Rating strips and tables keep their own widths: a table is scanned by column, not
 * read as a line.
 */
const PROSE_MAX = '100%'

const OVERRIDE_KEY: Record<string, string> = {
  'Biological Plausibility': 'biological_plausibility',
  'Empirical Support': 'empirical_support',
  'Quantitative Understanding': 'quantitative_understanding',
}

export const REASSESS_COST_WARNING =
  'Re-evaluating sends the evidence to the model provider (a Claude API call) '
  + 'and uses tokens, which are billed to the API key your runs are charged to. '
  + 'It can take several minutes.'

export default function EvaluationPanel({ evalId, section, onSection, onTopicsLoaded, onKerLoaded, rights, may, beforeStart }: {
  evalId: string
  section: Section
  /** Switches the open section, for the links between pages. */
  onSection?: (s: Section) => void
  /**
   * What the signed-in user may do in this project, or null when
   * authentication is switched off (then everything is permitted).
   *
   * Hiding a control is a courtesy, never the enforcement: the backend
   * refuses the same call regardless, and these two must agree or a curator
   * meets a 403 from a button they were invited to press.
   */
  rights?: 'full' | 'curator' | 'read_only' | null
  /** Asks the session whether the caller holds a capability. */
  may?: (capability: 'read' | 'export' | 'validate' | 'assess' | 'administer') => boolean
  onTopicsLoaded?: (keys: string[]) => void
  /** Reports the open KER so the left panel can name it. */
  onKerLoaded?: (info: { title: string; subtitle?: string; wikiUrl?: string | null }) => void
  /** Gate for starting a model run: runs go() once a key is in place. */
  beforeStart?: (go: () => void) => void
}) {
  const [eval_, setEval] = useState<EvalData | null>(null)
  const [statements, setStatements] = useState<Statement[]>([])
  const tab = section
  // UX-02: the server's own answer about whether this run may leave as an
  // AOP-Wiki submission export, read once per evaluation.
  const [reassessing, setReassessing] = useState(false)
  // The re-assessment's own ladder, driven by the same `[STEP] <key> <state>`
  // events a full run emits. A re-assessment is minutes of model calls with no
  // retrieval, so it gets its own shorter list rather than the full run's —
  // showing stages that never run would be worse than showing none.
  const [reassessStep, setReassessStep] = useState<Record<string, string>>({})
  const [reassessJob, setReassessJob] = useState<{ id: string; startedAt: number } | null>(null)
  const [stopping, setStopping] = useState(false)
  const reassessProgress = useJobProgress(reassessJob?.id ?? null, reassessing)
  const [strategy, setStrategy] = useState<Strategy>(NO_STRATEGY)
  const [reviewing, setReviewing] = useState(false)
  const [reviewError, setReviewError] = useState<string | null>(null)
  // Hooks must sit above the `if (!eval_) return …` guard below: a hook placed
  // after an early return is skipped on the loading render and called on the
  // next one, which React rejects with "Rendered more hooks than during the
  // previous render".
  const [rollupMode, setRollupMode] = useRollupMode()
  const [explainerOpen, setExplainerOpen] = useState(false)

  // The id this panel is showing now. A reply for any other id arrived late
  // and is dropped, so the old KER never overwrites the new one.
  const shownId = useRef<string | null>(null)
  // Not there (404) is a different answer from not reachable now (anything else).
  const [missing, setMissing] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)

  const load = useCallback(() => {
    const current = () => shownId.current === evalId
    axios.get(`/api/evaluation/${evalId}`).then((r) => {
      if (!current()) return
      setMissing(false)
      setLoadError(null)
      setEval(r.data)
      onTopicsLoaded?.(Object.keys(r.data.topic_results || {}))
      // A custom relationship has no AOP-Wiki page; only an id the wiki issued
      // gets a link.
      const wikiId = r.data.ker_structure?.aop_wiki_id
        || (/^\d+$/.test(String(r.data.ker_id || '')) ? String(r.data.ker_id) : null)
      onKerLoaded?.({
        title: `KER ${r.data.ker_id} · v${r.data.version}`,
        subtitle: `${r.data.upstream_ke?.title || ''} → ${r.data.downstream_ke?.title || ''}`,
        wikiUrl: aopWikiKerUrl(wikiId) || null,
      })
    }).catch((e) => {
      if (!current()) return
      if (e?.response?.status === 404) setMissing(true)
      else setLoadError(apiError(e, 'The assessment could not be loaded.'))
    })
    axios.get(`/api/evaluation/${evalId}/statements`)
      .then((r) => { if (current()) setStatements(r.data) })
      .catch(() => { /* the evaluation request above reports an id that cannot be opened */ })
    STRATEGY_API.get(evalId)
      .then((s) => { if (current()) setStrategy(s) })
      .catch(() => { if (current()) setStrategy(NO_STRATEGY) })
  }, [evalId, onTopicsLoaded, onKerLoaded])

  // Declared before the load effect so the id is set when load runs.
  useEffect(() => {
    shownId.current = evalId
    setEval(null)
    setStatements([])
    setMissing(false)
    setLoadError(null)
    return () => { shownId.current = null }
  }, [evalId])

  useEffect(() => { load() }, [load])

  // A statement validated from the evidence panel changes the admitted set and
  // marks the evaluation stale. The banner that says so is rendered here, so
  // this is where the reload has to happen.
  useEffect(() => onStatementsChanged(() => { load() }), [load])

  async function handleValidation(
    statementId: string, action: 'accepted' | 'rejected' | 'pending', reasonCode?: string,
  ) {
    // Optimistic UI update of the statement status.
    setStatements((prev) => prev.map((s) => s.id === statementId ? { ...s, status: action } : s))
    await axios.post(`/api/evaluation/${evalId}/validate`, {
      statement_id: statementId,
      action,
      ...(action === 'rejected' ? { reason_code: reasonCode } : {}),
    })
    // The verdict is now stale — re-fetch so the stale banner appears.
    // Ratings are NOT recomputed until the user presses Re-assess.
    const [evalRes, stmtRes] = await Promise.all([
      axios.get(`/api/evaluation/${evalId}`),
      axios.get(`/api/evaluation/${evalId}/statements`),
    ])
    setEval(evalRes.data)
    setStatements(stmtRes.data)
  }

  // Review is NOT re-assessment. It writes findings into their own stored object
  // and changes no rating, narrative or statement — the server refuses to store a
  // review that did. So this reloads to show the findings, and the assessment the
  // user is looking at is unchanged by construction.
  async function handleReview() {
    setReviewing(true)
    setReviewError(null)
    try {
      await axios.post(`/api/evaluations/${evalId}/review?scope=all`)
      await load()
    } catch (err: any) {
      setReviewError(
        detailText(err?.response?.data?.detail) ||
        'The review could not run. The assessment is unchanged.',
      )
    } finally {
      setReviewing(false)
    }
  }

  function handleReassess() {
    (beforeStart ?? ((go) => go()))(() => void runReassess())
  }

  async function runReassess() {
    setReassessing(true)
    try {
      setReassessStep({})
      const { data } = await axios.post(`/api/evaluation/${evalId}/reassess`)
      const jobId = data.job_id
      setReassessJob({ id: jobId, startedAt: Date.now() })
      // Poll the SSE stream to completion, then reload.
      await new Promise<void>((resolve) => {
        // Awaited: the stream needs a ticket first, because EventSource
        // cannot send the Authorization header every other request carries.
        void openStream(`/api/jobs/${jobId}/stream`).then((es) => {
          es.onmessage = (e) => {
            const m = /^\[STEP\] (\w+) (running|done)$/.exec(e.data.trim())
            if (m) { setReassessStep((s) => ({ ...s, [m[1]]: m[2] })); return }
            if (/^\[(DONE|ERROR|CANCELLED)\]/.test(e.data)) {
              es.close(); resolve()
            }
          }
          es.onerror = () => { es.close(); resolve() }
        }).catch(() => resolve())
      })
      load()
      } finally {
      setReassessing(false)
      setReassessStep({})
      setReassessJob(null)
      setStopping(false)
    }
  }

  async function stopReassess() {
    if (!reassessJob) return
    setStopping(true)
    try { await axios.post(`/api/jobs/${reassessJob.id}/cancel`) } catch { setStopping(false) }
  }

  async function setOverride(consideration_key: string, rating: string, rationale: string, references: Reference[]) {
    await axios.post(`/api/evaluation/${evalId}/override`, {
      consideration_key, rating, rationale, references,
    })
    load()
  }

  async function releaseOverride(consideration_key: string) {
    await axios.delete(`/api/evaluation/${evalId}/override/${consideration_key}`)
    load()
  }

  if (missing && !eval_) {
    return (
      <div role="alert" style={{ padding: 24, fontSize: 14 }}>
        <p style={{ margin: '0 0 8px' }}>This assessment is not available.</p>
        <a href={hashFor('console', ['ker'])} style={{ color: '#3f464c' }}>Back to the KERs tab</a>
      </div>
    )
  }
  if (loadError && !eval_) {
    return (
      <div role="alert" style={{ padding: 24, fontSize: 14 }}>
        <p style={{ margin: '0 0 8px' }}>{loadError}</p>
        <button onClick={() => { setLoadError(null); load() }}>Try again</button>
      </div>
    )
  }
  if (!eval_) return <div role="status" style={{ padding: 24 }}>Loading…</div>

  const overall = eval_.tailored_bh?.overall_ker_woe || 'Not Specified'
  const bpRating = eval_.tailored_bh?.biological_plausibility?.rating || 'Not Specified'
  const empRating = eval_.tailored_bh?.empirical_support?.rating || 'Not Specified'
  const quRating = eval_.tailored_bh?.quantitative_understanding?.rating || 'Not Specified'
  // Decided by the SERVER's matrix, passed down from the session. An
  // administrator can change what a curator may do, and this screen has to
  // follow that change rather than restate the shipped rule.
  const mayAssess = may ? may('assess') : (!rights || rights === 'full')
  const mayExport = may ? may('export') : true
  const activeOverrides = (eval_.rating_overrides || []).filter(o => !o.released)
  const overrideFor = (key: string) => activeOverrides.find(o => o.consideration_key === key)

  return (
    <div style={{ height: '100%', overflowY: 'auto', padding: '1.5rem', fontFamily: 'system-ui, sans-serif' }}>
      <div style={{ marginBottom: '1rem', display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ fontSize: '1rem', fontWeight: 700 }}>KER {eval_.ker_id} · v{eval_.version}</h2>
          <p style={{ fontSize: 13, color: '#6b7178' }}>
            <a href={eventUrl(eval_.upstream_ke.aop_wiki_id, eval_.upstream_ke.id)} target="_blank" rel="noreferrer" style={{ color: '#3f464c', textDecoration: 'none' }}>
              {eval_.upstream_ke.title}
            </a>
            {' → '}
            <a href={eventUrl(eval_.downstream_ke.aop_wiki_id, eval_.downstream_ke.id)} target="_blank" rel="noreferrer" style={{ color: '#3f464c', textDecoration: 'none' }}>
              {eval_.downstream_ke.title}
            </a>
          </p>
          <p style={{ fontSize: 12.5, color: '#6b7178' }}>
            <a href={hashFor('ke', [eval_.upstream_ke.id])} style={{ color: '#3f464c' }}>Upstream key event</a>
            {' · '}
            <a href={hashFor('ke', [eval_.downstream_ke.id])} style={{ color: '#3f464c' }}>Downstream key event</a>
          </p>
        </div>
        <ExportMenu
          reportHref={`/api/evaluation/${evalId}/report.html`}
          disabledReason={mayExport ? undefined : 'Exporting needs export rights in this project.'}
          items={kerExportItems(evalId, eval_.ker_id, eval_.version)} />
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 10, flexWrap: 'wrap' }}>
        {/* Handbook mode is the default: the three calls stand on their own and no
            combined per-KER value is asserted, because the Handbook defines none.
            Matrix mode shows Ponder's convenience indicator instead. */}
        {rollupMode === 'handbook' ? (
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            {([['Biological plausibility', bpRating],
               ['Empirical support', empRating],
               ['Quantitative understanding', quRating]] as [string, string][]).map(([label, rating]) => (
              <span key={label} style={{
                display: 'inline-flex', alignItems: 'center', gap: 6,
                ...pillStyle(rating), padding: '5px 12px', fontSize: 12.5,
              }}>
                {label}: {rating || 'n/a'}
              </span>
            ))}
          </div>
        ) : (
          <div style={{
            display: 'inline-flex', alignItems: 'center', gap: 8,
            ...pillStyle(overall), padding: '6px 14px', fontWeight: 700, fontSize: 14,
          }}>
            KER confidence summary indicator: {overall}{' '}
            {/* FE-06 / H-06: hard-coded until the backend ships `non_handbook` on the topic
                payload, at which point this badge keys off that flag instead. */}
            <span
              title="A Ponder convenience and an AOP-Wiki schema field (key-event-relationship/weight-of-evidence/value)."
              style={{ fontSize: 10.5, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em',
                       color: '#3f464c', background: '#f6f7f4', border: '1px solid #d7d9d3',
                       borderRadius: 4, padding: '1px 5px', marginLeft: 4, verticalAlign: 'middle' }}
            >not a Handbook element</span>
          </div>
        )}
      </div>

      {/* Second row, left-aligned under the ratings: how the call is read, how
          it is formed, and the way to re-derive it. These are about the
          ratings rather than part of them, so they sit below instead of
          competing for the same line. */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16, flexWrap: 'wrap' }}>
        <WoeModeSwitch mode={rollupMode} onChange={setRollupMode} />
        <WoeExplainerButton onClick={() => setExplainerOpen(true)} />
        {/* Tooltip on the wrapper — a disabled button gets no pointer events. */}
        {eval_.ratings_stale && mayAssess && (
          <span
            title={reassessing
              ? 'Re-evaluation in progress'
              : 'Re-evaluate all rated axes and prose topics from the current admissible evidence'}
            style={{ display: 'inline-flex' }}
          >
          <ConfirmAction
            label={reassessing ? 'Re-evaluating…' : '↻ Re-evaluate topics'}
            question="Re-evaluate the topics of this KER assessment?"
            consequence={REASSESS_COST_WARNING}
            confirmLabel="Yes, re-evaluate" block busy={reassessing}
            triggerStyle={{
              display: 'inline-flex', alignItems: 'center', gap: 6,
              background: reassessing ? '#9aa0a6' : '#3f464c', color: 'white',
              border: 'none', borderRadius: 8, padding: '6px 14px', fontSize: 13,
              cursor: reassessing ? 'wait' : 'pointer', fontWeight: 600,
            }}
            onConfirm={handleReassess} />
          </span>
        )}
      </div>

      {reassessing && reassessJob && (
        <div style={{ maxWidth: 680 }}>
          <OperationProgress
            label={`Reassessing KER ${eval_.ker_id}`}
            stage={reassessProgress.stage || REASSESS_STEPS.find((st) => reassessStep[st.key] === 'running')?.label || ''}
            percent={reassessProgress.percent} etaSeconds={reassessProgress.etaSeconds}
            startedAt={reassessJob.startedAt} onCancel={() => void stopReassess()} cancelling={stopping} />
        </div>
      )}

      {explainerOpen && (
        <WoeExplainerCard
          mode={rollupMode}
          bp={bpRating}
          empirical={empRating}
          qu={quRating}
          overall={overall}
          onModeChange={setRollupMode}
          onClose={() => setExplainerOpen(false)}
        />
      )}

      {eval_.ratings_stale && (
        <div style={{
          background: '#f8eabe', border: '1px solid #e0b73f', color: '#2b3136',
          padding: '8px 14px', borderRadius: 8, fontSize: 13, marginBottom: 16,
        }}>
          ⚠ The evidence set changed. Ratings and topic narratives may not reflect recent accept/reject actions — press <strong>Re-evaluate topics</strong> to re-derive them.
        </div>
      )}

      {tab === 'tailored' && eval_.tailored_bh && (
        <TailoredPanel
          mayAssess={mayAssess}
          tbh={eval_.tailored_bh}
          stale={eval_.ratings_stale}
          studyRecords={eval_.study_records}
          metaByPmcid={Object.fromEntries((eval_.articles_metadata || []).map(m => [m.pmcid, { pmid: m.pmid, doi: m.doi, apa: m.apa }]))}
          overrideFor={overrideFor}
          onSetOverride={setOverride}
          onReleaseOverride={releaseOverride}
        />
      )}
      {tab === 'topics' && (
        <TopicsPanel topics={eval_.topic_results || {}}
          strategyNarrative={strategy.narrative}
          ker={{ up: eval_.upstream_ke, down: eval_.downstream_ke }}
          articles={eval_.articles_metadata || []}
          references={eval_.references}
          onOpenWoe={onSection ? (key) => {
            onSection('tailored')
            requestAnimationFrame(() => document.getElementById(`woe-${key}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
          } : undefined} />
      )}
      {tab === 'statements' && (
        <StatementsPanel
          statements={statements}
          onValidate={handleValidation}
          metaByPmcid={Object.fromEntries((eval_.articles_metadata || []).map(m => [m.pmcid, { pmid: m.pmid, doi: m.doi, apa: m.apa }]))}
        />
      )}
      {tab === 'review' && (
        <ReviewPanel eval_={eval_} strategy={strategy} statements={statements} mayAssess={mayAssess}
          onChanged={(next) => { setStrategy(next); load() }} />
      )}
      {tab === 'findings' && (
        <ReviewFindingsPage
          reviews={eval_.reviews ?? []}
          statements={statements}
          reviewing={reviewing}
          error={reviewError}
          onRun={handleReview}
        />
      )}
      {tab === 'export' && <ExportPanel evalId={evalId} kerId={eval_.ker_id} version={eval_.version} />}
    </div>
  )
}

/**
 * The roll-up block, laid out rather than dumped as preformatted text.
 *
 * The backend now ships `rollup_parts` (axis ratings, the indicator, the
 * integration note and the advisory cross-check as separate fields). Records
 * written before that field existed carry only the text blob, so the same
 * structure is recovered from it: lines of the form "Label: Rating" become the
 * rating strip, the remaining prose becomes the note.
 */
function RollupRationale({ text, parts }: { text: string; parts?: RollupParts | null }) {
  const p = parts || parseRollup(text)
  const [mode, setMode] = useRollupMode()
  const [open, setOpen] = useState(false)
  const axisRating = (needle: RegExp) =>
    p.axes.find((a) => needle.test(a.label))?.rating
  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 10 }}>
        <strong style={{ fontSize: 13 }}>Roll-up rationale</strong>
        {/* Was a title-only hover, which showed nothing on many setups and could
            not hold a figure. It is a button now, and it opens the rule itself. */}
        <WoeExplainerButton onClick={() => setOpen(true)} label="how this call is formed" />
      </div>

      {open && (
        <WoeExplainerCard
          mode={mode}
          bp={axisRating(/biological plausibility/i)}
          empirical={axisRating(/empirical/i)}
          qu={axisRating(/quantitative/i)}
          overall={p.indicator?.rating}
          onModeChange={setMode}
          onClose={() => setOpen(false)}
        />
      )}

      {/* rating strip — the axes, then the indicator they roll up into */}
      {/* ESW-02: the page header honours the mode and this strip did not. In
          Handbook mode no combined per-KER value is asserted, so the indicator
          row is withheld here too; in Matrix mode it is shown and labelled as
          what it is. */}
      {(p.axes.length > 0 || (p.indicator && mode === 'matrix')) && (
        <div style={{
          margin: '10px 0', border: '1px solid #e4e5e0', borderRadius: 8,
          background: 'white', overflow: 'hidden', maxWidth: 520,
        }}>
          {p.axes.map((a) => (
            <div key={a.label} style={{
              display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12,
              padding: '7px 12px', borderBottom: '1px solid #f6f7f4',
            }}>
              <span style={{ fontSize: 12.5, color: '#3f464c' }}>
                {a.label}
                {a.qualifier && (
                  <span style={{ fontSize: 11, color: '#6b7178' }}> · {a.qualifier}</span>
                )}
              </span>
              <span style={{ ...pillStyle(a.rating), padding: '1px 9px', fontSize: 11.5 }}>{a.rating}</span>
            </div>
          ))}
          {p.indicator && mode === 'matrix' && (
            <div style={{
              display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12,
              padding: '8px 12px', background: '#fcfcfb',
            }}>
              <span style={{ fontSize: 12.5, fontWeight: 700, color: '#1f2328' }}>
                {p.indicator.label}
                <span style={{ fontSize: 10.5, fontWeight: 600, textTransform: 'uppercase',
                               letterSpacing: '0.04em', color: '#3f464c', background: '#f6f7f4',
                               border: '1px solid #d7d9d3', borderRadius: 4, padding: '1px 5px',
                               marginLeft: 6 }}>not a Handbook element</span>
              </span>
              <span style={{ ...pillStyle(p.indicator.rating), padding: '2px 10px', fontSize: 12, fontWeight: 700 }}>
                {p.indicator.rating}</span>
            </div>
          )}
        </div>
      )}

      {p.integration_note && (
        <p style={{ fontSize: 12.5, color: '#4b5157', lineHeight: 1.65, margin: '0 0 8px', maxWidth: PROSE_MAX }}>
          {p.integration_note}
        </p>
      )}

      {p.cross_check.length > 0 && (
        <div style={{
          fontSize: 11.5, color: '#7d5200', background: '#f8eabe', border: '1px solid #f6e1a2',
          borderRadius: 6, padding: '6px 10px', maxWidth: PROSE_MAX, lineHeight: 1.55,
        }}>
          <strong>Advisory cross-check</strong> — the deterministic ordinal anchor disagreed with the
          model's call on {p.cross_check.length === 1 ? 'one axis' : `${p.cross_check.length} axes`};
          the model's call was retained.
          <ul style={{ margin: '4px 0 0 1rem', padding: 0 }}>
            {p.cross_check.map((c, i) => <li key={i}>{c}</li>)}
          </ul>
        </div>
      )}

      {p.override_notes.length > 0 && (
        <div style={{ fontSize: 11.5, color: '#7d5200', marginTop: 6, lineHeight: 1.55 }}>
          {p.override_notes.map((o, i) => <div key={i}>{o}</div>)}
        </div>
      )}
    </div>
  )
}

const RATING_WORDS = ['High', 'Moderate', 'Low', 'Not Specified']

/** Recover the rating strip from a legacy rationale blob. */
function parseRollup(text: string): RollupParts {
  const axes: RollupParts['axes'] = []
  let indicator: RollupParts['indicator'] = null
  const prose: string[] = []
  const crossCheck: string[] = []
  let methodNote = ''
  for (const raw of (text || '').split('\n')) {
    const line = raw.trim()
    if (!line) continue
    if (/^Advisory ordinal cross-check/i.test(line)) {
      const body = line.split(':').slice(1).join(':').trim()
      for (const piece of body.split(';')) if (piece.trim()) crossCheck.push(piece.trim())
      continue
    }
    const m = line.match(/^(.+?):\s+(High|Moderate|Low|Not Specified)\b(.*)$/)
    if (m && RATING_WORDS.includes(m[2])) {
      const label = m[1].trim()
      const qualifier = m[3].replace(/[()]/g, '').trim()
      if (/overall|indicator/i.test(label)) indicator = { label, rating: m[2] }
      else axes.push({ label, rating: m[2], qualifier: qualifier || undefined })
      continue
    }
    if (!methodNote && /NOT a Handbook|convenience|BP-anchored|most influential/i.test(line)) {
      methodNote = line
      continue
    }
    prose.push(line)
  }
  return {
    method_note: methodNote,
    axes,
    indicator,
    integration_note: prose.join(' '),
    cross_check: crossCheck,
    override_notes: [],
  }
}

/** The export menu's items for one KER assessment. */
export function kerExportItems(evalId: string, kerId: string, version: number) {
  return standardExportItems({
    base: `/api/evaluation/${evalId}`, stem: `KER-${kerId}-v${version}`,
    txtHref: `/api/evaluation/${evalId}/report`,
    logHref: `/api/evaluation/${evalId}/session-log`,
  })
}

/** The export formats, as a page rather than only a header menu. */
export function ExportPanel({ evalId, kerId = evalId.slice(0, 8), version = 1 }: {
  evalId: string
  kerId?: string
  version?: number
}) {
  const items = kerExportItems(evalId, kerId, version)
  return (
    <div style={{ maxWidth: 720 }}>
      <h3 style={{ fontSize: 14, fontWeight: 700, marginBottom: 4 }}>Export</h3>
      <p style={{ fontSize: 12.5, color: '#6b7178', marginBottom: 14, lineHeight: 1.6 }}>
        Each export is generated from the stored evaluation at download time, so it always reflects
        the current accept/reject state and any human overrides in force.
      </p>
      <p style={{ margin: '0 0 12px' }}>
        <a href={`/api/evaluation/${evalId}/report.html`} target="_blank" rel="noreferrer"
           style={{ fontSize: 13, color: '#3f464c' }}>
          View full report<span style={srOnly}> (opens in a new tab)</span></a>
      </p>
      {items.map((it) => {
        const box: React.CSSProperties = {
          display: 'block', textDecoration: 'none', border: '1px solid #e4e5e0',
          borderRadius: 8, padding: '10px 14px', marginBottom: 8, background: 'white',
        }
        return (
          <a
            key={it.id}
            href={it.href}
            {...(it.download ? { download: it.download } : {})}
            style={box}
          >
            <div style={{ fontSize: 13, fontWeight: 600, color: '#3f464c' }}>{it.title}</div>
            <div style={{ fontSize: 12, color: '#6b7178', marginTop: 2, lineHeight: 1.55 }}>{it.note}</div>
          </a>
        )
      })}
    </div>
  )
}

export function TailoredPanel({
  tbh, stale, studyRecords, metaByPmcid, overrideFor, onSetOverride, onReleaseOverride,
  mayAssess = true,
}: {
  tbh: TailoredBH
  stale: boolean
  mayAssess?: boolean
  studyRecords?: StudyEvidenceRecord[] | null
  metaByPmcid?: Record<string, { pmid?: string; doi?: string }>
  overrideFor: (key: string) => RatingOverride | undefined
  onSetOverride: (key: string, rating: string, rationale: string, references: Reference[]) => Promise<void>
  onReleaseOverride: (key: string) => void
}) {
  const anchorData = useAnchorContext()
  const anchors = anchorData?.anchors
  const quAxis = tbh.quantitative_understanding || tbh.essentiality
  const entries: [string, Consideration][] = [
    ['Biological Plausibility', tbh.biological_plausibility],
    ['Empirical Support', tbh.empirical_support],
    ...(quAxis ? ([['Quantitative Understanding', quAxis]] as [string, Consideration][]) : []),
  ]
  return (
    <div>
      {stale && (
        <p style={{ fontSize: 12, color: '#3f464c', marginBottom: 10, maxWidth: PROSE_MAX }}>
          Ratings below are stale — re-assess to refresh.
        </p>
      )}
      <div style={{
        background: '#fcfcfb', borderRadius: 8, padding: 12, marginBottom: 16, fontSize: 13,
        maxWidth: PROSE_MAX,
      }}>
        <RollupRationale text={tbh.rollup_rationale} parts={tbh.rollup_parts} />
      </div>
      {entries.map(([label, cr]) => {
        const okey = OVERRIDE_KEY[label]
        const ov = overrideFor(okey)
        return (
          <div key={label} id={`woe-${okey}`} style={{ borderLeft: `4px solid ${toneOf(cr.rating).fg}`, paddingLeft: 12, marginBottom: 20, opacity: stale ? 0.85 : 1 }}>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 6, flexWrap: 'wrap' }}>
              <strong>{label}</strong>
              <span style={{ ...pillStyle(ov ? ov.rating : cr.rating), padding: '2px 8px', fontSize: 12 }}>
                {ov ? ov.rating : cr.rating}
              </span>
              {cr.n_distinct_sources != null ? (
                <span style={{ fontSize: 12, color: '#6b7178' }}
                  title="Distinct Open Access articles behind the supporting statements. A count only: it tests neither independence between the articles, nor consistency, nor risk of bias, so three reviews of the same primary studies count as three.">
                  distinct supporting sources: {cr.n_distinct_sources}
                </span>
              ) : (
                <span style={{ fontSize: 12, color: '#6b7178' }}
                  title="The count of distinct supporting sources was not recorded on this evaluation; only the band derived from it is available.">
                  source count not recorded
                </span>
              )}
              {ov && (
                <span style={{ background: '#eceeea', color: '#3f464c', padding: '2px 8px', borderRadius: 999, fontSize: 11, fontWeight: 600 }}>
                  human override
                </span>
              )}
            </div>
            <BoundNarrative
              text={cr.narrative}
              topicKey={label.toLowerCase().replace(/ /g, '_')}
              anchors={anchors}
              cards={anchorData?.cards}
              style={{ fontSize: 13, marginBottom: 6, lineHeight: 1.65, maxWidth: PROSE_MAX }}
            />

            {/* The evidence base, characterised in its own call. No grade: the
                Handbook's unit is a call plus its rationale, and a second scale
                here would read as a competing verdict. */}
            {cr.evidence_appraisal && (cr.evidence_appraisal.reasoning || cr.evidence_appraisal.evidence_character) && (
              <div style={{
                border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px',
                marginBottom: 8, background: '#fcfcfb',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: 12 }}>Evidence base</strong>
                  {cr.evidence_appraisal.evidence_character && (
                    <span
                      title={CHARACTER_HELP[cr.evidence_appraisal.evidence_character] || undefined}
                      style={{
                        fontSize: 11, fontWeight: 600, padding: '1px 8px', borderRadius: 10,
                        background: cr.evidence_appraisal.evidence_character === 'direct' ? '#d9e8cf'
                          : cr.evidence_appraisal.evidence_character === 'mixed' ? '#f0f1ee'
                          : cr.evidence_appraisal.evidence_character === 'indirect' ? '#f8eabe' : '#f6f7f4',
                        color: cr.evidence_appraisal.evidence_character === 'direct' ? '#35611f'
                          : cr.evidence_appraisal.evidence_character === 'mixed' ? '#1f2328'
                          : cr.evidence_appraisal.evidence_character === 'indirect' ? '#7d5200' : '#4b5157',
                      }}
                    >{cr.evidence_appraisal.evidence_character} evidence</span>
                  )}
                  <span style={{ fontSize: 10.5, color: '#6b7178' }}
                    title="Written by a call separate from the rating, so it reads the evidence rather than defending the rating. It describes the evidence base; it does not grade it, and it sets no rating.">
                    characterisation, from a separate call
                  </span>
                </div>
                {cr.evidence_appraisal.reasoning && (
                  <p style={{ fontSize: 12, color: '#4b5157', margin: '4px 0 0', lineHeight: 1.6, maxWidth: PROSE_MAX }}>
                    {cr.evidence_appraisal.reasoning}
                  </p>
                )}
                {cr.evidence_appraisal.counts_caveat && (
                  <p style={{ fontSize: 11.5, color: '#7d5200', margin: '4px 0 0', lineHeight: 1.55, maxWidth: PROSE_MAX }}>
                    On the counts: {cr.evidence_appraisal.counts_caveat}
                  </p>
                )}
                {cr.evidence_appraisal.what_would_strengthen_it && (
                  <p style={{ fontSize: 11.5, color: '#6b7178', margin: '4px 0 0', lineHeight: 1.55, maxWidth: PROSE_MAX }}>
                    Would strengthen it: {cr.evidence_appraisal.what_would_strengthen_it}
                  </p>
                )}
              </div>
            )}

            {/* FE-13 / V-01 + V-08 + H-16: effort AND yield. "No counter-evidence" is
                only informative next to how hard the pipeline looked for it. */}
            <p style={{ fontSize: 12, color: '#4b5157', marginBottom: 8, maxWidth: PROSE_MAX }}>
              <em>
                {cr.supporting_statement_ids.length} supporting · {cr.counter_statement_ids.length} counter
                {cr.counter_queries_issued != null
                  ? <> · {cr.counter_queries_issued} counter {cr.counter_queries_issued === 1 ? 'query' : 'queries'} issued</>
                  : <> · <span title="Whether disconfirming evidence was actively searched is not yet recorded (V-01).">counter-search effort not recorded</span></>}
                {cr.n_admissible != null
                  ? <> · rated over {cr.n_admissible} admissible, {cr.n_accepted ?? 0} human-validated</>
                  : null}
              </em>
            </p>
            {/* FE-14 / V-06: absence of evidence is not evidence of absence. The text is the
                backend's own sentence. A three-way ternary here used to label every axis
                with any other reason as "counter-evidence only", which was false for an
                axis whose reason was that no Open Access full text was indexed. */}
            {cr.empty_reason && (
              <p style={{ fontSize: 12, marginBottom: 8, maxWidth: PROSE_MAX }}>
                <span style={{
                  background: '#f6f7f4', color: '#4b5157', border: '1px solid #c9ccc6',
                  borderRadius: 10, padding: '2px 8px', fontSize: 11.5,
                }}>
                  {cr.empty_reason}
                </span>
              </p>
            )}
            {/* FE-15 / V-07: the literature may argue against the link. Never a rating value. */}
            {cr.contradiction && (
              <p style={{
                fontSize: 12, color: '#8d3621', background: '#f3d0c3', border: '1px solid #f3cdbd',
                padding: '6px 10px', borderRadius: 6, marginBottom: 8, lineHeight: 1.6,
                maxWidth: PROSE_MAX,
              }}>
                <strong>Evidence inconsistent with the asserted upstream → downstream direction.</strong>{' '}
                {cr.contradiction.narrative}
                {cr.contradiction.statement_ids.length > 0 && (
                  <span style={{ color: '#7d3122' }}> ({cr.contradiction.statement_ids.length} statements)</span>
                )}
              </p>
            )}
            {/* FE-17 / H-03: the Handbook Table-3 records behind an empirical-support call. */}
            {label === 'Empirical Support' && <StudyRecordTable records={studyRecords} metaByPmcid={metaByPmcid} />}
            {cr.uncertainties && (
              <p style={{
                fontSize: 12, color: '#7d5200', background: '#f8eabe', padding: '6px 10px',
                borderRadius: 6, maxWidth: PROSE_MAX, lineHeight: 1.6,
              }}>
                ⚠ <strong>Uncertainties:</strong> {cr.uncertainties}
              </p>
            )}
            {mayAssess && <OverrideControl
              axisLabel={label}
              currentRating={cr.rating}
              override={ov}
              onSet={(rating, rationale, references) => onSetOverride(okey, rating, rationale, references)}
              onRelease={() => onReleaseOverride(okey)}
            />}
          </div>
        )
      })}
    </div>
  )
}

type Reference = { type: 'doi' | 'pmid'; value: string }

export function OverrideControl({
  axisLabel, currentRating, override, onSet, onRelease,
}: {
  axisLabel: string
  currentRating: string
  override?: RatingOverride
  onSet: (rating: string, rationale: string, references: Reference[]) => Promise<void>
  onRelease: () => void
}) {
  const [open, setOpen] = useState(false)
  const nameOf = usePersonNames([override?.overridden_by])

  const dialog = open && (
    <OverrideDialog axisLabel={axisLabel} currentRating={currentRating} onSet={onSet} onClose={() => setOpen(false)} />
  )

  if (override) {
    const refs = (override.references && override.references.length)
      ? override.references
      : (override.apa7 || override.doi || override.pmid
          ? [{ kind: override.doi ? 'doi' : 'pmid',
               value: override.doi || override.pmid || '',
               apa7: override.apa7 || null }]
          : [])
    return (
      <>
      <div style={{
        fontSize: 12, color: '#7d5200', marginTop: 6, background: '#f8eabe',
        border: '1px solid #f6e1a2', borderLeft: '4px solid #7d5200',
        borderRadius: 8, padding: '8px 11px', lineHeight: 1.6,
      }}>
        <div style={{ fontWeight: 700, textTransform: 'uppercase', fontSize: 10.5,
                      letterSpacing: '0.04em', marginBottom: 3 }}>
          Human override
        </div>
        Overridden to <strong>{override.rating}</strong> by {nameOf(override.overridden_by)} — {override.rationale}
        {refs.length > 0 && (
          <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
            {refs.map((r, i) => (
              <li key={i} style={{ color: '#7d5200' }}>
                {r.apa?.reference_html
                  ? <ApaHtml html={r.apa.reference_html} />
                  : r.apa7 || `${(r.type || r.kind || 'ref').toUpperCase()}: ${r.value}`}
                {r.access && <span> ({r.access})</span>}
                {!r.apa7 && !r.apa && (
                  <span title="Europe PMC could not resolve this identifier to a citation; it is kept as the expert entered it."
                        style={{ color: '#7d5200' }}> (unresolved)</span>
                )}
              </li>
            ))}
          </ul>
        )}{' '}
        <ConfirmAction label="release" confirmLabel="Yes, release" block
          question="Release this override?"
          consequence="The rating goes back to the one the assessment reached."
          triggerStyle={{ marginLeft: 6, fontSize: 11, background: 'none', border: '1px solid #f6e1a2', borderRadius: 6, padding: '2px 8px', cursor: 'pointer', color: '#7d5200' }}
          onConfirm={onRelease} />
      </div>
      {dialog}
      </>
    )
  }

  return (
    <>
    <button onClick={() => setOpen(true)} style={{ marginTop: 6, fontSize: 11, background: 'none', border: '1px solid #e4e5e0', borderRadius: 6, padding: '3px 10px', cursor: 'pointer', color: '#4b5157' }}>
      ✎ Override rating
    </button>
    {dialog}
    </>
  )
}

const SAVED_OVERRIDE = 'The override is saved. Reassessing will read these references.'

/**
 * The override form as a dialog. An override overrules the assessment, so it
 * asks for the new rating, the reason and at least one reference the next
 * reassessment will read.
 */
function OverrideDialog({ axisLabel, currentRating, onSet, onClose }: {
  axisLabel: string
  currentRating: string
  onSet: (rating: string, rationale: string, references: Reference[]) => Promise<void>
  onClose: () => void
}) {
  const [rating, setRating] = useState(currentRating)
  const [rationale, setRationale] = useState('')
  const [rationaleTouched, setRationaleTouched] = useState(false)
  const [rows, setRows] = useState<RefRow[]>(() => [newRow()])
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')
  const dialog = useDialog<HTMLDivElement>({ onDismiss: onClose })
  const canSave = rationale.trim() !== '' && rowsReady(rows) && !saving

  async function save() {
    setSaving(true); setError('')
    try {
      await onSet(rating, rationale.trim(), rowsToReferences(rows))
      setSaved(true)
    } catch (e) {
      setError(apiError(e, 'The override was not saved.'))
    } finally { setSaving(false) }
  }

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(31,35,40,.45)', zIndex: 1200,
                  display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} role="dialog" aria-modal="true"
        aria-labelledby="override-title" tabIndex={-1}
        style={{ background: 'white', borderRadius: 10, padding: 20, width: 'min(640px, 92vw)',
                 maxHeight: '90vh', overflowY: 'auto', fontSize: 13, color: '#2b3136' }}>
        <h2 id="override-title" style={{ fontSize: '1.05rem', margin: '0 0 12px' }}>Override rating: {axisLabel}</h2>
        {saved ? (
          <>
            <div role="status" style={{ padding: '10px 12px', background: '#dcefd0', color: '#27501a', borderRadius: 8 }}>
              {SAVED_OVERRIDE}
            </div>
            <div style={{ marginTop: 14, textAlign: 'right' }}>
              <button type="button" onClick={onClose} style={dialogButton(true)}>Close</button>
            </div>
          </>
        ) : (
          <>
            <p style={{ margin: '0 0 12px' }}>
              Current rating: <span style={{ ...pillStyle(currentRating), padding: '2px 10px', fontSize: 12 }}>{currentRating}</span>
            </p>
            <fieldset style={{ border: 'none', padding: 0, margin: '0 0 12px' }}>
              <legend style={{ fontWeight: 700, marginBottom: 6, padding: 0 }}>New rating</legend>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {RATINGS.map((r) => (
                  <label key={r} style={{ ...pillStyle(r), padding: '4px 12px', fontSize: 12.5, cursor: 'pointer',
                                          display: 'inline-flex', alignItems: 'center', gap: 6,
                                          outline: rating === r ? `2px solid ${toneOf(r).fg}` : 'none', outlineOffset: 2 }}>
                    <input type="radio" name="override-rating" value={r} checked={rating === r}
                      onChange={() => setRating(r)} />
                    {r}
                  </label>
                ))}
              </div>
            </fieldset>
            <label htmlFor="override-rationale" style={{ display: 'block', fontWeight: 700, marginBottom: 4 }}>Rationale</label>
            <textarea id="override-rationale" value={rationale} rows={6}
              onChange={(e) => setRationale(e.target.value)} onBlur={() => setRationaleTouched(true)}
              aria-required="true" aria-describedby="override-rationale-note"
              style={{ fontSize: 12.5, padding: '8px 10px', borderRadius: 6, border: '1px solid #c9ccc6',
                       lineHeight: 1.55, width: '100%', boxSizing: 'border-box', fontFamily: 'inherit', resize: 'vertical' }} />
            <div id="override-rationale-note" style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, margin: '3px 0 12px' }}>
              <span style={{ color: '#8d3621' }}>{rationaleTouched && !rationale.trim() ? 'Add the reason for the new rating' : ''}</span>
              <span style={{ color: '#6b7178' }}>{rationale.length} {rationale.length === 1 ? 'character' : 'characters'}</span>
            </div>
            <div style={{ fontWeight: 700, marginBottom: 6 }}>Supporting references</div>
            <ReferenceRows rows={rows} setRows={setRows} idPrefix="override" />
            {error && <div role="alert" style={{ marginTop: 10, color: '#8d3621' }}>{error}</div>}
            <div style={{ marginTop: 16, display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button type="button" onClick={onClose} style={dialogButton(false)}>Cancel</button>
              <button type="button" disabled={!canSave} onClick={() => void save()} style={dialogButton(true, !canSave)}>
                {saving ? 'Saving…' : 'Save override'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

function dialogButton(primary: boolean, disabled = false): React.CSSProperties {
  return {
    fontSize: 12.5, padding: '6px 14px', borderRadius: 6, cursor: disabled ? 'not-allowed' : 'pointer',
    border: primary ? 'none' : '1px solid #c9ccc6',
    background: primary ? (disabled ? '#c9ccc6' : '#1f2328') : 'white',
    color: primary ? 'white' : '#4b5157',
  }
}

// Ponder's KER report order (Handbook §3 section sequence, design §7)
// Left-panel navigation. Section order is the review path: how the evidence was
// collected, what was collected, how it was rated, then the exports.
export type Section =
  | 'review' | 'statements' | 'tailored' | 'topics' | 'findings' | 'export'

export const SECTIONS: { key: Section; label: string; icon: NavIconName }[] = [
  { key: 'review',     label: 'Review strategy', icon: 'assessment' },
  { key: 'tailored',   label: 'WoE evaluation',  icon: 'woe' },
  { key: 'topics',     label: 'KER page',        icon: 'page' },
  // Its own page, not a band on every section: a review is a separate object with
  // its own provenance, and showing it beside the assessment invites it to be read
  // as part of the assessment.
  { key: 'findings',   label: 'Review findings', icon: 'assessment' },
  // Evidence is the supporting material; Export closes the list.
  { key: 'statements', label: 'Evidence',        icon: 'bank' },
  { key: 'export',     label: 'Export',          icon: 'export' },
]

// The KER-page sub-navigation mirrors the AOP-Wiki KER page table of contents,
// including its two grouping headers that are not themselves topics.
export const KER_PAGE_TOC: ({ group: string } | { key: string; indent?: boolean })[] = [
  { group: 'KE Relationship Overview' },
  { key: 'aops_referencing', indent: true },
  { key: 'taxonomic_applicability', indent: true },
  { key: 'sex_applicability', indent: true },
  { key: 'life_stage_applicability', indent: true },
  { key: 'ker_description' },
  { key: 'evidence_strategy' },
  { group: 'Evidence Supporting this KER' },
  { key: 'biological_plausibility', indent: true },
  { key: 'empirical_support', indent: true },
  { key: 'uncertainties_inconsistencies', indent: true },
  { key: 'modulating_factors' },
  { key: 'quantitative_understanding' },
  { key: 'response_response_relationship', indent: true },
  { key: 'time_scale', indent: true },
  { key: 'feedback_loops', indent: true },
  { key: 'domain_of_applicability' },
]

const TOPIC_ORDER: [string, string][] = [
  ['aops_referencing', 'AOPs Referencing Relationship'],
  ['taxonomic_applicability', 'Taxonomic Applicability'],
  ['sex_applicability', 'Sex Applicability'],
  ['life_stage_applicability', 'Life Stage Applicability'],
  ['ker_description', 'KER Description'],
  ['evidence_strategy', 'Evidence Collection Strategy'],
  ['biological_plausibility', 'Biological Plausibility'],
  ['empirical_support', 'Empirical Evidence'],
  ['uncertainties_inconsistencies', 'Uncertainties and Inconsistencies'],
  ['modulating_factors', 'Known Modulating Factors'],
  ['quantitative_understanding', 'Quantitative Understanding'],
  ['response_response_relationship', 'Response-response Relationship'],
  ['time_scale', 'Time-scale'],
  ['feedback_loops', 'Known Feedforward/Feedback Loops'],
  ['domain_of_applicability', 'Domain of Applicability'],
]

/** Topic key → display label, derived from the report topic order. */
export const TOPIC_LABELS: Record<string, string> =
  Object.fromEntries(TOPIC_ORDER) as Record<string, string>

function eventUrl(aopWikiId: string | null | undefined, fallbackId: string): string {
  return aopWikiKeUrl(aopWikiId || fallbackId || '')
}

/**
 * The stages of a re-assessment, named when the server sends no stage of its own.
 *
 * Four stages, which is what a re-assessment actually has: it re-derives the
 * ratings and re-writes the prose over evidence that is already retrieved, so
 * there is no fetch and no search to report. Driven by the backend's
 * `[STEP] <key> <running|done>` events, the same protocol the full run uses,
 * rather than by matching log prose.
 */
const REASSESS_STEPS = [
  { key: 'load', label: 'Load evidence' },
  { key: 'ratings', label: 'Re-derive ratings' },
  { key: 'topics', label: 'Rewrite topics' },
  { key: 'save', label: 'Save' },
]

function RefCell({ refs }: { refs?: any[] }) {
  if (!refs || refs.length === 0) return <>—</>
  return (
    <>
      {refs.map((r, i) => {
        const label = r.label || r.pmcid || 'ref'
        const url = r.url || paperUrl(r.pmcid, r.pmid, r.doi)
        return (
          <span key={i}>
            {i > 0 && '; '}
            {url ? <a href={url} target="_blank" rel="noreferrer" style={{ color: '#3f464c' }}>{label}</a> : label}
          </span>
        )
      })}
    </>
  )
}

/** The three rated axes: the KER page shows the call, and the WoE evaluation page holds the reasoning. */
const WOE_AXES = new Set(['biological_plausibility', 'empirical_support', 'quantitative_understanding'])

/** The server escapes reference_html (only <em> and a DOI link survive), so it is injected as markup. */
function ApaHtml({ html }: { html: string }) {
  return <span dangerouslySetInnerHTML={{ __html: html }} />
}

/** Used references only, in the order the server gives; the unused ones sit in a collapsed block with their reasons. */
export function ReferenceList({ articles, references }: {
  articles: EvalData['articles_metadata']
  references?: EvalData['references']
}) {
  const byId = new Map(articles.map((a) => [a.pmcid, a]))
  // Without the payload field the list is every retrieved article, as before.
  const rows = references
    ? references.used.map((u) => ({ pmcid: u.pmcid, apa: u.apa || byId.get(u.pmcid)?.apa, article: byId.get(u.pmcid) }))
    : articles.map((a) => ({ pmcid: a.pmcid, apa: a.apa, article: a }))
  const unused = references?.unused || []
  return (
    <section aria-label="References" style={{ marginTop: 8 }}>
      <strong style={{ fontSize: 14 }}>References</strong>
      {rows.length === 0 ? (
        <p style={{ fontSize: 12.5, color: '#6b7178', margin: '4px 0' }}>Not completed</p>
      ) : (
        <ol style={{ margin: '6px 0 0', paddingLeft: 22, fontSize: 12.5, lineHeight: 1.65 }}>
          {rows.map(({ pmcid, apa, article: a }) => {
            if (apa?.reference_html) return <li key={pmcid}><ApaHtml html={apa.reference_html} /></li>
            if (apa?.reference) return <li key={pmcid}>{apa.reference}</li>
            if (!a) return <li key={pmcid}>{pmcid}</li>
            const url = paperUrl(a.pmcid, a.pmid, a.doi)
            const who = a.authors?.length > 3 ? `${a.authors.slice(0, 3).join(', ')} et al.` : (a.authors || []).join(', ')
            return (
              <li key={pmcid}>
                {who}{who ? ' ' : ''}({a.year || 'n.d.'}). {url
                  ? <a href={url} target="_blank" rel="noreferrer" style={{ color: '#3f464c' }}>{a.title}</a>
                  : a.title}
              </li>
            )
          })}
        </ol>
      )}
      {unused.length > 0 && (
        <details style={{ marginTop: 10, fontSize: 12.5, color: '#4b5157' }}>
          <summary style={{ cursor: 'pointer' }}>References not used ({unused.length})</summary>
          <ul style={{ margin: '6px 0 0', paddingLeft: 22, lineHeight: 1.65 }}>
            {unused.map((u) => (
              <li key={u.pmcid}>
                {u.title || byId.get(u.pmcid)?.title || u.pmcid}: {u.label || u.reason}
                {u.detail && <span style={{ color: '#6b7178' }}>. {u.detail}</span>}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  )
}

function TopicsPanel({ topics, strategyNarrative, ker, articles, references, onOpenWoe }: {
  topics: Record<string, TopicResult>
  /** The same narrative the Review strategy tab opens with. */
  strategyNarrative?: string
  ker: { up: EvalData['upstream_ke']; down: EvalData['downstream_ke'] }
  articles: EvalData['articles_metadata']
  references?: EvalData['references']
  onOpenWoe?: (key: string) => void
}) {
  const anchorData = useAnchorContext()
  const anchors = anchorData?.anchors
  const aopRows = useAopRows((topics.aops_referencing?.table_rows?.length ?? 0) > 0)
  const present = TOPIC_ORDER.filter(([k]) => topics[k])
  if (present.length === 0) {
    return <p style={{ fontSize: 13, color: '#6b7178' }}>No topics were produced for this evaluation.</p>
  }
  const isApplic = (k: string) => k.endsWith('_applicability') && k !== 'domain_of_applicability'
  return (
    <div>
      <section aria-label="Key events of this relationship" style={{ marginBottom: 20 }}>
        <strong style={{ fontSize: 14 }}>Key events of this relationship</strong>
        <ul style={{ margin: '6px 0 0', paddingLeft: 18, fontSize: 13, lineHeight: 1.7 }}>
          {([['Upstream', ker.up], ['Downstream', ker.down]] as const).map(([role, ke]) => (
            <li key={role}>{role}: <a href={hashFor('ke', [ke.aop_wiki_id || ke.id])}
              style={{ color: '#3f464c' }}>{ke.title}</a></li>
          ))}
        </ul>
      </section>
      {present.map(([key, label]) => {
        const t = topics[key]
        return (
          <div key={key} id={`topic-${key}`} style={{ borderLeft: `4px solid ${t.rating ? toneOf(t.rating).fg : '#9aa0a6'}`, paddingLeft: 12, marginBottom: 20 }}>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
              <strong style={{ fontSize: 14 }}>{label}</strong>
              {t.rating && (
                <span style={{ ...pillStyle(t.rating), padding: '2px 8px', fontSize: 12 }}>{t.rating}</span>
              )}
            </div>
            {WOE_AXES.has(key) && onOpenWoe && (
              <p style={{ fontSize: 12.5, margin: '6px 0' }}>
                <button type="button" onClick={() => onOpenWoe(key)}
                  style={{ background: 'none', border: 'none', padding: 0, font: 'inherit',
                           color: '#3f464c', textDecoration: 'underline', cursor: 'pointer' }}>
                  Read the reasoning in the WoE evaluation</button>
              </p>
            )}
            {(t.narrative || (key === 'evidence_strategy' && strategyNarrative)) && !(WOE_AXES.has(key) && onOpenWoe) && (
              <BoundNarrative
                text={key === 'evidence_strategy' && strategyNarrative ? strategyNarrative : t.narrative}
                topicKey={key}
                anchors={anchors}
                cards={anchorData?.cards}
                style={{ fontSize: 13, lineHeight: 1.65, whiteSpace: 'pre-wrap', margin: '6px 0' }}
              />
            )}
            {Array.isArray(t.extra?.by_species) && t.extra.by_species.length > 0 && (
              <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12, margin: '6px 0' }}>
                <thead><tr style={{ background: '#3f464c', color: '#ffffff' }}>
                  <th style={{ padding: '4px 8px', textAlign: 'left' }}>Species</th>
                  <th style={{ padding: '4px 8px', textAlign: 'left' }}>Dose</th>
                  <th style={{ padding: '4px 8px', textAlign: 'left' }}>Temporal</th>
                  <th style={{ padding: '4px 8px', textAlign: 'left' }}>Incidence</th>
                  <th style={{ padding: '4px 8px', textAlign: 'left' }}>Note</th>
                </tr></thead>
                <tbody>
                  {t.extra.by_species.map((s: any, i: number) => (
                    <tr key={i}>
                      <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{s.species}</td>
                      <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{s.dose}</td>
                      <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{s.temporal}</td>
                      <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{s.incidence}</td>
                      <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{s.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {key === 'aops_referencing' && (
              t.no_evidence || t.table_rows.length === 0 ? (
                <p style={{ fontSize: 12, fontStyle: 'italic', color: '#6b7178' }}>No referencing AOPs could be resolved from AOP-Wiki.</p>
              ) : (
                <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12, margin: '6px 0' }}>
                  <thead><tr style={{ background: '#3f464c', color: '#ffffff' }}>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>AOP</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Title</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Adjacency</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Licence</th>
                  </tr></thead>
                  <tbody>
                    {t.table_rows.map((r, i) => (
                      <tr key={i}>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>
                          <a href={r.url || aopWikiAopUrl(r.aop_id)} target="_blank" rel="noreferrer" style={{ color: '#3f464c' }}>AOP {r.aop_id}</a>
                          {aopRecordFor(aopRows, r.aop_id) && (
                            <> · <a href={hashFor('aop', [aopRecordFor(aopRows, r.aop_id)!.id])} style={{ color: '#3f464c' }}>AOP workspace</a></>
                          )}
                        </td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.title || 'n/a'}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.adjacency || 'n/a'}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.wiki_license || r.author_status || 'n/a'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )
            )}
            {isApplic(key) && (
              t.no_evidence || t.table_rows.length === 0 ? (
                <p style={{ fontSize: 12, fontStyle: 'italic', color: '#6b7178' }}>No evidence found in the retrieved Open Access literature.</p>
              ) : key !== 'taxonomic_applicability' ? (
                <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12, margin: '6px 0' }}>
                  <thead><tr style={{ background: '#3f464c', color: '#ffffff' }}>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Term</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Evidence</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>References</th>
                  </tr></thead>
                  <tbody>
                    {t.table_rows.map((r, i) => (
                      <tr key={i}>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.term}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.evidence}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}><RefCell refs={r.references} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12, margin: '6px 0' }}>
                  <thead><tr style={{ background: '#3f464c', color: '#ffffff' }}>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Term</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>NCBI ID</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Evidence</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>References</th>
                  </tr></thead>
                  <tbody>
                    {t.table_rows.map((r, i) => (
                      <tr key={i}>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.term}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.ncbi_id ? (r.ncbi_url ? <a href={r.ncbi_url} target="_blank" rel="noreferrer">{r.ncbi_id}</a> : r.ncbi_id) : 'n/a'}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.evidence}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}><RefCell refs={r.references} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )
            )}
            {key === 'modulating_factors' && (
              t.no_evidence || t.table_rows.length === 0 ? (
                <p style={{ fontSize: 12, fontStyle: 'italic', color: '#6b7178' }}>No evidence found in the retrieved Open Access literature.</p>
              ) : (
                <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12, margin: '6px 0' }}>
                  <thead><tr style={{ background: '#3f464c', color: '#ffffff' }}>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Factor</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Details</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>Effect on KER</th>
                    <th style={{ padding: '4px 8px', textAlign: 'left' }}>References</th>
                  </tr></thead>
                  <tbody>
                    {t.table_rows.map((r, i) => (
                      <tr key={i}>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.factor}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.details}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}>{r.effect_on_ker}</td>
                        <td style={{ padding: '4px 8px', borderBottom: '1px solid #f6f7f4' }}><RefCell refs={r.references} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )
            )}
            {t.methods && <p style={{ fontSize: 11, color: '#6b7178', margin: '4px 0' }}><strong>Methods:</strong> {t.methods}</p>}
            {t.uncertainties && <p style={{ fontSize: 12, color: '#7d5200', background: '#f8eabe', padding: '6px 10px', borderRadius: 6 }}>⚠ <strong>Uncertainties:</strong> {t.uncertainties}</p>}
          </div>
        )
      })}
      <ReferenceList articles={articles} references={references} />
    </div>
  )
}

function StatementsPanel({
  statements,
  onValidate,
  metaByPmcid,
}: {
  statements: Statement[]
  onValidate: (id: string, action: 'accepted' | 'rejected' | 'pending', reasonCode?: string) => void
metaByPmcid: Record<string, { pmid?: string; doi?: string }>
}) {
  // One flat list, not grouped by topic: supports, then counter, then other.
  const rank = (s: Statement) => (s.stance === 'context' ? 2 : s.supports ? 0 : 1)
  const sorted = [...statements].sort((a, b) => rank(a) - rank(b))

  return (
    <div>
      <p style={{ fontSize: 12, color: '#6b7178', marginBottom: 12 }}>
        {statements.length} statements · Accept or reject, then press <strong>Re-evaluate topics</strong> to re-derive ratings and narratives.
      </p>
      {sorted.map((s) => {
        const m = metaByPmcid[s.span.pmcid] || {}
        return (
          <StatementCard key={s.id} statement={s} onValidate={onValidate} sourceUrl={paperUrl(s.span.pmcid, m.pmid, m.doi)} />
        )
      })}
    </div>
  )
}

/** Human-readable label for a FAILURE_KINDS value. */

/**
 * The papers a run did not read, listed rather than counted.
 *
 * Always rendered, including on a complete run where the list is empty — a count
 * of unread papers cannot be judged, and the 20-run study showed that papers lost
 * to rate limits were being read as absent literature. A paper that WAS read and
 * proposed nothing is deliberately not here: that is a finding about the paper.
 */
function CompletenessPanel({ eval_ }: { eval_: EvalData }) {
  const comp = eval_.completeness
  const nameOf = usePersonNames([comp?.accepted_as_complete_by])
  const unread = eval_.unread_papers || []
  if (!comp && unread.length === 0) return null
  return (
    <div style={{ marginBottom: 16 }}>
      <h4 style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 6, color: '#3f464c' }}>
        Run completeness
      </h4>
      {comp && (
        <p style={{ fontSize: 12, color: '#4b5157', lineHeight: 1.65, maxWidth: PROSE_MAX }}>
          {/* The cap first. A run that read every full text its cap allowed is
              complete; saying "60 of 151" invites reading the other 91 as
              abandoned, when the operator is the one who drew that line. */}
          {comp.full_text_cap && comp.queued > comp.full_text_cap ? (
            <>
              Read <strong>{comp.indexed}</strong> of the{' '}
              <strong>{Math.min(comp.queued, comp.full_text_cap)}</strong> full text(s)
              the cap allowed (MAX_FULL_TEXT={comp.full_text_cap}), from {comp.queued}{' '}
              queued candidate(s); {comp.contributed} contributed at least one
              statement; <strong>{comp.unread}</strong> unread.
              {' '}{comp.beyond_cap} candidate(s) were never requested because the
              cap was met{comp.retrieval_failed ? <>, and {comp.retrieval_failed} could
              not be retrieved</> : null}.
            </>
          ) : (
            <>
              Read <strong>{comp.indexed}</strong> of <strong>{comp.queued}</strong> queued paper(s);{' '}
              {comp.contributed} contributed at least one statement; <strong>{comp.unread}</strong> unread.
            </>
          )}
          {comp.accepted_as_complete_by ? (
            <>
              {' '}Declared complete by <strong>{nameOf(comp.accepted_as_complete_by)}</strong> with{' '}
              {comp.unread} paper(s) still unread
              {comp.accepted_as_complete_note ? <> — {comp.accepted_as_complete_note}</> : null}.
            </>
          ) : null}
        </p>
      )}
      {comp?.partial && (
        <p style={{
          fontSize: 12, color: '#7d5200', background: '#f8eabe', border: '1px solid #f6e1a2',
          borderRadius: 6, padding: '6px 10px', lineHeight: 1.6, maxWidth: PROSE_MAX,
        }}>
          <strong>This assessment is partial.</strong> More than{' '}
          {Math.round(comp.threshold_fraction * 100)}% of the papers it was configured to
          read were not read. It can
          be read and exported as a report, but not exported as a submission proposal until the
          outstanding papers are retried or the run is accepted as complete.
        </p>
      )}
      {unread.length > 0 && (
        <p style={{ fontSize: 11.5, color: '#6b7178', lineHeight: 1.6,
                    maxWidth: PROSE_MAX }}>
          {unread.length} queued paper(s) produced no evidence. They are listed
          one by one, with the reason for each, in the{' '}
          <a href={`/api/evaluation/${eval_.id}/session-log`} target="_blank"
             rel="noreferrer" style={{ color: '#3f464c' }}>session log</a> —
          the counts belong here, the roll-call belongs there.
        </p>
      )}
      {unread.length === 0 && comp && !comp.partial && (
        <p style={{ fontSize: 11.5, color: '#6b7178', maxWidth: PROSE_MAX }}>
          Every paper this run was configured to read was read.
        </p>
      )}
    </div>
  )
}

export function ReviewPanel({ eval_, strategy = NO_STRATEGY, statements, mayAssess = false, onChanged }: {
  eval_: EvalData
  /** The strategy the server derives for this assessment. */
  strategy?: Strategy
  statements: Statement[]
  /** Whether the reader may add searches and references to the strategy. */
  mayAssess?: boolean
  /** Called with the new strategy after it changed on the server. */
  onChanged?: (strategy: Strategy) => void
}) {
  const counterReturned = strategy.counter_evidence.length
    ? strategy.counter_evidence.reduce((n, q) => n + (q.records_returned ?? 0), 0) : 'n/a'
  const counterStatements = statements.filter((st) => !st.supports).length
  const pc = eval_.prisma_counts || {}
  const identified = pc.identified ?? (eval_.articles_metadata?.length ?? 0)
  const afterFilter = pc.after_date_oa_filter ?? (eval_.articles_metadata?.length ?? 0)
  const totalRetrieved = pc.fulltext_retrieved ?? (eval_.pmcids_retrieved?.length ?? 0)
  const uniquePmcids = pc.with_statement ?? new Set(statements.map(s => s.span.pmcid)).size
  // Statement counts derived from live statements array (not stale cached counts).
  const accepted = statements.filter(s => s.status === 'accepted').length
  const rejected = statements.filter(s => s.status === 'rejected').length
  const pending = statements.filter(s => s.status === 'pending').length
  const currentYear = new Date().getFullYear()
  const dateWindow = eval_.date_window_years ?? DATE_WINDOW_YEARS_DEFAULT
  const yearFrom = dateWindow ? currentYear - dateWindow : null

  // The flow reads left to right, one stage per column, with the operation that
  // produced each drop written under the arrow into it.
  const stage = (
    label: string, n: string | number, color: string, note?: string,
  ): React.ReactNode => (
    <div style={{ display: 'flex', alignItems: 'stretch', minWidth: 0 }}>
      {note !== undefined && (
        <div style={{
          display: 'flex', flexDirection: 'column', alignItems: 'center',
          justifyContent: 'center', width: note ? 118 : 40, flexShrink: 0, padding: '0 4px',
        }}>
          <div style={{ color: '#6b7178', fontSize: 16, lineHeight: 1 }}>→</div>
          {note && (
            <div style={{
              fontSize: 10, color: '#6b7178', fontStyle: 'italic', textAlign: 'center',
              lineHeight: 1.35, marginTop: 4,
            }}>{note}</div>
          )}
        </div>
      )}
      <div style={{
        border: `2px solid ${color}`, borderRadius: 8, padding: '10px 12px',
        textAlign: 'center', width: 150, flexShrink: 0, display: 'flex',
        flexDirection: 'column', justifyContent: 'center', background: 'white',
      }}>
        <div style={{ fontSize: 22, fontWeight: 700, color }}>{n}</div>
        <div style={{ fontSize: 11.5, color: '#4b5157', marginTop: 2, lineHeight: 1.4 }}>{label}</div>
      </div>
    </div>
  )

  return (
    <div style={{ fontSize: 13 }}>
      {strategy.narrative && (
        <p style={{ fontSize: 13, color: '#2b3136', margin: '0 0 8px', lineHeight: 1.7, maxWidth: PROSE_MAX, whiteSpace: 'pre-wrap' }}>
          {strategy.narrative}
        </p>
      )}

      <h3 style={{ fontSize: '0.9rem', fontWeight: 700, margin: '20px 0 8px', color: '#2b3136' }}>Searches run</h3>
      {strategy.searches.length > 0
        ? <SearchTable rows={strategy.searches} />
        : (
          <>
            <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 8px' }}>No search record was stored for this assessment. The filters below are the ones it was configured with.</p>
      {/* Filters applied — full transparency */}
      <div style={{ border: '1px solid #e4e5e0', borderRadius: 8, padding: '10px 14px', marginBottom: 16, background: '#fcfcfb' }}>
        <h4 style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 6, color: '#3f464c' }}>Filters applied to this search</h4>
        <ul style={{ fontSize: 12, color: '#4b5157', lineHeight: 1.7, margin: 0, paddingLeft: 18 }}>
          <li><strong>Source:</strong> Europe PMC Open Access subset — OA full text only (<code>OPEN_ACCESS:Y AND IN_EPMC:Y AND HAS_FT:Y AND NOT SRC:PPR</code>)</li>
          <li>
            <strong>Publication date:</strong>{' '}
            {yearFrom
              ? <>last {dateWindow} years ({yearFrom}–{currentYear}, EPMC <code>FIRST_PDATE</code>)</>
              : <>no date limit applied</>}
            {' '}· Biological Plausibility always searches without a date limit
          </li>
          <li>
            <strong>Publication type:</strong>{' '}
            {eval_.article_types && eval_.article_types.length > 0
              ? <>{eval_.article_types.join(', ')} (EPMC <code>PUB_TYPE</code>; reviews excluded unless explicitly selected)</>
              : <>all types included</>}
          </li>
          <li><strong>Search terms:</strong> {eval_.search_terms_used?.join('; ') || '—'}</li>
        </ul>
      </div>
          </>
        )}

      <h3 style={{ fontSize: '0.9rem', fontWeight: 700, margin: '20px 0 8px', color: '#2b3136' }}>Records at each step</h3>
      {/* Evidence flow, left to right */}
      <div style={{ overflowX: 'auto', margin: '1.25rem 0' }}>
        <div style={{ display: 'flex', alignItems: 'stretch', paddingBottom: 6 }}>
          {stage('Records identified in the Europe PMC open-access subset', identified, '#3f464c')}
          {stage('Eligible after open access and date filter', afterFilter, '#3f464c', '')}
          {stage('Full texts retrieved and indexed', totalRetrieved, '#3f464c', '')}
          {stage('Articles yielding at least one grounded statement', uniquePmcids, '#35611f', '')}
          {stage(
            'Grounded statements', pc.total_statements ?? statements.length, '#35611f', '',
          )}
        </div>
        <div style={{ display: 'flex', alignItems: 'stretch', paddingBottom: 6, marginTop: 8 }}>
          {stage('Counter-evidence records returned', counterReturned, '#7d3122')}
          {stage('Counter-evidence statements', counterStatements, '#7d3122', '')}
        </div>
      </div>

      <CompletenessPanel eval_={eval_} />

      {/* FE-11 / R-24 + R-12 — coverage beyond the open-access slice, and whether the
          query was actually MeSH-expanded. Both contracts are still open questions. */}
      <div style={{ marginBottom: 16 }}>
        <h4 style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 6, color: '#3f464c' }}>Coverage beyond open access</h4>
        {eval_.pubmed_coverage
          ? (
            eval_.pubmed_coverage.identified != null ? (
              <p style={{ fontSize: 12, color: '#4b5157', lineHeight: 1.65, maxWidth: PROSE_MAX }}>
                The same question reaches <strong>{eval_.pubmed_coverage.identified}</strong> records
                in PubMed. Of those,{' '}
                <strong>{eval_.pubmed_coverage.oa_full_text_available ?? '—'}</strong> were available
                as open-access full text, and{' '}
                <strong>{eval_.pubmed_coverage.assessed ?? '—'}</strong> were read for this
                assessment. PubMed was queried for counts only: no record text was retrieved, and no
                PubMed record can become evidence, because a record without retrievable full text
                has no passage from which a quotation could be verified.
              </p>
            ) : (
              <p style={{ fontSize: 12, color: '#3f464c', lineHeight: 1.6 }}>
                {eval_.pubmed_coverage.error
                  || 'The coverage audit did not return a count, so the share of the literature this assessment covers is unknown for this run.'}
              </p>
            )
          )
          : (
            <EmptyState
              what="PubMed coverage"
              why="This assessment was stored before the counts-only coverage audit ran, so it carries no coverage line."
            />
          )}
      </div>

      {/* Grounding funnel: proposed → accepted (re-anchored) */}
      {pc.candidate_statements !== undefined && (
        <p style={{ fontSize: 12, color: '#6b7178', marginBottom: 12 }}>
          <strong>Grounding funnel:</strong> {pc.candidate_statements} candidate statement(s) proposed →{' '}
          {pc.total_statements ?? statements.length} grounded
          {pc.statements_reanchored ? ` (${pc.statements_reanchored} re-anchored to verbatim source)` : ''}.
          Full-text retrieval backfills past missing OA XML (404s) to reach the configured count.
        </p>
      )}

      {/* Per-phase exclusions */}
      {eval_.prisma_excluded && Object.keys(eval_.prisma_excluded).length > 0 && (
        <div style={{ marginBottom: 16 }}>
          <h4 style={{ fontSize: '0.85rem', fontWeight: 600, marginBottom: 6, color: '#3f464c' }}>Per-phase Exclusions</h4>
          <ul style={{ fontSize: 12, color: '#4b5157', lineHeight: 1.6 }}>
            {Object.entries(eval_.prisma_excluded).map(([k, v]) => (
              <li key={k}><strong>{v}</strong> — {eval_.prisma_exclusion_reasons?.[k] || k}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Statement validation breakdown */}
      <h4 style={{ fontSize: '0.85rem', fontWeight: 600, marginBottom: 8, color: '#3f464c' }}>Statement Validation Status</h4>
      <div style={{ display: 'flex', gap: 12, marginBottom: 20, flexWrap: 'wrap' }}>
        <Chip label={`${pending} pending`} bg="#f6f7f4" color="#4b5157" />
        <Chip label={`${accepted} accepted`} bg="#d9e8cf" color="#35611f" />
        <Chip label={`${rejected} rejected`} bg="#f3d0c3" color="#8d3621" />
      </div>

      {/* Span verification rate. The backend stores a FRACTION (0-1); this card
          used to print it straight with a '%' sign, so a run that verified 99.8%
          of its spans displayed as "1.0%" and tripped the red warning. */}
      {eval_.grounding_acceptance_rate != null && (() => {
        const pct = eval_.grounding_acceptance_rate * 100
        const tone = pct >= 95
          ? { bg: '#d9e8cf', bar: '#8cba6e', fg: '#35611f' }
          : pct >= 85
            ? { bg: '#f8eabe', bar: '#f0cf6a', fg: '#7d5200' }
            : { bg: '#f3d0c3', bar: '#eebcaa', fg: '#8d3621' }
        return (
          <div style={{ marginBottom: 20, padding: '8px 12px', borderRadius: 6,
            backgroundColor: tone.bg, borderLeft: `3px solid ${tone.bar}` }}>
            <p style={{ fontSize: 12, color: '#4b5157', margin: 0 }}>
              <strong>Span verification rate:</strong>&nbsp;
              <span style={{ fontSize: 13, fontWeight: 600, color: tone.fg }}>
                {pct.toFixed(1)}%
              </span>
              {pct >= 95 && ' ✓'}
              {pct < 85 && ' ⚠'}
            </p>
            <p style={{ fontSize: 11, color: '#4b5157', margin: '4px 0 0 0' }}>
              Of the spans actually checked, the share whose quote was found
              verbatim in the indexed paragraph. Duplicates and statements dropped
              for exceeding a prompt budget are excluded — neither is a grounding
              failure, and folding them in is what made an earlier version of this
              number read 100% on runs where 42.7% of proposals never reached a prompt.
            </p>
          </div>
        )
      })()}


      <h3 style={{ fontSize: '0.9rem', fontWeight: 700, margin: '20px 0 8px', color: '#2b3136' }}>Counter-evidence search</h3>
      {strategy.counter_evidence.length > 0
        ? <SearchTable rows={strategy.counter_evidence} />
        : <p style={{ fontSize: 12, color: '#6b7178', margin: 0 }}>No counter-evidence search was recorded for this assessment.</p>}

      <h3 style={{ fontSize: '0.9rem', fontWeight: 700, margin: '20px 0 8px', color: '#2b3136' }}>Added by reviewers</h3>
      <AddedByReviewers evalId={eval_.id} added={strategy.added_by_reviewers} canAdd={mayAssess} onChanged={onChanged} />

      <details style={{ margin: '20px 0 8px' }}>
        <summary style={{ fontSize: '0.9rem', fontWeight: 700, cursor: 'pointer', color: '#2b3136' }}>Run configuration and degradations</summary>
      {/* FE-12 / R-08 — what produced this evaluation. */}
      <div style={{ marginBottom: 16 }}>
        <RunConfiguration fp={eval_.run_fingerprint} />
      </div>

      {/* FE-10 / R-14 — a degraded run must be labelled as degraded, not merely logged. */}
      <div style={{ marginBottom: 16 }}>
        <h4 style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 6, color: '#3f464c' }}>Run degradations</h4>
        {eval_.degradations == null
          ? (
            <EmptyState
              what="Run degradations"
              why="This assessment was stored before the run recorded its departures from configuration, so whether there were any is unknown for it."
            />
          )
          : eval_.degradations.length === 0
            ? <p style={{ fontSize: 12, color: '#3f464c' }}>None recorded — the run completed as configured.</p>
            : (
              <ul style={{ fontSize: 12, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
                           borderRadius: 6, padding: '8px 10px 8px 26px', lineHeight: 1.6 }}>
                {eval_.degradations.map((d, i) => <li key={i}>{d}</li>)}
              </ul>
            )}
      </div>

      {/* Inclusion/exclusion criteria */}
      <h4 style={{ fontSize: '0.85rem', fontWeight: 600, marginBottom: 6, color: '#3f464c' }}>Inclusion Criteria</h4>
      <ul style={{ fontSize: 13, color: '#4b5157', lineHeight: 1.7, marginBottom: 16 }}>
        <li>Open Access full text available in Europe PMC</li>
        {yearFrom ? <li>Published within the last {dateWindow} years ({yearFrom}–{currentYear})</li> : <li>No publication date restriction applied</li>}
        {eval_.article_types && eval_.article_types.length > 0 ? <li>Publication type: {eval_.article_types.join(', ')}</li> : <li>All publication types included</li>}
        <li>Preprints from PPR source excluded (SRC:PPR)</li>
        <li>Contains verbatim passage relevant to the KER under assessment</li>
        <li>Quote verified by exact substring match (char-level grounding)</li>
      </ul>

      <h4 style={{ fontSize: '0.85rem', fontWeight: 600, marginBottom: 6, color: '#3f464c' }}>Exclusion Criteria</h4>
      <ul style={{ fontSize: 13, color: '#4b5157', lineHeight: 1.7, marginBottom: 16 }}>
        <li>Paywalled or non-OA articles</li>
        <li>Preprints (bioRxiv, medRxiv, etc.)</li>
        <li>Articles where quote could not be verified verbatim</li>
        <li>Evidence addressing AOP-level outcomes beyond the direct KER link</li>
      </ul>

      </details>

      <h3 style={{ fontSize: '0.9rem', fontWeight: 700, margin: '20px 0 8px', color: '#2b3136' }}>Limits</h3>
      <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 12px', lineHeight: 1.65, maxWidth: PROSE_MAX }}>
        The first count is the number of records the query reaches inside the open-access subset of Europe PMC.
        The coverage figure above places it against PubMed. There is no abstract screening stage: the pool is
        cut by relevance rank, and no eligibility criteria are applied to each record.
      </p>

      <p style={{ fontSize: 11, color: '#6b7178', borderTop: '1px solid #e4e5e0', paddingTop: 12 }}>
        This automated review follows a pre-specified protocol. Human validation of individual statements is required before regulatory or scientific decision-making.
      </p>
    </div>
  )
}

function Chip({ label, bg, color }: { label: string; bg: string; color: string }) {
  return (
    <span style={{ background: bg, color, padding: '3px 10px', borderRadius: 12, fontSize: 12, fontWeight: 500 }}>
      {label}
    </span>
  )
}

/**
 * The Review findings page.
 *
 * A page of its own, reached from the left panel between the KER page and
 * Export - deliberately NOT a band rendered above every section. A review is a
 * separate stored object with its own model, prompt hashes and timestamp, and
 * showing it beside the assessment on every screen invites it to be read as part
 * of the assessment. Keeping it on one page keeps the provenance boundary
 * legible: nothing here was produced by the assessment, and nothing here changed
 * it.
 */
function ReviewFindingsPage({ reviews, statements, reviewing, error, onRun }: {
  reviews: NonNullable<EvalData['reviews']>
  statements: Statement[]
  reviewing: boolean
  error: string | null
  onRun: () => void
}) {
  const ordered = [...reviews].reverse()
  return (
    <div style={{ maxWidth: '100%' }}>
      <h2 style={{ fontSize: 18, fontWeight: 700, color: '#1f2328', margin: '0 0 6px' }}>
        Review findings
      </h2>
      <p style={{ fontSize: 13, color: '#4b5157', lineHeight: 1.7, margin: '0 0 14px' }}>
        A review checks this assessment against its own evidence and the rating
        descriptors. It asks three things of each rated narrative — whether every
        specific claim is traceable to a cited statement, whether the rating matches
        the descriptor the narrative argues for, and whether any descriptor was
        paraphrased rather than reproduced — and separately checks whether each
        admitted statement is really about this relationship, which a verbatim quote
        check cannot establish.
      </p>
      <p style={{ fontSize: 13, color: '#4b5157', lineHeight: 1.7, margin: '0 0 16px' }}>
        A review <strong>changes nothing</strong>. No rating, narrative or statement
        is altered, and the server refuses to store a review that moved any of them.
        Each run is kept separately rather than replacing the last.
      </p>

      <span
        title={reviewing
          ? 'Review in progress'
          : 'Run the reviewer contracts against this stored assessment. Returns '
            + 'findings only.'}
        style={{ display: 'inline-flex', marginBottom: 16 }}
      >
        <button
          onClick={onRun}
          disabled={reviewing}
          style={{
            display: 'inline-flex', alignItems: 'center', gap: 6,
            background: reviewing ? '#9aa0a6' : '#4b5157', color: 'white',
            border: 'none', borderRadius: 8, padding: '8px 16px', fontSize: 13.5,
            cursor: reviewing ? 'wait' : 'pointer', fontWeight: 600,
          }}
        >
          {reviewing
            ? 'Reviewing…'
            : reviews.length ? '⚖ Run review again' : '⚖ Run review'}
        </button>
      </span>

      {error && (
        <div style={{
          margin: '0 0 16px', padding: '8px 12px', borderRadius: 8,
          background: '#f3d0c3', border: '1px solid #f3cdbd', color: '#8d3621',
          fontSize: 13,
        }}>
          {error}
        </div>
      )}

      {!reviews.length ? (
        <div style={{
          padding: '14px 16px', borderRadius: 10, border: '1px dashed #c9ccc6',
          background: '#fcfcfb', fontSize: 13, color: '#6b7178', lineHeight: 1.7,
        }}>
          No review has been run on this assessment yet. Running one leaves the
          assessment exactly as it is and records what the reviewer found.
        </div>
      ) : ordered.map((review) => (
        <ReviewCard key={review.id} review={review} statements={statements} />
      ))}
    </div>
  )
}


type ReviewT = NonNullable<EvalData['reviews']>[number]

const FINDINGS_PAGE = 25
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

/** Plain-language names for the review's question codes. */
function questionLabel(q: string): string {
  if (q === 'scope') return 'Scope (statement is about this relationship?)'
  return (q || 'finding').replace(/_/g, ' ')
}

/**
 * One stored review.
 *
 * A review can carry hundreds of findings (KER 1388 has 489, of which 12 are
 * blocking), nearly all of them one-per-statement scope notes. Stored order put
 * the blocking ones at positions 468-487 of a flat list. So: the count and the
 * severity split come first, blocking findings sort ahead of advisory ones, the
 * list can be narrowed by severity and by question, and it shows a page at a
 * time. Sorting is stable, so within a severity the reviewer's own order holds.
 */
export function ReviewCard({ review, statements }: { review: ReviewT; statements: Statement[] }) {
  const [severity, setSeverity] = useState<'all' | 'blocking' | 'advisory'>('all')
  const [question, setQuestion] = useState<string>('all')
  const [limit, setLimit] = useState(FINDINGS_PAGE)

  const findings = review.findings
  const blocking = findings.filter((f) => f.severity === 'blocking').length
  const advisory = findings.length - blocking
  const questions = React.useMemo(() => {
    const m = new Map<string, number>()
    for (const f of findings) m.set(f.question || 'finding', (m.get(f.question || 'finding') || 0) + 1)
    return [...m.entries()].sort((a, b) => b[1] - a[1])
  }, [findings])
  const byId = React.useMemo(
    () => new Map(statements.map((st) => [st.id, st])), [statements])

  const visible = React.useMemo(() => {
    const keep = findings.filter((f) =>
      (severity === 'all' || (severity === 'blocking') === (f.severity === 'blocking'))
      && (question === 'all' || (f.question || 'finding') === question))
    // Array.prototype.sort is stable.
    return [...keep].sort((a, b) =>
      Number(b.severity === 'blocking') - Number(a.severity === 'blocking'))
  }, [findings, severity, question])
  const shown = visible.slice(0, limit)

  const failed = review.calls_failed ?? 0
  const attempted = review.calls_attempted ?? null
  const nothing = review.no_findings || findings.length === 0

  const chip = (active: boolean): React.CSSProperties => ({
    fontSize: 12, padding: '3px 10px', minHeight: 24, borderRadius: 14, cursor: 'pointer',
    border: '1px solid ' + (active ? '#3f464c' : '#c9ccc6'),
    background: active ? '#3f464c' : 'white', color: active ? 'white' : '#3f464c',
  })

  return (
    <section style={{
      marginBottom: 16, padding: '14px 16px', borderRadius: 10,
      border: '1px solid #e4e5e0', background: '#fcfcfb',
    }}>
      <div style={{ fontSize: 12, color: '#4b5157', marginBottom: 8 }}>
        <strong>{new Date(review.created_at).toLocaleString()}</strong>
        {' · scope: '}{review.scope}
        {review.model ? ` · ${review.model}` : ''}
      </div>

      {failed > 0 && (
        <div role="alert" style={{
          marginBottom: 10, padding: '8px 12px', borderRadius: 8, fontSize: 13,
          background: '#f8eabe', border: '1px solid #e0b73f', color: '#2b3136', lineHeight: 1.6,
        }}>
          <strong>Review incomplete:</strong> {failed}
          {attempted ? ` of ${attempted}` : ''} check{failed === 1 ? '' : 's'} did not run
          (the model call failed). {nothing
            ? 'The absence of findings below says nothing about the assessment.'
            : 'Findings below come only from the checks that did run.'}
        </div>
      )}

      {nothing ? (
        failed > 0 ? null : (
          <div style={{ fontSize: 13, color: '#35611f', lineHeight: 1.7 }}>
            No findings were recorded.
            {attempted
              ? ` All ${attempted} reviewer checks ran.`
              : ' This record does not state how many of the reviewer\u2019s checks completed.'}
          </div>
        )
      ) : (
        <>
          <div data-testid="review-summary" style={{
            display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginBottom: 10,
            fontSize: 13, color: '#1f2328',
          }}>
            <strong>{findings.length} finding{findings.length === 1 ? '' : 's'}:</strong>
            <span style={{ color: '#8d3621', fontWeight: 700 }}>{blocking} blocking</span>
            <span>,</span>
            <span style={{ color: '#7d5200', fontWeight: 700 }}>{advisory} advisory</span>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}
               role="group" aria-label="Filter findings by severity">
            {([['all', `All (${findings.length})`], ['blocking', `Blocking (${blocking})`],
               ['advisory', `Advisory (${advisory})`]] as const).map(([k, label]) => (
              <button key={k} type="button" aria-pressed={severity === k}
                      onClick={() => { setSeverity(k); setLimit(FINDINGS_PAGE) }}
                      style={chip(severity === k)}>{label}</button>
            ))}
          </div>
          {questions.length > 1 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 12 }}
                 role="group" aria-label="Filter findings by question">
              <button type="button" aria-pressed={question === 'all'}
                      onClick={() => { setQuestion('all'); setLimit(FINDINGS_PAGE) }}
                      style={chip(question === 'all')}>Every question</button>
              {questions.map(([q, n]) => (
                <button key={q} type="button" aria-pressed={question === q}
                        onClick={() => { setQuestion(q); setLimit(FINDINGS_PAGE) }}
                        style={chip(question === q)}>{questionLabel(q)} ({n})</button>
              ))}
            </div>
          )}

          {visible.length === 0 ? (
            <div style={{ fontSize: 13, color: '#6b7178' }}>
              No findings match this filter.
            </div>
          ) : (
            <ul style={{ margin: 0, padding: 0, listStyle: 'none' }}>
              {shown.map((f, i) => {
                const isBlocking = f.severity === 'blocking'
                const startsGroup = i === 0
                  || (shown[i - 1].severity === 'blocking') !== isBlocking
                const st = UUID_RE.test(f.subject || '') ? byId.get(f.subject) : undefined
                return (
                  <React.Fragment key={i}>
                    {startsGroup && (
                      <li role="presentation" style={{
                        fontSize: 12, fontWeight: 700, textTransform: 'uppercase',
                        letterSpacing: '0.04em', margin: i ? '14px 0 6px' : '0 0 6px',
                        color: isBlocking ? '#8d3621' : '#7d5200',
                      }}>
                        {isBlocking ? 'Blocking' : 'Advisory'} ({visible.filter((v) => (v.severity === 'blocking') === isBlocking).length})
                      </li>
                    )}
                    <li style={{ fontSize: 13, color: '#3f464c', lineHeight: 1.65, marginBottom: 8,
                                 paddingLeft: 10,
                                 borderLeft: '3px solid ' + (isBlocking ? '#d98b73' : '#e0b73f') }}>
                      <span style={{
                        fontSize: 12, fontWeight: 700, textTransform: 'uppercase',
                        color: isBlocking ? '#8d3621' : '#7d5200',
                        background: isBlocking ? '#f3d0c3' : '#f8eabe',
                        border: '1px solid',
                        borderColor: isBlocking ? '#f3cdbd' : '#f6e1a2',
                        borderRadius: 4, padding: '1px 5px', marginRight: 6,
                      }}>
                        {isBlocking ? 'Blocking' : 'Advisory'} · {f.question || 'finding'}
                      </span>
                      {f.subject && (
                        <span style={{ color: '#6b7178' }}>
                          {st
                            ? <>statement <code>{st.public_id || st.id.slice(0, 8)}</code></>
                            : UUID_RE.test(f.subject)
                              ? <>statement <code>{f.subject.slice(0, 8)}</code></>
                              : f.subject.replace(/_/g, ' ')}:{' '}
                        </span>
                      )}
                      {f.finding}
                      {f.quote && (
                        <div style={{
                          fontSize: 12, color: '#4b5157', fontStyle: 'italic',
                          marginTop: 4, paddingLeft: 10,
                          borderLeft: '2px solid #c9ccc6',
                        }}>
                          “{f.quote}”
                        </div>
                      )}
                    </li>
                  </React.Fragment>
                )
              })}
            </ul>
          )}
          {visible.length > shown.length && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 6 }}>
              <span style={{ fontSize: 12.5, color: '#4b5157' }}>
                Showing {shown.length} of {visible.length}
              </span>
              <button type="button" style={chip(false)}
                      onClick={() => setLimit((l) => l + FINDINGS_PAGE)}>
                Show {Math.min(FINDINGS_PAGE, visible.length - shown.length)} more
              </button>
              <button type="button" style={chip(false)}
                      onClick={() => setLimit(visible.length)}>Show all</button>
            </div>
          )}
        </>
      )}
    </section>
  )
}
