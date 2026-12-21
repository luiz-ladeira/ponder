/**
 * The AOP assessment screen, in Handbook order 4A to 4E (NH-17).
 *
 * The order, the tables and the staleness all come from the server
 * (`GET /aop/{id}/assessment`): §4's order is a Handbook fact, and a screen
 * that assembled its own sections would eventually assemble them in a
 * different order without anyone noticing.
 *
 * Two rules this component is built around, both of which a future edit will
 * otherwise undo because in each case the missing thing looks like an
 * oversight:
 *
 * 1. **No AOP-wide confidence call is drawn.** §4C integrates the component
 *    calls in narrative. Every confidence value on this screen belongs either
 *    to one relationship (marked `data-ker`) or to essentiality, which §4B
 *    places at AOP level and which is the only AOP-level call the Handbook
 *    defines. A test asserts exactly that over the DOM.
 * 2. **A KER call is read-only here.** Each row says where it is editable.
 *    An editable copy at AOP level is a second verdict with no rubric
 *    behind it.
 */
import { useEffect, useState, type ReactNode } from 'react'
import axios from 'axios'
import { apiError } from '../../session'
import BoundNarrative from '../BoundNarrative'
import { useAnchorContext } from '../EvidencePanel'

const INK = '#1f2328'
const MUTED = '#6b7178'
const RULE = '#e9ebe6'

export interface Provenance {
  ker_id: string
  evaluation_id: string
  evaluation_version: number
  assessed: boolean
  status_note: string
  stale?: boolean
}

export interface AssessmentTable {
  id: string
  title: string
  anchor: string
  rows: Record<string, unknown>[]
  key_events?: { id: string; title: string; role: string }[]
  note?: string
  essentiality_call?: string
}

export interface AssessmentSection {
  section: string
  label: string
  topic_key: string
  rating: string | null
  narrative: string
  uncertainties: string
  tables: AssessmentTable[]
  rests_on: Provenance[]
}

export interface AssessmentView {
  aop_eval_id: string
  aop_id: string
  title: string
  banner: { text: string; source: string }
  source_label: { label: string; source: string }
  sections: AssessmentSection[]
  tables: Record<string, AssessmentTable>
  rests_on: Provenance[]
  stale_kers: Provenance[]
  stale_authored: Record<string, unknown>[]
  ker_calls_edit_location: string
}

const card: React.CSSProperties = {
  border: `1px solid ${RULE}`, borderRadius: 8, padding: '14px 16px',
  marginBottom: 14, background: 'white',
}

function RestsOn({ entries }: { entries: Provenance[] }) {
  const assessed = entries.filter((e) => e.evaluation_id)
  return (
    <div data-testid="rests-on" style={{ fontSize: 11.5, color: MUTED,
      marginTop: 8, borderTop: `1px dashed ${RULE}`, paddingTop: 6 }}>
      {assessed.length === 0
        ? 'This block rests on no relationship assessment yet.'
        : (<>Rests on:{' '}
          {assessed.map((e, i) => (
            <span key={e.evaluation_id} data-testid="rests-on-entry"
              data-evaluation={e.evaluation_id} data-version={e.evaluation_version}>
              {i > 0 ? '; ' : ''}
              KER {e.ker_id}, evaluation {e.evaluation_id} v{e.evaluation_version}
              {e.stale ? ' (re-assessed since; this block is stale)' : ''}
            </span>
          ))}
        </>)}
    </div>
  )
}

function Call({ value, kerId }: { value: string; kerId?: string }) {
  /** Every call on this screen names whose call it is, in the DOM. */
  return (
    <span
      data-testid={kerId ? 'ker-call' : 'essentiality-call'}
      data-rating={value}
      {...(kerId ? { 'data-ker': kerId } : { 'data-scope': 'essentiality-4B' })}
      style={{ fontWeight: 600 }}
    >{value}</span>
  )
}

function CallTable({ table }: { table: AssessmentTable }) {
  return (
    <div style={{ marginTop: 10 }} data-testid={`table-${table.id}`}>
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: 6 }}>
        <thead><tr>
          {['Relationship', 'Call', 'Rationale', 'Rests on'].map((h) => (
            <th key={h} style={{ textAlign: 'left', fontSize: 11.5, color: MUTED,
              padding: '6px 8px', borderBottom: `1px solid ${RULE}` }}>{h}</th>
          ))}
        </tr></thead>
        <tbody>
          {table.rows.map((row) => {
            const kerId = String(row.ker_id ?? '')
            return (
              <tr key={kerId} data-testid="call-row">
                <td style={cellStyle}>{String(row.title ?? kerId)}</td>
                <td style={cellStyle}>
                  <Call value={String(row.call ?? 'Not Specified')} kerId={kerId} />
                  <div style={{ fontSize: 11, color: MUTED }}>
                    read-only here. {String(row.edit_note ?? '')}
                  </div>
                </td>
                <td style={cellStyle}>{String(row.rationale ?? '')}</td>
                <td style={{ ...cellStyle, fontSize: 11.5, color: MUTED }}>
                  evaluation {String(row.evaluation_id ?? 'none')} v
                  {String(row.evaluation_version ?? 0)}
                </td>
              </tr>
            )
          })}
          {table.rows.length === 0 && (
            <tr><td style={cellStyle} colSpan={4}>No relationship in this AOP yet.</td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

const cellStyle: React.CSSProperties = {
  padding: '7px 8px', borderBottom: '1px solid #f6f7f4', fontSize: 12.5,
  verticalAlign: 'top', color: INK,
}

function EssentialityTable({ table }: { table: AssessmentTable }) {
  const row = (table.rows[0] ?? {}) as Record<string, unknown>
  const evidence = (row.evidence ?? []) as Record<string, unknown>[]
  return (
    <div style={{ marginTop: 10 }} data-testid="table-table2">
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <p style={{ fontSize: 12.5 }}>
        One call for {String(row.scope ?? 'the entire AOP')}:{' '}
        <Call value={String(row.call ?? 'Not Specified')} />
      </p>
      <p style={{ fontSize: 12.5 }}>{String(row.rationale ?? '')}</p>
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead><tr>
          {['Key event', 'Study type', 'What was manipulated', 'Observed impact']
            .map((h) => (
              <th key={h} style={{ textAlign: 'left', fontSize: 11.5, color: MUTED,
                padding: '6px 8px', borderBottom: `1px solid ${RULE}` }}>{h}</th>
            ))}
        </tr></thead>
        <tbody>
          {evidence.map((e, i) => (
            <tr key={String(e.ke_id ?? i)} data-testid="essentiality-evidence-row">
              <td style={cellStyle}>{String(e.ke_title ?? e.ke_id ?? '')}</td>
              <td style={cellStyle}>{String(e.study_type ?? '')}</td>
              <td style={cellStyle}>{String(e.what_was_manipulated ?? '')}</td>
              <td style={cellStyle}>{String(e.observed_impact ?? '')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ConcordanceTable({ table }: { table: AssessmentTable }) {
  const kes = table.key_events ?? []
  return (
    <div style={{ marginTop: 10, overflowX: 'auto' }} data-testid="table-table6">
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <table style={{ borderCollapse: 'collapse', marginTop: 6 }}>
        <thead>
          <tr>
            <th style={cellStyle}>Study</th>
            <th style={cellStyle}>Species / stressor</th>
            {kes.map((ke) => (
              <th key={ke.id} style={cellStyle}>{ke.title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, i) => {
            const cells = (row.cells ?? {}) as Record<string, Record<string, {
              value: string | null; reported: boolean }>>
            return (
              <tr key={i} data-testid="concordance-row">
                <td style={cellStyle}>{String(row.pmcid ?? '')}</td>
                <td style={cellStyle}>
                  {String(row.species ?? '')}{row.stressor ? ` / ${row.stressor}` : ''}
                </td>
                {kes.map((ke) => {
                  const cell = cells[ke.id] ?? {}
                  const parts = (['dose', 'time', 'incidence'] as const)
                    .map((dim) => (cell[dim]?.reported
                      ? `${dim}: ${cell[dim]?.value}` : null))
                    .filter(Boolean) as string[]
                  return (
                    <td key={ke.id} style={cellStyle} data-testid="concordance-cell">
                      {parts.length ? parts.join('; ') : 'not reported'}
                    </td>
                  )
                })}
              </tr>
            )
          })}
          {table.rows.length === 0 && (
            <tr><td style={cellStyle} colSpan={2 + kes.length}>
              No study record carries a measurement for this pathway yet.
            </td></tr>
          )}
        </tbody>
      </table>
      {table.note && (
        <p style={{ fontSize: 11.5, color: MUTED }}>{table.note}</p>
      )}
    </div>
  )
}

function FactorTable({ table }: { table: AssessmentTable }) {
  return (
    <div style={{ marginTop: 10 }} data-testid="table-table7">
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: 6 }}>
        <thead><tr>
          {['Factor', 'Details', 'Effect', 'Relationships', 'References'].map((h) => (
            <th key={h} style={{ textAlign: 'left', fontSize: 11.5, color: MUTED,
              padding: '6px 8px', borderBottom: `1px solid ${RULE}` }}>{h}</th>
          ))}
        </tr></thead>
        <tbody>
          {table.rows.map((row, i) => (
            <tr key={i} data-testid="factor-row">
              <td style={cellStyle}>{String(row.factor ?? '')}</td>
              <td style={cellStyle}>{(row.details as string[] ?? []).join('; ')}</td>
              <td style={cellStyle}>
                {((row.effects ?? []) as { ker_id: string; effect: string }[])
                  .map((e) => `${e.ker_id}: ${e.effect}`).join('; ')}
              </td>
              <td style={cellStyle} data-testid="factor-kers">
                {(row.kers as string[] ?? []).join(', ')}
              </td>
              <td style={cellStyle}>{(row.references as string[] ?? []).join('; ')}</td>
            </tr>
          ))}
          {table.rows.length === 0 && (
            <tr><td style={cellStyle} colSpan={5}>
              No modulating factor has been reported for any relationship here.
            </td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

function SummaryTable({ table }: { table: AssessmentTable }) {
  return (
    <div style={{ marginTop: 10 }} data-testid="table-table5">
      <strong style={{ fontSize: 13 }}>{table.title}</strong>
      <div style={{ fontSize: 11.5, color: MUTED }}>{table.anchor}</div>
      <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: 6 }}>
        <thead><tr>
          {['Relationship', 'Biological plausibility', 'Empirical support',
            'Rests on'].map((h) => (
              <th key={h} style={{ textAlign: 'left', fontSize: 11.5, color: MUTED,
                padding: '6px 8px', borderBottom: `1px solid ${RULE}` }}>{h}</th>
            ))}
        </tr></thead>
        <tbody>
          {table.rows.map((row) => {
            const kerId = String(row.ker_id ?? '')
            return (
              <tr key={kerId} data-testid="summary-row">
                <td style={cellStyle}>{String(row.title ?? kerId)}</td>
                <td style={cellStyle}>
                  <Call value={String(row.biological_plausibility)} kerId={kerId} />
                </td>
                <td style={cellStyle}>
                  <Call value={String(row.empirical_support)} kerId={kerId} />
                </td>
                <td style={{ ...cellStyle, fontSize: 11.5, color: MUTED }}>
                  evaluation {String(row.evaluation_id ?? 'none')} v
                  {String(row.evaluation_version ?? 0)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {table.note && <p style={{ fontSize: 11.5, color: MUTED }}>{table.note}</p>}
    </div>
  )
}

function TableFor({ table }: { table: AssessmentTable }) {
  if (table.id === 'table2') return <EssentialityTable table={table} />
  if (table.id === 'table5') return <SummaryTable table={table} />
  if (table.id === 'table6') return <ConcordanceTable table={table} />
  if (table.id === 'table7') return <FactorTable table={table} />
  return <CallTable table={table} />
}

export default function HandbookAssessment({ view, aopEvalId, essentialityAction }: {
  view?: AssessmentView
  aopEvalId?: string
  /** Shown inside section 4B, where the essentiality evidence is. */
  essentialityAction?: ReactNode
}) {
  // Narratives are bound to the evidence when the workspace supplies the anchors.
  const anchorData = useAnchorContext()
  const [loaded, setLoaded] = useState<AssessmentView | null>(view ?? null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (view || !aopEvalId) return
    let live = true
    axios.get(`/api/aop/${encodeURIComponent(aopEvalId)}/assessment`)
      .then((r) => { if (live) setLoaded(r.data as AssessmentView) })
      .catch((e) => { if (live) setError(apiError(e)) })
    return () => { live = false }
  }, [view, aopEvalId])

  if (error) return <p style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>
  if (!loaded) return <p style={{ color: MUTED, fontSize: 13 }}>Loading the assessment…</p>

  return (
    <div data-testid="handbook-assessment">
      <p data-testid="independence-banner" style={{ ...card, fontSize: 12.5,
        background: '#fbfbfa', color: INK }}>{loaded.banner.text}</p>

      {loaded.stale_kers.length > 0 && (
        <p data-testid="stale-banner" style={{ ...card, fontSize: 12.5,
          background: '#f7f3ea' }}>
          {loaded.stale_kers.length} relationship assessment(s) have been
          re-assessed since this screen's figures were copied from them:{' '}
          {loaded.stale_kers.map((s) => `KER ${s.ker_id}`).join(', ')}. The
          blocks below still show what was assessed, not what has changed.
        </p>
      )}

      {loaded.stale_authored.length > 0 && (
        <p data-testid="stale-authored-banner" style={{ ...card, fontSize: 12.5,
          background: '#f7f3ea' }}>
          {loaded.stale_authored.length} authored element(s) have a newer
          version than the one this AOP was built against.
        </p>
      )}

      {loaded.sections.map((section) => (
        <section key={section.section} style={card}
          data-testid="handbook-section" data-section={section.section}>
          <h3 style={{ margin: 0, fontSize: 14 }}>
            <span style={{ color: MUTED }}>§{section.section}</span>{' '}
            {section.label}
          </h3>

          {section.section === '4B' && section.rating && (
            <p style={{ fontSize: 12.5, marginTop: 8 }}>
              Confidence in the essentiality data, for the whole AOP:{' '}
              <Call value={section.rating} />
            </p>
          )}

          {section.narrative
            ? <BoundNarrative text={section.narrative} topicKey={section.topic_key}
                anchors={anchorData?.anchors} cards={anchorData?.cards}
                style={{ fontSize: 12.5, whiteSpace: 'pre-wrap' }} />
            : <p style={{ fontSize: 12.5, color: MUTED }}>
                Not written yet.
              </p>}

          {section.uncertainties && (
            <p style={{ fontSize: 12.5 }}>
              <strong>Uncertainties.</strong> {section.uncertainties}
            </p>
          )}

          {section.tables.map((t) => <TableFor key={t.id} table={t} />)}

          {section.section === '4B' && essentialityAction}

          <RestsOn entries={section.rests_on} />
        </section>
      ))}

      <p style={{ fontSize: 11.5, color: MUTED }}>
        {loaded.ker_calls_edit_location}
      </p>
    </div>
  )
}
