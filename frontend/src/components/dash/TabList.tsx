import { useRef } from 'react'
import { FS } from './typeScale'

export interface TabDef { id: string; label: string }

export const tabId = (id: string) => `phealth-tab-${id}`
export const PANEL_ID = 'phealth-panel'

/**
 * The sections of the page as a WAI-ARIA tablist: one tab stop (the active tab), arrows with
 * wrap, Home and End, and a tab is active as soon as it is focused. The active tab is shown by
 * weight and a bottom border, not by colour alone.
 */
export default function TabList({ tabs, active, onSelect }: {
  tabs: TabDef[]; active: string; onSelect: (id: string) => void
}) {
  const refs = useRef<Record<string, HTMLButtonElement | null>>({})
  const go = (id: string) => { onSelect(id); refs.current[id]?.focus() }
  const onKeyDown = (e: React.KeyboardEvent, i: number) => {
    const n = tabs.length
    const to = e.key === 'ArrowRight' ? (i + 1) % n : e.key === 'ArrowLeft' ? (i + n - 1) % n
      : e.key === 'Home' ? 0 : e.key === 'End' ? n - 1 : -1
    if (to < 0) return
    e.preventDefault()
    go(tabs[to].id)
  }
  return (
    <div role="tablist" aria-label="Platform health sections"
         style={{ display: 'flex', flexWrap: 'wrap', gap: 4, borderBottom: '1px solid #d7d9d3' }}>
      {tabs.map((t, i) => {
        const on = t.id === active
        return (
          <button key={t.id} type="button" role="tab" id={tabId(t.id)} aria-selected={on} aria-controls={PANEL_ID}
                  tabIndex={on ? 0 : -1} ref={(el) => { refs.current[t.id] = el }}
                  onClick={() => onSelect(t.id)} onKeyDown={(e) => onKeyDown(e, i)}
                  style={{ fontSize: FS.body, fontWeight: on ? 600 : 400, color: '#1f2328', background: 'none',
                           border: 'none', borderBottom: `2px solid ${on ? '#1f2328' : 'transparent'}`,
                           padding: '6px 12px', marginBottom: -1, cursor: 'pointer' }}>
            {t.label}
          </button>
        )
      })}
    </div>
  )
}
