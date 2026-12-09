/**
 * The landing page's moving part: an Adverse Outcome Pathway as a chain, with
 * each link selectable.
 *
 * A decorative chart on a front page is noise. This one does the explaining:
 * a visitor who does not know what a Key Event Relationship is can watch the
 * highlight travel along the chain and see that Ponder assesses the LINKS,
 * not the events — which is the single thing most people get wrong about an
 * AOP on first contact.
 *
 * It cycles on its own so the page is alive on arrival, and stops the moment
 * a pointer or the keyboard takes over: motion that keeps moving while you
 * are reading is an irritation, not a feature. Each link is a real button,
 * so the whole thing is reachable by Tab.
 *
 * The pathway is AOP-Wiki's aromatase-inhibition pathway, used because it is
 * real and widely known. The three ratings shown are ILLUSTRATIVE and say so
 * on screen — inventing plausible-looking grades for a real relationship and
 * presenting them as output would be the one thing this tool exists not to do.
 */
import { useEffect, useState } from 'react'

const PRIMARY = '#3f464c'
const MUTED = '#6b7178'
const INK = '#1f2328'

interface Node { label: string; kind: 'MIE' | 'KE' | 'AO' }
interface Link {
  /** Shown while this link is selected. */
  ratings: { axis: string; grade: 'High' | 'Moderate' | 'Low' }[]
}

const NODES: Node[] = [
  { label: 'Aromatase inhibition', kind: 'MIE' },
  { label: 'Reduced 17β-estradiol', kind: 'KE' },
  { label: 'Reduced vitellogenin', kind: 'KE' },
  { label: 'Population decline', kind: 'AO' },
]

const LINKS: Link[] = [
  { ratings: [{ axis: 'Biological plausibility', grade: 'High' },
              { axis: 'Empirical support', grade: 'High' },
              { axis: 'Quantitative understanding', grade: 'Moderate' }] },
  { ratings: [{ axis: 'Biological plausibility', grade: 'High' },
              { axis: 'Empirical support', grade: 'Moderate' },
              { axis: 'Quantitative understanding', grade: 'Moderate' }] },
  { ratings: [{ axis: 'Biological plausibility', grade: 'Moderate' },
              { axis: 'Empirical support', grade: 'Low' },
              { axis: 'Quantitative understanding', grade: 'Low' }] },
]

/** The agreed palette: Okabe-Ito hues, legible at small sizes. */
const GRADE: Record<string, { fg: string; bg: string }> = {
  High: { fg: '#35611f', bg: '#d9e8cf' },
  Moderate: { fg: '#7d5200', bg: '#f8eabe' },
  Low: { fg: '#8d3621', bg: '#f3d0c3' },
}

const KIND_LABEL: Record<Node['kind'], string> = {
  MIE: 'Molecular initiating event',
  KE: 'Key event',
  AO: 'Adverse outcome',
}

export default function AopChain() {
  const [active, setActive] = useState(0)
  const [held, setHeld] = useState(false)

  useEffect(() => {
    if (held) return
    const t = setInterval(() => setActive((i) => (i + 1) % LINKS.length), 3200)
    return () => clearInterval(t)
  }, [held])

  return (
    <div
      onMouseLeave={() => setHeld(false)}
      style={{
        background: 'white', border: '1px solid #e4e5e0', borderRadius: 14,
        padding: '18px 20px 16px', boxShadow: '0 4px 20px rgba(31,35,40,0.05)',
      }}
    >
      <style>{`
        @keyframes ponder-rise {
          from { opacity: 0; transform: translateY(8px); }
          to   { opacity: 1; transform: translateY(0); }
        }
        .ponder-link-btn {
          background: none; border: none; padding: 0; cursor: pointer;
          display: flex; flex-direction: column; align-items: center;
          flex: 1 1 0; min-width: 0;
        }
        .ponder-link-btn:focus-visible {
          outline: 2px solid ${PRIMARY}; outline-offset: 3px; border-radius: 6px;
        }
        .ponder-node {
          transition: border-color .32s ease, background .32s ease, color .32s ease;
        }
        .ponder-rail {
          transition: background .32s ease, height .32s ease;
        }
        .ponder-panel { animation: ponder-rise .32s ease both; }
      `}</style>

      <div style={{
        fontSize: 11, fontWeight: 700, letterSpacing: '0.05em',
        textTransform: 'uppercase', color: MUTED, marginBottom: 12,
      }}>
        What Ponder assesses
      </div>

      {/* ── the chain ─────────────────────────────────────────────────── */}
      <div style={{ display: 'flex', alignItems: 'stretch', gap: 0 }}>
        {NODES.map((n, i) => (
          <NodeAndLink key={n.label} node={n} index={i} active={active}
                       onPick={(k) => { setHeld(true); setActive(k) }} />
        ))}
      </div>

      {/* ── what the selected link is rated on ────────────────────────── */}
      <div key={active} className="ponder-panel" style={{
        marginTop: 16, paddingTop: 14, borderTop: '1px solid #f6f7f4',
      }}>
        <div style={{ fontSize: 13, color: INK, marginBottom: 10, lineHeight: 1.5 }}>
          <strong>{NODES[active].label}</strong>
          <span style={{ color: PRIMARY, margin: '0 7px' }}>→</span>
          <strong>{NODES[active + 1].label}</strong>
        </div>
        <div style={{ display: 'flex', gap: 7, flexWrap: 'wrap' }}>
          {LINKS[active].ratings.map((r) => (
            <span key={r.axis} style={{
              fontSize: 11.5, borderRadius: 999, padding: '3px 10px',
              color: GRADE[r.grade].fg, background: GRADE[r.grade].bg,
              fontWeight: 600,
            }}>
              {r.axis}: {r.grade}
            </span>
          ))}
        </div>
        <div style={{ fontSize: 11, color: MUTED, marginTop: 10, lineHeight: 1.5 }}>
          A real pathway; the grades above are an illustration of the output,
          not an assessment Ponder has run.
        </div>
      </div>
    </div>
  )
}

function NodeAndLink({ node, index, active, onPick }: {
  node: Node; index: number; active: number; onPick: (i: number) => void
}) {
  const isLast = index === NODES.length - 1
  // A node is lit when it is one of the two ends of the selected link.
  const lit = index === active || index === active + 1
  return (
    <>
      <div style={{ flex: '0 0 auto', width: 92, textAlign: 'center' }}>
        <div className="ponder-node" style={{
          border: `1.5px solid ${lit ? PRIMARY : '#e4e5e0'}`,
          background: lit ? '#f0f1ee' : 'white',
          borderRadius: 10, padding: '9px 6px', minHeight: 62,
          display: 'flex', flexDirection: 'column', justifyContent: 'center',
        }}>
          <div style={{
            fontSize: 9.5, fontWeight: 700, letterSpacing: '0.04em',
            color: lit ? PRIMARY : '#9aa0a6', marginBottom: 3,
          }} title={KIND_LABEL[node.kind]}>{node.kind}</div>
          <div style={{
            fontSize: 11, lineHeight: 1.35, color: lit ? INK : '#6b7178',
          }}>{node.label}</div>
        </div>
      </div>

      {!isLast && (
        <button
          className="ponder-link-btn"
          onMouseEnter={() => onPick(index)}
          onFocus={() => onPick(index)}
          onClick={() => onPick(index)}
          aria-label={`Key event relationship ${index + 1}: ${node.label} to ${NODES[index + 1].label}`}
          style={{ justifyContent: 'center' }}
        >
          <div style={{
            fontSize: 9.5, fontWeight: 700, letterSpacing: '0.04em',
            color: index === active ? PRIMARY : '#c9ccc6', marginBottom: 4,
          }}>KER</div>
          <div className="ponder-rail" style={{
            width: '100%', height: index === active ? 4 : 2, borderRadius: 2,
            background: index === active ? PRIMARY : '#e4e5e0',
          }} />
          <div style={{
            fontSize: 13, lineHeight: 1, marginTop: 3,
            color: index === active ? PRIMARY : '#c9ccc6',
          }}>▸</div>
        </button>
      )}
    </>
  )
}
