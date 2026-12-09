/**
 * Key event essentiality — Handbook §4B, and the only rated AOP-level topic.
 *
 * The shape is the fidelity, so read this before changing it:
 *
 *   ONE confidence rating for the whole AOP. ONE rationale. ONE uncertainties
 *   narrative of its own. And a per-key-event evidence table with NO rating
 *   column of any kind.
 *
 * The temptation is to add a confidence column to the table — it would line up
 * with the per-KER ratings elsewhere in the app and it looks like an omission.
 * It is not an omission. The Handbook asks for one essentiality judgement
 * across the pathway, supported by what was manipulated and what happened; a
 * per-key-event rating is a number the method does not produce, and once drawn
 * it would be read, cited and exported as though it did. There is a component
 * test asserting that this table renders no rating, and it is there to fail
 * when someone adds the column back.
 */
import { type AopEssentiality, type EssentialityEvidence } from '../../aop/types'
import { ConfidencePill, srOnly } from './pills'

export default function EssentialityBlock({ essentiality, statementHref }: {
  essentiality: AopEssentiality | null
  /** Where a grounded statement is read, when the workspace can link to one. */
  statementHref?: (statementId: string) => string | null
}) {
  if (!essentiality) {
    return (
      <p style={{ fontSize: 12.5, color: '#6b7178', lineHeight: 1.65 }}>
        Essentiality has not been derived yet. It is composed once the relationships of this AOP
        have been assessed, from the manipulation evidence their statements carry.
      </p>
    )
  }

  const rows = essentiality.evidence || []
  const withData = rows.filter((r) => !r.has_no_data)

  return (
    <div data-testid="essentiality-block">
      {/* Exactly one rating, for the pathway. */}
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, marginBottom: 10 }}>
        <span style={{ fontSize: 12, color: '#6b7178' }}>Confidence in essentiality, for this AOP</span>
        <ConfidencePill rating={essentiality.confidence} />
      </div>

      <Narrative label="Rationale" text={essentiality.rationale} />
      <Narrative
        label="Uncertainties"
        text={essentiality.uncertainties}
        missing="No uncertainties narrative was produced. Section 4B requires one; treat its absence
                 as an incomplete assessment rather than as an absence of uncertainty."
      />

      <h4 style={{ fontSize: 13, margin: '16px 0 4px' }}>
        Essentiality evidence, by key event
      </h4>
      <p style={{ fontSize: 11.5, color: '#6b7178', lineHeight: 1.6, margin: '0 0 8px', maxWidth: 760 }}>
        What was manipulated in each key event and what followed. {withData.length} of {rows.length} key
        events have manipulation evidence; the rest are marked, because an untested key event is
        unestablished, not unessential. There is no rating in this table: the Handbook rates
        essentiality once, above.
      </p>

      <table data-testid="essentiality-table" style={{ borderCollapse: 'collapse', width: '100%', maxWidth: 1000 }}>
        <caption style={srOnly}>
          Essentiality evidence per key event: study type, what was manipulated, the observed impact
          and the grounded statements. No confidence rating is given per key event.
        </caption>
        <thead>
          <tr>
            {['Key event', 'Study type', 'What was manipulated', 'Observed impact', 'Statements']
              .map((h) => (
                <th key={h} scope="col" style={{
                  textAlign: 'left', fontSize: 11, color: '#6b7178', fontWeight: 600,
                  borderBottom: '1px solid #e4e5e0', padding: '5px 8px',
                }}>{h}</th>
              ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <EssentialityRow key={row.ke_id} row={row} statementHref={statementHref} />
          ))}
          {rows.length === 0 && (
            <tr>
              <td colSpan={5} style={{ fontSize: 12, color: '#6b7178', padding: '10px 8px' }}>
                No key events were examined for essentiality.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

function EssentialityRow({ row, statementHref }: {
  row: EssentialityEvidence
  statementHref?: (statementId: string) => string | null
}) {
  const cell: React.CSSProperties = {
    fontSize: 12, color: '#4b5157', padding: '7px 8px',
    borderBottom: '1px solid #f0f1ee', verticalAlign: 'top', lineHeight: 1.5,
  }
  if (row.has_no_data) {
    return (
      <tr data-testid={`essentiality-row-${row.ke_id}`}>
        <td style={{ ...cell, color: '#2b3136' }}>{row.ke_title}</td>
        <td colSpan={4} style={{ ...cell, color: '#7d6212', background: '#fbeec2' }}>
          No essentiality data: no study manipulating this key event was found in the assessed
          evidence. Its essentiality is unestablished.
        </td>
      </tr>
    )
  }
  return (
    <tr data-testid={`essentiality-row-${row.ke_id}`}>
      <td style={{ ...cell, color: '#2b3136' }}>{row.ke_title}</td>
      <td style={cell}>{row.study_type || '—'}</td>
      <td style={cell}>{row.what_was_manipulated || '—'}</td>
      <td style={cell}>{row.observed_impact || '—'}</td>
      <td style={cell}>
        {row.statement_ids.length === 0 ? '—' : row.statement_ids.map((sid) => {
          const href = statementHref?.(sid) || null
          return href ? (
            <a key={sid} href={href} style={{
              display: 'inline-block', marginRight: 6, fontSize: 11,
              fontFamily: 'ui-monospace, monospace', color: '#3f464c',
            }}>{sid}</a>
          ) : (
            <span key={sid} style={{
              display: 'inline-block', marginRight: 6, fontSize: 11,
              fontFamily: 'ui-monospace, monospace', color: '#6b7178',
            }}>{sid}</span>
          )
        })}
      </td>
    </tr>
  )
}

function Narrative({ label, text, missing }: { label: string; text: string; missing?: string }) {
  return (
    <div style={{ marginBottom: 10 }}>
      <div style={{ fontSize: 11, color: '#6b7178', fontWeight: 600, marginBottom: 2 }}>{label}</div>
      {text && text.trim() ? (
        <p style={{ fontSize: 12.5, color: '#2b3136', lineHeight: 1.7, margin: 0, maxWidth: 820 }}>
          {text}
        </p>
      ) : (
        <p style={{ fontSize: 12.5, color: '#7d6212', lineHeight: 1.7, margin: 0, maxWidth: 820 }}>
          {missing || `No ${label.toLowerCase()} was produced.`}
        </p>
      )}
    </div>
  )
}
