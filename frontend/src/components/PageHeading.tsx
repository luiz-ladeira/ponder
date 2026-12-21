/**
 * The top of every console tab: one h2, an optional one-line description, and
 * optional actions on the right. One component so every tab starts alike.
 */
import type { ReactNode } from 'react'

// Same values as INK and MUTED in Console.tsx, which imports this file.
const INK = '#1f2328'
const MUTED = '#6b7178'

export default function PageHeading({ title, sub, actions, after }: {
  title: string
  /** A button on the title line, right after the title. */
  after?: ReactNode
  sub?: ReactNode
  actions?: ReactNode
}) {
  return (
    <div style={{ marginBottom: 18, display: 'flex', flexWrap: 'wrap', alignItems: 'flex-start',
                  gap: '6px 12px' }}>
      <div style={{ flex: '1 1 320px', minWidth: 0 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap',
                      margin: '0 0 4px' }}>
          <h2 style={{ fontSize: 21, margin: 0, color: INK,
                       letterSpacing: '-0.015em' }}>{title}</h2>
          {after}
        </div>
        {sub && <p style={{ fontSize: 13, color: MUTED, margin: 0, lineHeight: 1.6 }}>{sub}</p>}
      </div>
      {actions && <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
        {actions}
      </div>}
    </div>
  )
}
