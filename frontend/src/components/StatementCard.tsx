import axios from 'axios'
import { useState, type ReactNode } from 'react'
import { paperUrl } from '../links'
import { HeldBack, RejectPicker, type VoteSummary } from './RejectReason'

export interface PaperRow {
  pmcid: string
  url?: string | null
  section_xpath?: string | null
  quote: string
  key_start?: number | null
  key_end?: number | null
  paragraph_index?: number | null
  /** A review or guideline: secondary evidence. */
  secondary?: boolean
}

export interface Independence {
  n_papers: number
  n_independent_groups: number
  edges: { a: string; b: string; kind: string; evidence?: string | null }[]
}

const EDGE_LABEL: Record<string, string> = {
  cites: 'cites', preprint_of: 'is the preprint of', same_dataset: 'shares a dataset with',
  same_group: 'is from the same lab as',
}

/** The chip's tooltip: what is counted, and which edges join papers into one group. */
function independenceTitle(ind?: Independence | null): string {
  const base = 'Distinct papers behind this statement. A count only; it does not raise a rating.'
  if (!ind || ind.edges.length === 0) return base
  const lines = ind.edges.map((e) => `${e.a} ${EDGE_LABEL[e.kind] ?? e.kind} ${e.b}${e.evidence ? ` (${e.evidence})` : ''}`)
  return `${base}\nPapers that may not be independent:\n${lines.join('\n')}`
}

const RELATED_LABEL: Record<string, string> = {
  narrower: 'narrower', broader: 'broader', conflict: 'conflicting',
}

interface Statement {
  id: string
  /** Readable, reuse-stable statement code. */
  public_id?: string | null
  /** supports | contradicts | context. */
  stance?: string | null
  /** Why a contradicting statement contradicts (one of COUNTER_REASON_LABEL). */
  counter_reason?: string | null
  /** 'check' when the blind second reading disagreed; a person has not yet looked. */
  stance_status?: string | null
  pmid?: string | null
  source_url?: string | null
  /** Every relationship this statement appears in, with the evaluation behind it. */
  appears_in_kers?: { ker_id: string; evaluation_id: string; version?: number | null }[] | null
  claim: string
  status: string
  supports: boolean
  /** The paper's design record (record_type, system, design, design_status), or null. */
  paper_design?: Record<string, string | null> | null
  /** The paper's design as text, derived from paper_design: "Primary research, Animal in
   *  vivo, Controlled experiment", with a trailing "(unverified)" or "(disputed)". */
  study_type?: string | null
  /** Why the stance was chosen: shown under Details. */
  stance_basis?: string | null
  /** Quality gates the quote passed or failed, and the claim-against-quote verdict. */
  gate?: string[] | null
  entailment?: string | null
  evaluation_id?: string | null
  span: { pmcid: string; verbatim_quote: string; section_xpath?: string | null; paragraph_index?: number | null }
  /** Where the key phrase sits in the quote (end exclusive), located by the server. */
  key_start?: number | null
  key_end?: number | null
  // Statement-bank reuse provenance (present when origin === 'bank').
  origin?: string
  reused_from_ker_id?: string | null
  bank_validation_status?: string | null
  mechanism_similarity?: number | null
  // Additive roadmap fields; absent until their backend item lands.
  corroboration_count?: number | null   // R-16
  /** One row per paper behind this statement; counted, never folded into a rating. */
  n_papers?: number | null
  papers?: PaperRow[] | null
  /** Present from two papers: how many are independent, and the edges that join the rest. */
  independence?: Independence | null
  /** Narrower, broader or conflicting statements, shown but never counted. */
  related?: { public_id?: string | null; claim: string; kind: string }[] | null
  /** The vote tally the API returns, when it sends one. */
  validation?: VoteSummary | null
}

// Pending is PLAIN WHITE, as in the evidence panel (EvidencePanel.tsx STATUS_BG):
// a tint is a decision, and an unreviewed statement has had none made about it.
// A grey card read as disabled or rejected. Only an explicit click colours one.
const STATUS_STYLE: Record<string, { bg: string; color: string; text: string }> = {
  pending: { bg: '#ffffff', color: '#4b5157', text: 'not yet reviewed' },
  accepted: { bg: '#d9e8cf', color: '#35611f', text: 'accepted' },
  rejected: { bg: '#f3d0c3', color: '#8d3621', text: 'rejected' },
}

const COUNTER_REASON_LABEL: Record<string, string> = {
  no_effect: 'no effect',
  opposite_direction: 'opposite direction',
  order_or_time: 'order or timing',
  dose_or_incidence: 'dose or incidence',
  alternative_or_scope: 'alternative explanation or scope',
  other: 'other',
}

/** The design chips of a paper: one chip per label, and an amber mark while the
 *  design is unverified or disputed. Empty when the paper has no design record. */
export function designChips(studyType?: string | null, design?: Record<string, string | null> | null): { text: string; waiting?: boolean }[] {
  // The server derives the text from the paper record. When only the record came
  // (no text), its codes are shown as words rather than hiding the design.
  let text = studyType || ''
  if (!text && design) {
    const words = [design.record_type, design.system, design.design && design.design !== 'NA' ? design.design : null]
      .filter(Boolean).map((x) => String(x).replace(/_/g, ' '))
    const mark = design.design_status === 'unverified' || design.design_status === 'disputed' ? ` (${design.design_status})` : ''
    text = words.length ? words.join(', ') + mark : ''
  }
  const m = text.match(/^(.*?)(?: \((unverified|disputed)\))?$/)
  const labels = (m?.[1] || '').split(', ').map((x) => x.trim()).filter(Boolean)
  const chips: { text: string; waiting?: boolean }[] = labels.map((text) => ({ text }))
  if (labels.length && m?.[2]) chips.push({ text: m[2], waiting: true })
  return chips
}

/** A paper with no design record yet (the call failed or has not been made). */
export const DESIGN_PENDING = { text: 'study design pending', waiting: true }

/** The tooltip of a design chip that is waiting on something. */
export function chipHint(c: { text: string; waiting?: boolean }): string | undefined {
  if (!c.waiting) return undefined
  return c.text === DESIGN_PENDING.text
    ? 'The study design of this paper has not been assigned yet.'
    : 'Study design assigned automatically and not yet checked by a reviewer.'
}

interface ParagraphReply {
  cited_first: number
  cited_last: number
  sentences: { index: number; text: string }[]
}

/** The sentences around a cited quote, loaded on click, the cited ones marked. */
function NeighbouringSentences({ evaluationId, pmcid, paragraphIndex }:
  { evaluationId: string; pmcid: string; paragraphIndex?: number | null }) {
  const [shown, setShown] = useState(false)
  const [reply, setReply] = useState<ParagraphReply | null>(null)
  const [error, setError] = useState('')
  const toggle = () => {
    if (shown) { setShown(false); return }
    setShown(true)
    if (reply) return
    axios.get(`/api/evaluation/${encodeURIComponent(evaluationId)}/paragraph`,
      { params: { pmcid, paragraph_index: paragraphIndex } })
      .then((r) => { setReply(r.data); setError('') })
      .catch((e) => setError(e?.response?.data?.detail || 'Neighbouring sentences could not be loaded.'))
  }
  const usable = Boolean(evaluationId) && paragraphIndex != null
  return (
    <>
      <button
        type="button"
        onClick={toggle}
        disabled={!usable}
        aria-expanded={shown}
        title={usable ? 'The sentences before and after the quote' : 'This statement does not record its paragraph'}
        style={{ fontSize: 11, color: usable ? '#3f464c' : '#8a9096', background: 'none', border: '1px solid #e4e5e0', borderRadius: 4, padding: '0 6px', marginRight: 8, cursor: usable ? 'pointer' : 'not-allowed' }}
      >{shown ? 'Hide neighbouring sentences' : 'Show neighbouring sentences'}</button>
      {shown && error && <div role="alert" style={{ margin: '3px 0', color: '#8d3621' }}>{error}</div>}
      {shown && reply && (
        <div data-testid="neighbouring-sentences" style={{ margin: '3px 0', lineHeight: 1.5, color: '#4b5157', fontSize: 12.5 }}>
          {reply.sentences.map((x) => {
            const cited = x.index >= reply.cited_first && x.index <= reply.cited_last
            return <span key={x.index} data-cited={cited ? 'true' : undefined}
                         style={cited ? { fontWeight: 600, color: '#1f2328', background: '#fbefd0' } : undefined}>{x.text}{' '}</span>
          })}
        </div>
      )}
    </>
  )
}

/** The one stance chip: its text and colours. */
export function stanceChip(s: { stance?: string | null; supports?: boolean; counter_reason?: string | null }) {
  const stance = s.stance || (s.supports ? 'supports' : 'contradicts')
  if (stance === 'context') return { text: 'Context', bg: '#f0f1ee', color: '#3f464c' }
  if (stance === 'contradicts') {
    const reason = s.counter_reason ? COUNTER_REASON_LABEL[s.counter_reason] || s.counter_reason : ''
    return { text: reason ? `Contradicts: ${reason}` : 'Contradicts', bg: '#f3d0c3', color: '#8d3621' }
  }
  return { text: 'Supports', bg: '#d9e8cf', color: '#35611f' }
}

/** The quote with its key phrase highlighted. The offsets index the quote; when they
 *  do not fit it (a stale row) the quote is shown plain, never cut. */
export function KeyedQuote({ quote, start, end }: { quote: string; start?: number | null; end?: number | null }) {
  if (start == null || end == null || start < 0 || end > quote.length || start >= end) return <>{quote}</>
  return (
    <>
      {quote.slice(0, start)}
      <mark data-testid="key-phrase" style={{ background: '#fbefd0', color: 'inherit', padding: '0 1px', borderRadius: 2 }}>
        {quote.slice(start, end)}
      </mark>
      {quote.slice(end)}
    </>
  )
}

/**
 * The section path as a readable locator. The backend stores an xpath-like path
 * ("body/sec[1]/sec[2]/table-wrap[1]"); it carries section NUMBERS, not names,
 * so "Methods" cannot be recovered here. A recognised section word is used when
 * the path has one, otherwise the nesting is shown as "§1.2" (and "table" when
 * the quote comes from a table), with the raw path on hover. Naming the section
 * needs the backend to store its heading.
 */
export function sectionLabel(xpath?: string | null): string {
  if (!xpath) return ''
  const m = xpath.match(/abstract|introduction|background|methods?|materials|results?|discussion|conclusions?|supplement/i)
  const nums = Array.from(xpath.matchAll(/sec\[(\d+)\]/g)).map((x) => x[1])
  const table = /table|tbl/i.test(xpath)
  const parts = [
    m ? m[0].charAt(0).toUpperCase() + m[0].slice(1).toLowerCase() : '',
    nums.length ? `§${nums.join('.')}` : '',
    table ? 'table' : '',
    !m && !nums.length && /abstract|front/i.test(xpath) ? 'Abstract' : '',
  ].filter(Boolean)
  return parts.join(' ')
}

interface Props {
  statement: Statement
  // 'pending' withdraws an earlier decision: pressing the active button again
  // undoes it rather than being a dead control.
  // A rejection carries a reason_code from the pick-list.
  // Absent for a statement that is shown read-only: the buttons are then left out.
  onValidate?: (id: string, action: 'accepted' | 'rejected' | 'pending', reasonCode?: string) => void
  // PubMed-preferred source link (PMID → DOI → Europe PMC). Falls back to the
  // Europe PMC PMC page when not provided (e.g. legacy callers).
  sourceUrl?: string
  // The evaluation on screen. When given, it is left out of the "also used in"
  // list: a reader viewing KER 31 does not need KER 31 offered as another one.
  currentEvaluationId?: string
  /** A line above the chips (the citation, or the relationship) and a row below the quote. */
  header?: ReactNode
  footer?: ReactNode
  /** Also show the quote on the collapsed card (the 'Show quotes' choice). */
  showQuote?: boolean
}

export default function StatementCard({ statement: s, onValidate, sourceUrl, currentEvaluationId, header, footer, showQuote }: Props) {
  const [open, setOpen] = useState(false)
  const [rejecting, setRejecting] = useState(false)
  const ss = STATUS_STYLE[s.status] || STATUS_STYLE.pending
  const href = s.source_url || sourceUrl || paperUrl(s.span.pmcid)
  const allKers = (s.appears_in_kers || []).filter(Boolean)
  // Without the current evaluation id the list can only be stated as what it
  // is: every relationship the statement appears in, this one included. The old
  // "length - 1 other" wording undercounted whenever the list was not self-inclusive.
  const otherKers = currentEvaluationId
    ? allKers.filter((k) => k.evaluation_id !== currentEvaluationId)
    : allKers
  const chip = stanceChip(s)
  // One row per paper; a statement with a single paper has one row built from its span.
  const rows: PaperRow[] = s.papers?.length ? s.papers : [{
    pmcid: s.span.pmcid, section_xpath: s.span.section_xpath, quote: s.span.verbatim_quote || '',
    key_start: s.key_start, key_end: s.key_end, paragraph_index: s.span.paragraph_index,
  }]
  // A paper with no design record is marked, not left blank.
  const design = designChips(s.study_type, s.paper_design)
  if (design.length === 0) design.push(DESIGN_PENDING)
  return (
    <div style={{
      border: '1px solid #e4e5e0', borderRadius: 8, padding: 12, marginBottom: 8,
      background: ss.bg, opacity: s.status === 'rejected' ? 0.6 : 1,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
        <div style={{ flex: 1 }}>
          {header}
          <div style={{ display: 'flex', gap: 6, marginBottom: 4, flexWrap: 'wrap', alignItems: 'center' }}>
            <span style={{ fontSize: 11, background: chip.bg, color: chip.color, padding: '1px 6px', borderRadius: 10 }}>
              {chip.text}
            </span>
            {s.stance_status === 'check' && (
              <span
                title="A second, blind reading of the quote disagreed with this stance. Check it against the quote."
                style={{ fontSize: 11, background: '#fbefd0', color: '#7a5a12', border: '1px solid #e8d49a', padding: '1px 8px', borderRadius: 10, fontWeight: 500 }}
              >Check</span>
            )}
            {(s.n_papers ?? 0) > 0 && (
              <span
                title={independenceTitle(s.independence)}
                style={{ fontSize: 11, background: '#f0f1ee', color: '#3f464c', padding: '1px 8px', borderRadius: 10, fontWeight: 500 }}
              >{s.n_papers} {s.n_papers === 1 ? 'paper' : 'papers'}
                {s.independence && `, ${s.independence.n_independent_groups} independent`}</span>
            )}
            {design.map((c) => (
              <span key={c.text} style={c.waiting
                ? { fontSize: 11, background: '#fbefd0', color: '#7a5a12', border: '1px solid #e8d49a', padding: '1px 8px', borderRadius: 10, fontWeight: 500 }
                : { fontSize: 11, background: '#f0f1ee', color: '#1f2328', padding: '1px 8px', borderRadius: 10, fontWeight: 500 }}
                title={chipHint(c)}
              >{c.text}</span>
            ))}
            {s.origin === 'bank' && (
              <span
                title={`Reused from the statement bank${s.reused_from_ker_id ? ` (KER ${s.reused_from_ker_id})` : ''}${s.mechanism_similarity != null ? ` · mechanism match ${(s.mechanism_similarity * 100).toFixed(0)}%` : ''}. Re-validate for this KER.`}
                style={{ fontSize: 11, background: '#f7eff6', color: '#8a5f86', border: '1px solid #dfc4dc', padding: '1px 8px', borderRadius: 10, fontWeight: 500 }}
              >
                ♻ bank{s.bank_validation_status === 'accepted' ? ' · validated' : ' · unvalidated'}
              </span>
            )}
          </div>
          <p style={{ fontSize: 13, fontWeight: 500, marginBottom: 6 }}>{s.claim}</p>
          <HeldBack validation={s.validation} />
          {showQuote && !open && rows[0].quote && (
            <div data-testid="collapsed-quote" style={{ fontStyle: 'italic', borderLeft: '3px solid #c9ccc6', paddingLeft: 8, margin: '0 0 4px', lineHeight: 1.5, color: '#3f464c', fontSize: 12.5, overflowWrap: 'anywhere' }}>
              "<KeyedQuote quote={rows[0].quote} start={rows[0].key_start} end={rows[0].key_end} />"
            </div>
          )}
          {footer}
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            title="Opens the quote, section and link for each paper behind this statement"
            style={{ fontSize: 11.5, color: '#3f464c', background: 'none', border: 'none', cursor: 'pointer', textDecoration: 'underline', padding: '4px 0 0' }}
          >{open ? 'Hide evidence' : 'Show evidence'}</button>
          {open && (
            <ul data-testid="paper-rows" style={{ listStyle: 'none', margin: '6px 0 0', padding: 0 }}>
              {rows.map((p) => (
                <li key={p.pmcid} style={{ fontSize: 11.5, color: '#4b5157', marginBottom: 8, overflowWrap: 'anywhere' }}>
                  <a href={p.url || paperUrl(p.pmcid)} target="_blank" rel="noreferrer"
                     style={{ color: '#3f464c' }}>{p.pmcid}</a>
                  {sectionLabel(p.section_xpath) && (
                    <> · <span title={`Section path: ${p.section_xpath}`}>{sectionLabel(p.section_xpath)}</span></>
                  )}
                  {p.secondary && (
                    <span title="A review or guideline: secondary evidence"
                          style={{ marginLeft: 6, fontSize: 10.5, background: '#fbefd0', color: '#7a5a12', padding: '0 6px', borderRadius: 8 }}>secondary</span>
                  )}
                  {p.quote && (
                    <div style={{ fontStyle: 'italic', borderLeft: '3px solid #c9ccc6', paddingLeft: 8, margin: '3px 0', lineHeight: 1.5, color: '#3f464c', fontSize: 12.5 }}>
                      "<KeyedQuote quote={p.quote} start={p.key_start} end={p.key_end} />"
                    </div>
                  )}
                  <NeighbouringSentences evaluationId={currentEvaluationId || s.evaluation_id || ''}
                                         pmcid={p.pmcid} paragraphIndex={p.paragraph_index} />
                  <a href={p.url || (rows.length === 1 ? href : paperUrl(p.pmcid))} target="_blank" rel="noreferrer"
                     title={s.pmid ? `PubMed ${s.pmid}` : 'Europe PMC article page'}
                     style={{ color: '#3f464c', textDecoration: 'none' }}>open in paper ↗</a>
                </li>
              ))}
            </ul>
          )}
          {open && s.public_id && (
            <p style={{ fontSize: 11.5, color: '#4b5157', marginTop: 4 }}>
              <code
                title="Statement code. Stable across reuse in other relationships."
                style={{ fontSize: 10.5, color: '#4b5157' }}
              >{s.public_id}</code>
              {' '}
              <button
                type="button"
                onClick={() => { void navigator.clipboard?.writeText(s.public_id || '') }}
                title="Copy the statement code"
                style={{ fontSize: 10.5, color: '#3f464c', background: 'none', border: '1px solid #c9ccc6', borderRadius: 4, cursor: 'pointer', padding: '0 5px' }}
              >copy</button>
            </p>
          )}
          {open && (
            <p data-testid="provenance" style={{ fontSize: 11.5, color: '#4b5157', marginTop: 4 }}>
              {s.span.pmcid}
              {s.origin && ` · origin: ${s.origin}`}
              {s.entailment && ` · entailment: ${s.entailment}`}
              {(s.gate?.length ?? 0) > 0 && ` · gates: ${s.gate!.join(', ')}`}
              {s.stance_basis && <><br />Stance basis: {s.stance_basis}</>}
              {s.corroboration_count != null && s.corroboration_count > 1 && (
                <><br />Independently re-derived in {s.corroboration_count} runs. Advisory only; it does not raise a rating.</>
              )}
            </p>
          )}
          {(s.related?.length ?? 0) > 0 && (
            <p style={{ fontSize: 11.5, color: '#4b5157', marginTop: 4 }}>
              Related:{' '}
              {s.related!.map((r, i) => (
                <span key={`${r.public_id}-${r.kind}`} title={r.claim}>
                  {i > 0 && '; '}{RELATED_LABEL[r.kind] || r.kind} {r.public_id || ''}
                </span>
              ))}
            </p>
          )}
          {otherKers.length > (currentEvaluationId ? 0 : 1) && (
            <p style={{ fontSize: 11.5, color: '#4b5157', marginTop: 2 }}>
              {currentEvaluationId ? 'Also used in' : 'Used in'} {otherKers.length}
              {currentEvaluationId ? ' other ' : ' '}relationship
              {otherKers.length === 1 ? '' : 's'}:{' '}
              {otherKers.map((k, i) => (
                <span key={k.evaluation_id}>
                  {i > 0 && ', '}
                  <a
                    href={`/api/evaluation/${k.evaluation_id}/report.html`}
                    target="_blank"
                    rel="noreferrer"
                    title="Opens that assessment's report in a new tab"
                    style={{ color: '#3f464c', textDecoration: 'underline' }}
                  >KER {k.ker_id}</a>
                </span>
              ))}
            </p>
          )}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'stretch' }}>
          <span style={{ fontSize: 11, fontWeight: 600, color: ss.color, textAlign: 'center' }}>{ss.text}</span>
          {onValidate && (<>
          <button
            onClick={() => onValidate(s.id, s.status === 'accepted' ? 'pending' : 'accepted')}
            title={s.status === 'accepted' ? 'Undo — return to not reviewed' : 'Accept this statement as evidence'}
            style={{ padding: '4px 10px', fontSize: 12, fontWeight: 600, borderRadius: 4, border: 'none', background: s.status === 'accepted' ? '#35611f' : '#e4e5e0', color: s.status === 'accepted' ? 'white' : '#4b5157', cursor: 'pointer' }}
          >{s.status === 'accepted' ? '✓ Accepted' : 'Accept'}</button>
          {rejecting ? (
            <RejectPicker
              onConfirm={(code) => { setRejecting(false); onValidate(s.id, 'rejected', code) }}
              onCancel={() => setRejecting(false)}
            />
          ) : (
            <button
              onClick={() => s.status === 'rejected' ? onValidate(s.id, 'pending') : setRejecting(true)}
              title={s.status === 'rejected' ? 'Undo — return to not reviewed' : 'Reject this statement as evidence'}
              style={{ padding: '4px 10px', fontSize: 12, fontWeight: 600, borderRadius: 4, border: 'none', background: s.status === 'rejected' ? '#8d3621' : '#e4e5e0', color: s.status === 'rejected' ? 'white' : '#4b5157', cursor: 'pointer' }}
            >{s.status === 'rejected' ? '✗ Rejected' : 'Reject'}</button>
          )}
          </>)}
        </div>
      </div>
    </div>
  )
}
