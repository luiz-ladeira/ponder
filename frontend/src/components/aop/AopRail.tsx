/**
 * The AOP workspace's left rail: the AOP's own screens, in reading order.
 *
 * Relationships and key events have workspaces of their own, so the rail lists
 * neither. It names the AOP, says how many of its relationships are assessed,
 * and offers the six screens.
 */
import BackLabel from '../BackLabel'
import { type AopEvaluationRecord } from '../../aop/types'
import NavIcon, { type NavIconName } from '../NavIcon'
import EntryOrigin from '../EntryOrigin'
import { aopWikiAopUrl } from '../../links'

export type AopScreen = 'overview' | 'pathway' | 'assessment' | 'page' | 'evidence' | 'export'

export const AOP_SCREENS: { key: AopScreen; label: string; icon: NavIconName }[] = [
  { key: 'overview',   label: 'AOP overview',       icon: 'overview' },
  { key: 'pathway',    label: 'Pathway & levels',   icon: 'assessment' },
  { key: 'assessment', label: 'Overall assessment', icon: 'woe' },
  { key: 'page',       label: 'AOP page',           icon: 'page' },
  { key: 'evidence',   label: 'Evidence',           icon: 'bank' },
  { key: 'export',     label: 'Export',             icon: 'export' },
]

export default function AopRail({
  record, screen, onScreen, width, onLeave, leaveLabel = '← Back', onEdit,
}: {
  record: AopEvaluationRecord | null
  screen: AopScreen
  onScreen: (s: AopScreen) => void
  width: number
  /** Back to where the AOP was opened from. */
  onLeave: () => void
  leaveLabel?: string
  /** Opens the AOP's Edit card (who can see it, delete). */
  onEdit?: () => void
}) {
  const item = (active: boolean): React.CSSProperties => ({
    width: '100%', textAlign: 'left', display: 'flex', alignItems: 'center', gap: 9,
    fontSize: 13, padding: '7px 10px', borderRadius: 7, cursor: 'pointer', marginBottom: 2,
    boxSizing: 'border-box', minWidth: 0, overflowWrap: 'anywhere',
    background: active ? '#f0f1ee' : 'transparent',
    border: `1px solid ${active ? '#d7d9d3' : 'transparent'}`,
    color: active ? '#1f2328' : '#3f464c', fontWeight: active ? 600 : 400,
  })

  const links = record?.ker_links ?? []
  const nDone = links.filter((l) => l.status === 'done').length

  return (
    <nav
      aria-label="AOP workspace"
      style={{
        // The rail never takes more than 42% of the window: at 390px a fixed
        // 250px left the pathway 142px, which is not a column anyone can read.
        width, maxWidth: '42vw', flexShrink: 0, borderRight: '1px solid #e4e5e0',
        background: '#fcfcfb',
        height: '100%', display: 'flex', flexDirection: 'column',
        padding: '1rem 0.75rem', boxSizing: 'border-box', overflowX: 'hidden',
      }}
    >
      <button onClick={onLeave} style={{
        ...item(false), fontSize: 12, color: '#6b7178', marginBottom: 8, flexShrink: 0,
      }}><BackLabel text={leaveLabel} /></button>

      {record && (
        <div style={{
          flexShrink: 0, padding: '2px 10px 9px', marginBottom: 6,
          borderBottom: '1px solid #e4e5e0',
        }}>
          <div style={{ fontSize: 11.5, color: '#6b7178', fontFamily: 'ui-monospace, monospace' }}>
            AOP {record.aop_id}
          </div>
          <div style={{ fontSize: 13, fontWeight: 700, color: '#1f2328', lineHeight: 1.35 }}>
            {record.short_name || record.title}
          </div>
          <div style={{ fontSize: 11, color: '#6b7178', marginTop: 3 }}>
            {nDone}/{links.length} relationships assessed
          </div>
          {onEdit && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
              <button type="button" onClick={onEdit} title="Who can see this, and delete it"
                style={{ marginTop: 6, fontSize: 11, color: '#3f464c', border: '1px solid #c9ccc6',
                         borderRadius: 6, padding: '2px 8px', minHeight: 24, background: 'white', cursor: 'pointer' }}>Edit</button>
              <EntryOrigin wikiUrl={aopWikiAopUrl(record.aop_id)} />
            </div>
          )}
        </div>
      )}

      <div style={{ flex: 1, overflowY: 'auto', minHeight: 0 }}>
        {AOP_SCREENS.map((s) => (
          <button
            key={s.key}
            onClick={() => onScreen(s.key)}
            disabled={!record}
            aria-current={screen === s.key ? 'true' : undefined}
            style={{
              ...item(screen === s.key),
              cursor: record ? 'pointer' : 'default',
              color: record ? (screen === s.key ? '#1f2328' : '#3f464c') : '#9aa0a6',
            }}
          >
            <NavIcon name={s.icon} />
            <span style={{ flex: 1, minWidth: 0 }}>{s.label}</span>
          </button>
        ))}
      </div>
    </nav>
  )
}
