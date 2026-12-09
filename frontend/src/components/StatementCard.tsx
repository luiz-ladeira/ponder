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

const STATUS_STYLE: Record<string, { bg: string; color: string }> = {
  pending: { bg: '#d9dbde', color: '#3f464c' },
  accepted: { bg: '#d9e8cf', color: '#35611f' },
  rejected: { bg: '#f3d0c3', color: '#8d3621' },
}

interface Props {
  statement: Statement
  // 'pending' withdraws an earlier decision: pressing the active button again
  // undoes it rather than being a dead control.
  onValidate: (id: string, action: 'accepted' | 'rejected' | 'pending') => void
  // PubMed-preferred source link (PMID → DOI → Europe PMC). Falls back to the
  // Europe PMC PMC page when not provided (e.g. legacy callers).
  sourceUrl?: string
}

export default function StatementCard({ statement: s, onValidate, sourceUrl }: Props) {
  const ss = STATUS_STYLE[s.status] || STATUS_STYLE.pending
  const href = s.source_url || sourceUrl || paperUrl(s.span.pmcid)
  const otherKers = (s.appears_in_kers || []).filter(Boolean)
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
          <blockquote style={{
            fontSize: 12, color: '#4b5157', borderLeft: '3px solid #c9ccc6',
            paddingLeft: 8, margin: 0, fontStyle: 'italic', lineHeight: 1.5,
          }}>
            "{s.span.verbatim_quote}"
          </blockquote>
          <p style={{ fontSize: 11, color: '#9aa0a6', marginTop: 4 }}>
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              title={s.pmid ? `PubMed ${s.pmid}` : 'Europe PMC article page (no PMID recorded)'}
              style={{ color: '#3f464c', textDecoration: 'none' }}
            >{s.span.pmcid} ↗</a>
            {s.public_id && (
              <>
                {' · '}
                <code
                  title="Statement code: direction, topic and source paper type, then its sequence. Stable across reuse in other relationships."
                  style={{ fontSize: 10.5, color: '#6b7178' }}
                >{s.public_id}</code>
              </>
            )}
          </p>
          {otherKers.length > 1 && (
            <p style={{ fontSize: 11, color: '#6b7178', marginTop: 2 }}>
              Also used in {otherKers.length - 1} other relationship
              {otherKers.length - 1 === 1 ? '' : 's'}:{' '}
              {otherKers.map((k, i) => (
                <span key={k.evaluation_id}>
                  {i > 0 && ', '}
                  <a
                    href={`/api/evaluation/${k.evaluation_id}/report.html`}
                    target="_blank"
                    rel="noreferrer"
                    style={{ color: '#3f464c', textDecoration: 'none' }}
                  >KER {k.ker_id}</a>
                </span>
              ))}
            </p>
          )}
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <button
            onClick={() => onValidate(s.id, s.status === 'accepted' ? 'pending' : 'accepted')}
            title={s.status === 'accepted' ? 'Undo — return to not reviewed' : 'Accept this statement as evidence'}
            style={{ padding: '4px 10px', fontSize: 12, borderRadius: 4, border: 'none', background: s.status === 'accepted' ? '#35611f' : '#e4e5e0', color: s.status === 'accepted' ? 'white' : '#4b5157', cursor: 'pointer' }}
          >✓</button>
          <button
            onClick={() => onValidate(s.id, s.status === 'rejected' ? 'pending' : 'rejected')}
            title={s.status === 'rejected' ? 'Undo — return to not reviewed' : 'Reject this statement as evidence'}
            style={{ padding: '4px 10px', fontSize: 12, borderRadius: 4, border: 'none', background: s.status === 'rejected' ? '#8d3621' : '#e4e5e0', color: s.status === 'rejected' ? 'white' : '#4b5157', cursor: 'pointer' }}
          >✗</button>
        </div>
      </div>
    </div>
  )
}
