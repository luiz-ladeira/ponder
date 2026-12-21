/**
 * The AOP's overall assessment, derived from the relationships below it.
 *
 * It is a derived view and says so: the sections come from the server in the
 * order of Handbook §4A to §4E, each with the relationships it rests on, and
 * the strip above them shows each relationship's status as it stands, so an
 * account composed from two of eight relationships cannot be mistaken for one
 * composed from eight. Only essentiality (§4B) carries a rating, and only once
 * for the AOP; `HandbookAssessment` enforces that.
 */
import { useState } from 'react'
import { apiError } from '../../session'
import { assessAop } from '../../aop/api'
import { type AopEvaluationRecord } from '../../aop/types'
import { ConfidencePill, StatusPill } from './pills'
import EssentialityBlock from './EssentialityBlock'
import HandbookAssessment from './HandbookAssessment'

export default function AopAssessment({ record, onJobStarted, onOpenKer, canAssess, beforeStart }: {
  record: AopEvaluationRecord
  onJobStarted: (jobId: string) => void
  onOpenKer: (kerId: string) => void
  canAssess: boolean
  /** Gate for starting a model run: runs go() once a key is in place. */
  beforeStart?: (go: () => void) => void
}) {
  const [recomputing, setRecomputing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const links = record.ker_links
  const nDone = links.filter((l) => l.status === 'done').length

  const recompute = () => (beforeStart ?? ((go) => go()))(() => void runRecompute())

  const runRecompute = async () => {
    setRecomputing(true); setError(null)
    try {
      const jobId = await assessAop(record.id)
      if (jobId) onJobStarted(jobId)
      else setError('The re-derivation was accepted but no job id came back.')
    } catch (e) {
      setError(apiError(e, 'The AOP assessment could not be re-derived.'))
    } finally {
      setRecomputing(false)
    }
  }

  return (
    <div style={{ padding: '1.25rem 1.5rem 2rem' }}>
      <div style={{
        display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
        gap: 16, marginBottom: 6,
      }}>
        <div style={{ minWidth: 0 }}>
          <h2 style={{ fontSize: '1.15rem', margin: '0 0 2px' }}>AOP overall assessment</h2>
          <div style={{ fontSize: 12, color: '#6b7178' }}>
            Derived from {nDone} of {links.length} assessed relationship
            {links.length === 1 ? '' : 's'}
            {record.last_recomputed_at && ` · last derived ${
              new Date(record.last_recomputed_at).toLocaleString()}`}
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, flexShrink: 0, position: 'relative', alignItems: 'center' }}>
          <button
            onClick={() => void recompute()}
            disabled={recomputing || !canAssess}
            title={canAssess
              ? 'Re-derive the AOP-level account from the relationships as they stand now'
              : 'Re-deriving the assessment needs assessment rights in this project'}
            style={{
              fontSize: 12.5, padding: '6px 12px', borderRadius: 6, fontWeight: 600,
              background: canAssess ? '#1f2328' : '#9aa0a6', color: 'white', border: 'none',
              cursor: canAssess ? 'pointer' : 'not-allowed',
            }}
          >{recomputing ? 'Re-deriving…' : '↻ Recompute AOP'}</button>
        </div>
      </div>

      {error && (
        <div role="alert" style={{
          margin: '10px 0', padding: '8px 12px', background: '#f3d0c3',
          border: '1px solid #e8b89a', borderRadius: 8, color: '#8d3621', fontSize: 12.5,
        }}>{error}</div>
      )}

      {/* The per-KER strip: what this account is composed from, as it stands. */}
      <section aria-label="Per-relationship status" style={{
        border: '1px solid #e4e5e0', borderRadius: 8, padding: '10px 12px', margin: '12px 0 18px',
        background: '#fcfcfb',
      }}>
        <div style={{ fontSize: 11, color: '#6b7178', fontWeight: 600, marginBottom: 8 }}>
          THE RELATIONSHIPS THIS IS COMPOSED FROM
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {links.map((l) => (
            <button
              key={l.ker_id}
              onClick={() => onOpenKer(l.ker_id)}
              title={l.title || `KER ${l.ker_id}`}
              style={{
                display: 'flex', alignItems: 'center', gap: 6, fontSize: 11.5,
                padding: '4px 8px', borderRadius: 7, cursor: 'pointer',
                background: 'white', border: '1px solid #e4e5e0', color: '#3f464c',
              }}
            >
              <span style={{ fontFamily: 'ui-monospace, monospace' }}>KER {l.ker_id}</span>
              <StatusPill status={l.status} raw={l.status_raw} />
              {/* All three Handbook considerations, each with its abbreviation spelled out in the
                  title: the strip used to show two, so a reader could not tell that the third had
                  been rated or left out. A snapshot with no quantitative call reads "Not assessed". */}
              {l.ratings && ([
                ['BP', 'Biological plausibility', l.ratings.biological_plausibility],
                ['ES', 'Empirical support', l.ratings.empirical_support],
                ['QU', 'Quantitative understanding', l.ratings.quantitative_understanding],
              ] as const).map(([abbr, name, value]) => (
                <span key={abbr} style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                  <abbr title={name} style={{ fontSize: 10, color: '#4b5157', textDecoration: 'none' }}>{abbr}</abbr>
                  <ConfidencePill rating={value} title={name} />
                </span>
              ))}
              {l.adjacency === 'non-adjacent' && (
                <span style={{ fontSize: 10.5, color: '#7d6212' }}>non-adjacent</span>
              )}
            </button>
          ))}
        </div>
        {links.some((l) => l.adjacency === 'non-adjacent') && (
          <p style={{ fontSize: 11.5, color: '#7d6212', lineHeight: 1.6, margin: '8px 0 0' }}>
            {links.find((l) => l.adjacency === 'non-adjacent')?.non_adjacent_caveat
              || 'Some relationships are non-adjacent in this AOP: key events lie between their '
                 + 'endpoints. They are rated under the same rubric as the adjacent ones.'}
          </p>
        )}
      </section>

      {/* The Handbook-ordered §4 screen (NH-17). Server-assembled: §4's order
          is a Handbook fact, and a screen that assembled its own sections
          would eventually assemble them in a different one. */}
      <HandbookAssessment
        aopEvalId={record.id}
        essentialityAction={
          <EssentialityBlock aopEvalId={record.id} canAssess={canAssess}
            onStarted={onJobStarted} beforeStart={beforeStart} />
        }
      />

      {record.progress_log.length > 0 && (
        <details style={{ marginTop: 18 }}>
          <summary style={{ fontSize: 12.5, fontWeight: 600, color: '#3f464c', cursor: 'pointer' }}>
            What was done to produce this ({record.progress_log.length} entries)
          </summary>
          <ol style={{
            margin: '8px 0 0 18px', padding: 0, fontSize: 11.5, color: '#4b5157', lineHeight: 1.7,
          }}>
            {record.progress_log.map((line, i) => <li key={i}>{line}</li>)}
          </ol>
        </details>
      )}
    </div>
  )
}
