/**
 * Screen 3 — the AOP-level assessment, derived from the relationships below it.
 *
 * It is a derived view and says so everywhere: each block carries what kind of
 * thing it is (structure read from AOP-Wiki, prose reported as stated,
 * synthesis composed across relationships, or the one rated topic), which
 * Handbook section it answers, and how many relationships it rolls up. A reader
 * must be able to tell at a glance which of these is a judgement and which is a
 * transcription.
 *
 * Two rules are enforced here rather than trusted:
 *
 *  - A rating is drawn only for a topic the registry marks `rated`. Today that
 *    is key event essentiality and nothing else. If a rating ever arrives on a
 *    topic that is not rated — §4C weight of evidence above all — it is NOT
 *    drawn, and the discrepancy is reported instead: a rolled-up High on the
 *    pathway's weight of evidence is exactly the number the Handbook declines
 *    to produce.
 *  - The per-KER strip shows status as it stands, so an account composed from
 *    two of eight relationships cannot be mistaken for one composed from eight.
 */
import { useState } from 'react'
import { apiError } from '../../session'
import { aopReportHref, assessAop } from '../../aop/api'
import {
  AOP_TOPICS, type AopEvaluationRecord, type AopTopicResult,
} from '../../aop/types'
import { ConfidencePill, KindTag, StatusPill } from './pills'
import ExportMenu, { standardExportItems } from '../ExportMenu'
import {
  download, pathwayFilename, pathwayPng, pathwaySvg,
} from '../pathwayExport'
import EssentialityBlock from './EssentialityBlock'
import HandbookAssessment from './HandbookAssessment'

/**
 * The pathway `<svg>` currently on screen, or null.
 *
 * `AopPathway` draws the RELATIONSHIPS in SVG and the key events as HTML
 * cards, so serialising the `<svg>` alone produces the arrows without the
 * events. The two figure items are therefore offered and disabled with that
 * reason rather than silently exporting a figure missing its nodes; the
 * serialiser they will use is written and tested in `pathwayExport.ts`.
 */
function pathwaySvgElement(): SVGSVGElement | null {
  if (typeof document === 'undefined') return null
  return document.querySelector<SVGSVGElement>('svg[data-pathway-complete]')
}

const PATHWAY_FIGURE_PENDING =
  'The pathway figure is not exportable yet: the diagram draws its arrows in '
  + 'SVG and its key events as HTML cards, so the file would carry the arrows '
  + 'alone.'

function pathwayMeta(record: { aop_id: string; version: number; snapshot_version?: string | null }) {
  return {
    title: `AOP ${record.aop_id} (Ponder v${record.version})`,
    provenance: `Ponder proposal; AOP-Wiki snapshot ${record.snapshot_version || 'not recorded'}; not an AOP-Wiki record`,
  }
}

export default function AopAssessment({ record, onJobStarted, onOpenKer, canAssess, canExport, beforeStart }: {
  record: AopEvaluationRecord
  onJobStarted: (jobId: string) => void
  onOpenKer: (kerId: string) => void
  canAssess: boolean
  canExport: boolean
  /** Gate for starting a model run: runs go() once a key is in place. */
  beforeStart?: (go: () => void) => void
}) {
  const [recomputing, setRecomputing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Essentiality rests on perturbation experiments: research articles by default.
  const [essReviews, setEssReviews] = useState(false)
  const [essResearch, setEssResearch] = useState(true)

  const links = record.ker_links
  const nDone = links.filter((l) => l.status === 'done').length

  const recompute = () => (beforeStart ?? ((go) => go()))(() => void runRecompute())

  const runRecompute = async () => {
    setRecomputing(true); setError(null)
    try {
      const types = [...(essResearch ? ['Journal Article'] : []), ...(essReviews ? ['Review'] : [])]
      const jobId = await assessAop(record.id, types.length > 0 ? types : null)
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
          <fieldset
            title="Publication types searched for key event essentiality evidence (Europe PMC PUB_TYPE). With neither ticked, all types are searched."
            style={{ border: 'none', margin: 0, padding: 0, fontSize: 12, color: '#4b5157', display: 'flex', gap: 10 }}
          >
            <legend style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)' }}>
              Essentiality publication types
            </legend>
            <label><input type="checkbox" checked={essResearch}
              onChange={(e) => setEssResearch(e.target.checked)} /> Research articles</label>
            <label><input type="checkbox" checked={essReviews}
              onChange={(e) => setEssReviews(e.target.checked)} /> Reviews</label>
          </fieldset>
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
          <ExportMenu
            disabledReason={canExport ? undefined : 'Exporting needs export rights in this project.'}
            reportHref={`/api/aop/${encodeURIComponent(record.id)}/report.html`}
            items={[
              ...standardExportItems({
                base: `/api/aop/${encodeURIComponent(record.id)}`,
                stem: `AOP-${record.aop_id}-v${record.version}`,
                txtHref: aopReportHref(record.id, 'md'),
                logHref: `/api/aop/${encodeURIComponent(record.id)}/session-log`,
              }),
              {
                id: 'pathway-svg',
                title: 'Pathway diagram (.svg)',
                note: 'The diagram as drawn on screen, self-contained, with its provenance line.',
                download: pathwayFilename(record.aop_id, record.version, 'svg'),
                disabledReason: pathwaySvgElement() ? undefined : PATHWAY_FIGURE_PENDING,
                onSelect: () => {
                  const svg = pathwaySvgElement()
                  if (!svg) return
                  download(pathwaySvg(svg, pathwayMeta(record)),
                           pathwayFilename(record.aop_id, record.version, 'svg'),
                           'image/svg+xml')
                },
              },
              {
                id: 'pathway-png',
                title: 'Pathway diagram (.png)',
                note: 'The same diagram, rasterised at twice the screen size.',
                download: pathwayFilename(record.aop_id, record.version, 'png'),
                disabledReason: pathwaySvgElement() ? undefined : PATHWAY_FIGURE_PENDING,
                onSelect: async () => {
                  const svg = pathwaySvgElement()
                  if (!svg) return
                  download(await pathwayPng(svg, pathwayMeta(record)),
                           pathwayFilename(record.aop_id, record.version, 'png'),
                           'image/png')
                },
              },
            ]}
          />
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
          would eventually assemble them in a different one. The topic blocks
          below remain the per-topic working surface; this is the assessment
          as §4 reads it. */}
      <HandbookAssessment aopEvalId={record.id} />

      {AOP_TOPICS.map((meta) => {
        const result: AopTopicResult | undefined = record.aop_topic_results?.[meta.key]
        return (
          <section
            key={meta.key}
            id={`aop-topic-${meta.key}`}
            data-testid={`aop-topic-${meta.key}`}
            style={{ borderTop: '1px solid #e4e5e0', padding: '14px 0' }}
          >
            <div style={{
              display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap', marginBottom: 6,
            }}>
              <h3 style={{ fontSize: 14, margin: 0 }}>{result?.label || meta.label}</h3>
              <KindTag
                kind={result?.kind || meta.kind}
                handbookSection={result?.handbook_section ?? meta.handbook_section}
                nonHandbook={result?.non_handbook}
              />
              {/* A rating is drawn only where the registry says the topic is rated. */}
              {meta.rated && result?.rating && <ConfidencePill rating={result.rating} />}
              {result?.provenance && (
                <span style={{ fontSize: 10.5, color: '#9aa0a6' }}>{result.provenance}</span>
              )}
            </div>

            {/* A rating on a topic that is not rated is a contract violation, not
                a value to display. §4C above all: a rolled-up High on the
                pathway's weight of evidence is the number the Handbook declines
                to produce. */}
            {!meta.rated && result?.rating && (
              <div role="alert" style={{
                margin: '0 0 8px', padding: '6px 10px', background: '#fbeec2',
                border: '1px solid #f0cf6a', borderRadius: 6, color: '#7d6212', fontSize: 11.5,
                lineHeight: 1.55, maxWidth: 820,
              }}>
                The backend sent a rating for this topic, which the Handbook does not rate. It is
                not shown. Report this: a rating here would be read as a judgement the method does
                not make.
              </div>
            )}

            {meta.key === 'key_event_essentiality' ? (
              <EssentialityBlock essentiality={record.essentiality} />
            ) : result ? (
              <>
                {result.narrative?.trim() ? (
                  <p style={{
                    fontSize: 12.5, color: '#2b3136', lineHeight: 1.75, margin: '0 0 8px',
                    maxWidth: 820, whiteSpace: 'pre-wrap',
                  }}>{result.narrative}</p>
                ) : (
                  <p style={{ fontSize: 12.5, color: '#6b7178', margin: '0 0 8px' }}>
                    Nothing was produced for this block.
                  </p>
                )}
                {result.uncertainties?.trim() && (
                  <div style={{
                    fontSize: 12, color: '#4b5157', lineHeight: 1.7, maxWidth: 820,
                    borderLeft: '2px solid #e4e5e0', paddingLeft: 10,
                  }}>
                    <span style={{ fontSize: 11, color: '#6b7178', fontWeight: 600 }}>
                      Uncertainties{' '}
                    </span>
                    {result.uncertainties}
                  </div>
                )}
              </>
            ) : (
              <p style={{ fontSize: 12.5, color: '#6b7178', margin: 0, lineHeight: 1.65 }}>
                Not derived yet.
              </p>
            )}
          </section>
        )
      })}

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
