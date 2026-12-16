import { useState } from 'react'
import { paperUrl } from '../links'

interface Statement {
  id: string
  /** Readable, reuse-stable code: ps + direction + topic + paper type + sequence. */
  public_id?: string | null
  pmid?: string | null
  source_url?: string | null
  /** Every relationship this statement appears in, with the evaluation behind it. */
  appears_in_kers?: { ker_id: string; evaluation_id: string; version?: number | null }[] | null
  claim: string
  status: string
  supports: boolean
  study_design_tier: number
  study_type?: string
  span: { pmcid: string; verbatim_quote: string; section_xpath: string }
  // Statement-bank reuse provenance (present when origin === 'bank').
  origin?: string
  reused_from_ker_id?: string | null
  bank_validation_status?: string | null
  mechanism_similarity?: number | null
  // Additive roadmap fields; absent until their backend item lands.
  corroboration_count?: number | null   // R-16
}

// Pending is PLAIN WHITE, as in the evidence panel (EvidencePanel.tsx STATUS_BG):
// a tint is a decision, and an unreviewed statement has had none made about it.
// A grey card read as disabled or rejected. Only an explicit click colours one.
const STATUS_STYLE: Record<string, { bg: string; color: string; text: string }> = {
  pending: { bg: '#ffffff', color: '#4b5157', text: 'not yet reviewed' },
  accepted: { bg: '#d9e8cf', color: '#35611f', text: 'accepted' },
  rejected: { bg: '#f3d0c3', color: '#8d3621', text: 'rejected' },
}

/** A quote longer than this is clamped behind "Show full quote". */
const QUOTE_CLAMP_CHARS = 360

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

/** True for a table row flattened to "a | b | c", which reads badly as prose. */
function isTableExcerpt(q: string): boolean {
  return (q.match(/\s\|\s/g) || []).length >= 2
}

interface Props {
  statement: Statement
  // 'pending' withdraws an earlier decision: pressing the active button again
  // undoes it rather than being a dead control.
  onValidate: (id: string, action: 'accepted' | 'rejected' | 'pending') => void
  // PubMed-preferred source link (PMID → DOI → Europe PMC). Falls back to the
  // Europe PMC PMC page when not provided (e.g. legacy callers).
  sourceUrl?: string
  // The evaluation on screen. When given, it is left out of the "also used in"
  // list: a reader viewing KER 31 does not need KER 31 offered as another one.
  currentEvaluationId?: string
}

export default function StatementCard({ statement: s, onValidate, sourceUrl, currentEvaluationId }: Props) {
  const [fullQuote, setFullQuote] = useState(false)
  const ss = STATUS_STYLE[s.status] || STATUS_STYLE.pending
  const href = s.source_url || sourceUrl || paperUrl(s.span.pmcid)
  const allKers = (s.appears_in_kers || []).filter(Boolean)
  // Without the current evaluation id the list can only be stated as what it
  // is: every relationship the statement appears in, this one included. The old
  // "length - 1 other" wording undercounted whenever the list was not self-inclusive.
  const otherKers = currentEvaluationId
    ? allKers.filter((k) => k.evaluation_id !== currentEvaluationId)
    : allKers
  const section = sectionLabel(s.span.section_xpath)
  const quote = s.span.verbatim_quote
  const clamp = quote.length > QUOTE_CLAMP_CHARS && !fullQuote
  const table = isTableExcerpt(quote)
  return (
    <div style={{
      border: '1px solid #e4e5e0', borderRadius: 8, padding: 12, marginBottom: 8,
      background: ss.bg, opacity: s.status === 'rejected' ? 0.6 : 1,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
        <div style={{ flex: 1 }}>
          <div style={{ display: 'flex', gap: 6, marginBottom: 4, flexWrap: 'wrap', alignItems: 'center' }}>
            <span style={{ fontSize: 11, background: s.supports ? '#d9e8cf' : '#f3d0c3', color: s.supports ? '#35611f' : '#8d3621', padding: '1px 6px', borderRadius: 10 }}>
              {s.supports ? '+ supporting' : '− counter'}
            </span>
            {s.corroboration_count != null && s.corroboration_count > 1 && (
              <span title={`Independently re-derived in ${s.corroboration_count} runs. Advisory provenance only — it does not raise a rating or replace human validation.`} style={{
                fontSize: 11, background: '#f0f1ee', color: '#3f464c', padding: '1px 8px', borderRadius: 10,
              }}>✓×{s.corroboration_count} corroborated</span>
            )}
            {s.study_type && (
              <span style={{ fontSize: 11, background: '#f0f1ee', color: '#1f2328', padding: '1px 8px', borderRadius: 10, fontWeight: 500 }}>
                {s.study_type}
              </span>
            )}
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
          {table && (
            <span style={{ fontSize: 10.5, background: '#f0f1ee', color: '#3f464c', padding: '0 6px', borderRadius: 8, marginBottom: 3, display: 'inline-block' }}>
              table excerpt
            </span>
          )}
          <blockquote style={{
            fontSize: 12.5, color: '#3f464c', borderLeft: '3px solid #c9ccc6',
            paddingLeft: 8, margin: 0, lineHeight: 1.5,
            fontStyle: table ? 'normal' : 'italic',
            fontFamily: table ? 'ui-monospace, monospace' : undefined,
            overflowWrap: 'anywhere',
            ...(clamp ? { display: '-webkit-box', WebkitLineClamp: 4, WebkitBoxOrient: 'vertical' as const, overflow: 'hidden' } : {}),
          }}>
            "{quote}"
          </blockquote>
          {quote.length > QUOTE_CLAMP_CHARS && (
            <button
              type="button"
              onClick={() => setFullQuote((v) => !v)}
              aria-expanded={fullQuote}
              style={{ fontSize: 11.5, color: '#3f464c', background: 'none', border: 'none', cursor: 'pointer', textDecoration: 'underline', padding: '2px 0 0 11px' }}
            >{fullQuote ? 'Show less' : `Show full quote (${quote.length} characters)`}</button>
          )}
          <p style={{ fontSize: 11.5, color: '#4b5157', marginTop: 4 }}>
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              title={s.pmid ? `PubMed ${s.pmid}` : 'Europe PMC article page (no PMID recorded)'}
              style={{ color: '#3f464c', textDecoration: 'none' }}
            >{s.span.pmcid} ↗</a>
            {section && (
              <>
                {' · '}
                <span title={`Section path: ${s.span.section_xpath}`}>{section}</span>
              </>
            )}
            {s.public_id && (
              <>
                {' · '}
                <code
                  title="Statement code: direction, topic and source paper type, then its sequence. Stable across reuse in other relationships."
                  style={{ fontSize: 10.5, color: '#4b5157' }}
                >{s.public_id}</code>
              </>
            )}
          </p>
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
          <button
            onClick={() => onValidate(s.id, s.status === 'accepted' ? 'pending' : 'accepted')}
            title={s.status === 'accepted' ? 'Undo — return to not reviewed' : 'Accept this statement as evidence'}
            style={{ padding: '4px 10px', fontSize: 12, fontWeight: 600, borderRadius: 4, border: 'none', background: s.status === 'accepted' ? '#35611f' : '#e4e5e0', color: s.status === 'accepted' ? 'white' : '#4b5157', cursor: 'pointer' }}
          >{s.status === 'accepted' ? '✓ Accepted' : 'Accept'}</button>
          <button
            onClick={() => onValidate(s.id, s.status === 'rejected' ? 'pending' : 'rejected')}
            title={s.status === 'rejected' ? 'Undo — return to not reviewed' : 'Reject this statement as evidence'}
            style={{ padding: '4px 10px', fontSize: 12, fontWeight: 600, borderRadius: 4, border: 'none', background: s.status === 'rejected' ? '#8d3621' : '#e4e5e0', color: s.status === 'rejected' ? 'white' : '#4b5157', cursor: 'pointer' }}
          >{s.status === 'rejected' ? '✗ Rejected' : 'Reject'}</button>
        </div>
      </div>
    </div>
  )
}
