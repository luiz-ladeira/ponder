import { useEffect, useState } from 'react'
import axios from 'axios'
import RatingMark from '../design/RatingMark'
import { ratingState } from '../design/ratingState'

/**
 * How the overall call is formed — the two modes, and the card that explains them.
 *
 * Handbook mode is the default and reports the three KER calls separately: the
 * Handbook gives no rule for combining them, so Ponder does not invent one.
 * Matrix mode shows Ponder's BP×empirical convenience indicator, which exists
 * because the AOP-Wiki schema requires one value on relationship/evidence.
 *
 * The matrix grid and its guardrails are fetched from /api/woe/rollup-modes,
 * which reads them out of verdict_engine._WOE_MATRIX — the card can therefore
 * never show a rule the run did not apply.
 */

export type RollupMode = 'handbook' | 'matrix'

const STORAGE_KEY = 'ponder.rollupMode'

// Every component that calls the hook holds its own copy of the mode. The page
// header and the roll-up block are two such components on one screen, and
// changing the mode in one used to leave the other showing the old one until it
// remounted. A window event keeps all of them in step.
const MODE_EVENT = 'ponder:rollup-mode'

function storedMode(): RollupMode {
  return localStorage.getItem(STORAGE_KEY) === 'matrix' ? 'matrix' : 'handbook'
}

export function useRollupMode(): [RollupMode, (m: RollupMode) => void] {
  const [mode, setMode] = useState<RollupMode>(storedMode)
  useEffect(() => {
    const onChange = () => setMode(storedMode())
    window.addEventListener(MODE_EVENT, onChange)
    return () => window.removeEventListener(MODE_EVENT, onChange)
  }, [])
  const set = (m: RollupMode) => {
    localStorage.setItem(STORAGE_KEY, m)
    setMode(m)
    window.dispatchEvent(new Event(MODE_EVENT))
  }
  return [mode, set]
}

interface MatrixCell { empirical: string; result: string }
interface MatrixRow { bp: string; cells: MatrixCell[] }
interface ModesPayload {
  default_mode: RollupMode
  modes: {
    handbook: { label: string; headline: string; summary: string; export_note: string }
    matrix: {
      label: string; headline: string; summary: string
      columns: string[]; rows: MatrixRow[]; guardrails: string[]; qu_note: string
    }
  }
}

export function WoeModeSwitch({ mode, onChange }: { mode: RollupMode; onChange: (m: RollupMode) => void }) {
  return (
    <div style={{ display: 'inline-flex', border: '1px solid #c9ccc6', borderRadius: 6, overflow: 'hidden' }}>
      {(['handbook', 'matrix'] as const).map((m) => (
        <button
          key={m}
          onClick={() => onChange(m)}
          title={m === 'handbook'
            ? 'Report the three Handbook calls separately, with no combined per-KER value'
            : "Show Ponder's BP×empirical convenience indicator"}
          style={{
            fontSize: 11.5, padding: '4px 10px', border: 'none', cursor: 'pointer',
            background: mode === m ? '#f0f1ee' : 'white',
            color: mode === m ? '#1f2328' : '#4b5157',
            fontWeight: mode === m ? 600 : 400,
          }}
        >{m === 'handbook' ? 'Handbook' : 'Ponder matrix'}</button>
      ))}
    </div>
  )
}

/** The trigger — a button, not a hover: the explanation is worth a click. */
export function WoeExplainerButton({ onClick, label = 'how this call is formed' }: {
  onClick: () => void; label?: string
}) {
  return (
    <button
      onClick={onClick}
      style={{
        fontSize: 11, color: '#1f2328', background: 'none', border: 'none',
        borderBottom: '1px dotted #c9ccc6', cursor: 'pointer', padding: 0,
      }}
    >{label}</button>
  )
}

export function WoeExplainerCard({ mode, bp, empirical, qu, overall, onClose, onModeChange }: {
  mode: RollupMode
  bp?: string
  empirical?: string
  qu?: string
  overall?: string
  onClose: () => void
  onModeChange: (m: RollupMode) => void
}) {
  const [data, setData] = useState<ModesPayload | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    axios.get('/api/woe/rollup-modes').then(r => setData(r.data)).catch(() => setFailed(true))
  }, [])

  const hb = data?.modes.handbook
  const mx = data?.modes.matrix

  // The cell this evaluation actually landed on. Empirical Low and Not Specified
  // share the Low column, which is why the lookup folds them together here too.
  const empColumn = empirical === 'High' ? 'High' : empirical === 'Moderate' ? 'Moderate' : 'Low'
  const isCurrentCell = (rowBp: string, col: string) =>
    !!bp && rowBp === bp && col === empColumn

  return (
    <div
      onClick={onClose}
      style={{
        position: 'fixed', inset: 0, zIndex: 1200, background: 'rgba(31,35,40,0.45)',
        display: 'flex', alignItems: 'flex-start', justifyContent: 'center',
        padding: '3rem 1rem', overflowY: 'auto',
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          background: 'white', borderRadius: 12, padding: '1.5rem', maxWidth: 720,
          width: '100%', boxShadow: '0 25px 60px rgba(0,0,0,0.3)', position: 'relative',
        }}
      >
        <button
          onClick={onClose}
          style={{
            position: 'absolute', top: 14, right: 14, background: '#f6f7f4', border: 'none',
            borderRadius: 6, padding: '4px 12px', cursor: 'pointer', fontSize: 13, color: '#4b5157',
          }}
        >✕ Close</button>

        <h3 style={{ margin: '0 0 4px', fontSize: '1.05rem' }}>How the overall call is formed</h3>
        <p style={{ fontSize: 12.5, color: '#6b7178', margin: '0 0 14px' }}>
          Two modes. The Handbook keeps the three calls apart; Ponder's matrix combines two of
          them because the AOP-Wiki schema requires a single value.
        </p>

        <div style={{ marginBottom: 16 }}>
          <WoeModeSwitch mode={mode} onChange={onModeChange} />
        </div>

        {failed && (
          <p style={{ fontSize: 12.5, color: '#8d3621' }}>
            The rule could not be loaded from the server, so nothing is shown here rather than a
            restated copy that might not match the code.
          </p>
        )}

        {/* ── Handbook ───────────────────────────────────────────────── */}
        <div style={{
          border: '1px solid ' + (mode === 'handbook' ? '#d7d9d3' : '#e4e5e0'),
          background: mode === 'handbook' ? '#f6f7f4' : 'white',
          borderRadius: 10, padding: '12px 14px', marginBottom: 12,
        }}>
          <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 4 }}>
            Handbook {mode === 'handbook' && <span style={{ fontSize: 10.5, color: '#1f2328' }}>· in use</span>}
          </div>
          <div style={{ fontSize: 12, color: '#3f464c', marginBottom: 8 }}>{hb?.headline}</div>
          <p style={{ fontSize: 12.5, color: '#4b5157', lineHeight: 1.6, margin: '0 0 10px' }}>{hb?.summary}</p>

          {/* The Handbook figure: three calls, no merge step — there is no cell to point at. */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', margin: '0 0 10px' }}>
            {[['Biological plausibility', bp], ['Empirical support', empirical], ['Quantitative understanding', qu]].map(
              ([label, rating]) => (
                <div key={label as string} style={{
                  border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 10px', background: 'white', minWidth: 150,
                }}>
                  <div style={{ fontSize: 10.5, color: '#6b7178', marginBottom: 4 }}>{label}</div>
                  {rating
                    ? <RatingMark state={ratingState(rating as string)} variant="pill" />
                    : <span>{'\u2014'}</span>}
                </div>
              ))}
            <div style={{ fontSize: 11.5, color: '#9aa0a6', maxWidth: 160, lineHeight: 1.45 }}>
              reported side by side · no combining step at relationship level
            </div>
          </div>
          <p style={{ fontSize: 11.5, color: '#6b7178', lineHeight: 1.55, margin: 0 }}>{hb?.export_note}</p>
        </div>

        {/* ── Ponder matrix ──────────────────────────────────────────── */}
        <div style={{
          border: '1px solid ' + (mode === 'matrix' ? '#d7d9d3' : '#e4e5e0'),
          background: mode === 'matrix' ? '#f6f7f4' : 'white',
          borderRadius: 10, padding: '12px 14px',
        }}>
          <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 4 }}>
            Ponder matrix {mode === 'matrix' && <span style={{ fontSize: 10.5, color: '#1f2328' }}>· in use</span>}
          </div>
          <div style={{ fontSize: 12, color: '#3f464c', marginBottom: 8 }}>{mx?.headline}</div>
          <p style={{ fontSize: 12.5, color: '#4b5157', lineHeight: 1.6, margin: '0 0 10px' }}>{mx?.summary}</p>

          {mx && (
            <table style={{ borderCollapse: 'collapse', marginBottom: 10 }}>
              <thead>
                <tr>
                  <th style={{ ...TH, background: 'white', border: 'none' }} />
                  <th colSpan={mx.columns.length} style={{ ...TH, fontSize: 10.5, color: '#6b7178' }}>
                    Empirical support
                  </th>
                </tr>
                <tr>
                  <th style={{ ...TH, fontSize: 10.5, color: '#6b7178' }}>Biological plausibility</th>
                  {mx.columns.map((c) => <th key={c} style={TH}>{c}</th>)}
                </tr>
              </thead>
              <tbody>
                {mx.rows.map((row) => (
                  <tr key={row.bp}>
                    <th style={{ ...TH, textAlign: 'left' }}>{row.bp}</th>
                    {row.cells.map((cell) => {
                      const here = isCurrentCell(row.bp, cell.empirical)
                      return (
                        <td
                          key={cell.empirical}
                          title={here ? 'This evaluation landed here' : undefined}
                          style={{
                            border: here ? '2px solid #1f2328' : '1px solid #e4e5e0',
                            padding: '5px 10px', textAlign: 'center',
                          }}
                        >
                          <RatingMark state={ratingState(cell.result)} variant="cell" />
                          {here && <div style={{ fontSize: 9.5, fontWeight: 600, color: '#1f2328' }}>this KER</div>}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {bp && empirical && (
            <p style={{ fontSize: 12, color: '#3f464c', margin: '0 0 8px' }}>
              This evaluation: biological plausibility <strong>{bp}</strong> × empirical support{' '}
              <strong>{empirical}</strong>
              {empirical !== empColumn && <> (read in the <strong>{empColumn}</strong> column)</>}
              {' → '}<strong>{overall || '—'}</strong>.
            </p>
          )}

          {mx && (
            <>
              <div style={{ fontSize: 11.5, fontWeight: 600, color: '#3f464c', marginBottom: 4 }}>Guardrails</div>
              <ul style={{ margin: '0 0 8px 1.1rem', padding: 0, fontSize: 11.5, color: '#4b5157', lineHeight: 1.6 }}>
                {mx.guardrails.map((g, i) => <li key={i}>{g}</li>)}
              </ul>
              <p style={{ fontSize: 11.5, color: '#6b7178', margin: 0 }}>{mx.qu_note}</p>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

const TH: React.CSSProperties = {
  border: '1px solid #e4e5e0', padding: '6px 12px', fontSize: 11.5,
  fontWeight: 600, color: '#3f464c', background: '#fcfcfb', textAlign: 'center',
}
