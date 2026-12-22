/**
 * The AOP workspace's left rail: two levels, AOP and KER.
 *
 * The rail is the only place the two levels meet, so it carries the hierarchy
 * explicitly rather than by indentation alone: an AOP-level group whose entries
 * are the three AOP screens, and a KER-level group listing every relationship
 * with its status and its ratings as they land. Selecting a relationship opens
 * it in the ordinary evaluation panel, and the panel's own sections appear
 * nested beneath it — the same sections, in the same order, as when that
 * relationship is assessed on its own.
 */
import BackLabel from '../BackLabel'
import { type AopEvaluationRecord } from '../../aop/types'
import { type NavSection } from '../SideNav'
import NavIcon from '../NavIcon'
import { hashFor } from '../../useHashRoute'
import { ConfidencePill, StatusPill } from './pills'

export type AopScreen = 'overview' | 'pathway' | 'assessment'

const AOP_SCREENS: { key: AopScreen; label: string; icon: 'assessment' | 'woe' | 'page' }[] = [
  { key: 'overview',   label: 'AOP overview',       icon: 'page' },
  { key: 'pathway',    label: 'Pathway & levels',   icon: 'assessment' },
  { key: 'assessment', label: 'Overall assessment', icon: 'woe' },
]

export default function AopRail({
  record, screen, onScreen, selectedKerId, onSelectKer,
  kerSections, kerSection, onKerSection, width, onLeave, leaveLabel = '← Back', onNewAop, onEdit,
}: {
  record: AopEvaluationRecord | null
  screen: AopScreen
  onScreen: (s: AopScreen) => void
  selectedKerId: string | null
  onSelectKer: (kerId: string | null) => void
  /** The evaluation panel's own sections, passed in unchanged. */
  kerSections: NavSection[]
  kerSection: string
  onKerSection: (key: string) => void
  width: number
  /** Back to where the AOP was opened from. */
  onLeave: () => void
  leaveLabel?: string
  onNewAop: () => void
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

  const groupLabel: React.CSSProperties = {
    fontSize: 11.5, letterSpacing: '0.07em', color: '#6b7178', fontWeight: 700,
    padding: '10px 10px 4px', textTransform: 'uppercase',
  }

  const links = record?.ker_links ?? []
  // An authored key event has no AOP-Wiki number and no page of its own.
  const keyEvents = (record?.key_events ?? []).filter((ke) => ke.origin === 'aopwiki')
  const nDone = links.filter((l) => l.status === 'done').length

  return (
    <nav
      aria-label="AOP workspace"
      style={{
        // The rail never takes more than 42% of the window: at 390px a fixed
        // 250px left the pathway 142px, which is not a column anyone can read.
        // Wide screens are unaffected (42vw is far above the rail's width).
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
            <button type="button" onClick={onEdit} title="Who can see this, and delete it"
              style={{ marginTop: 6, fontSize: 11, color: '#3f464c', border: '1px solid #c9ccc6',
                       borderRadius: 6, padding: '2px 8px', minHeight: 24, background: 'white', cursor: 'pointer' }}>Edit</button>
          )}
        </div>
      )}

      <div style={{ flex: 1, overflowY: 'auto', minHeight: 0 }}>
        <div style={groupLabel}>AOP level</div>
        {AOP_SCREENS.map((s) => (
          <button
            key={s.key}
            onClick={() => onScreen(s.key)}
            disabled={!record}
            aria-current={!selectedKerId && screen === s.key ? 'true' : undefined}
            style={{
              ...item(!selectedKerId && screen === s.key),
              cursor: record ? 'pointer' : 'default',
              color: record ? (!selectedKerId && screen === s.key ? '#1f2328' : '#3f464c') : '#9aa0a6',
            }}
          >
            <NavIcon name={s.icon} />
            <span style={{ flex: 1, minWidth: 0 }}>{s.label}</span>
          </button>
        ))}

        <div style={groupLabel}>
          KER level{links.length > 0 ? ` (${links.length})` : ''}
        </div>
        {links.length === 0 && (
          <p style={{ fontSize: 11.5, color: '#6b7178', padding: '0 10px', lineHeight: 1.6 }}>
            {record ? 'This AOP has no relationships yet.' : 'Load an AOP to list its relationships.'}
          </p>
        )}
        {links.map((l) => {
          const active = selectedKerId === l.ker_id
          return (
            <div key={l.ker_id}>
              <button
                onClick={() => onSelectKer(l.ker_id)}
                aria-current={active ? 'true' : undefined}
                title={l.title || `KER ${l.ker_id}`}
                style={{ ...item(active), flexDirection: 'column', alignItems: 'stretch', gap: 3 }}
              >
                <span style={{ display: 'flex', alignItems: 'center', gap: 6, minWidth: 0 }}>
                  <span style={{ fontSize: 11, fontFamily: 'ui-monospace, monospace', color: '#6b7178' }}>
                    KER {l.ker_id}
                  </span>
                  <StatusPill status={l.status} raw={l.status_raw} />
                </span>
                <span style={{ fontSize: 11.5, lineHeight: 1.35, color: '#4b5157' }}>
                  {l.title || '—'}
                </span>
                {(l.ratings || l.adjacency === 'non-adjacent') && (
                  <span style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                    {l.ratings && (
                      <>
                        <ConfidencePill rating={l.ratings.biological_plausibility} title="Biological plausibility" />
                        <ConfidencePill rating={l.ratings.empirical_support} title="Empirical support" />
                        <ConfidencePill rating={l.ratings.quantitative_understanding} title="Quantitative understanding" />
                      </>
                    )}
                    {l.adjacency === 'non-adjacent' && (
                      <span style={{ fontSize: 10, color: '#7d6212' }}>indirect</span>
                    )}
                  </span>
                )}
              </button>
              {active && l.evaluation_id && (
                <div style={{
                  margin: '2px 0 6px 8px', borderLeft: '1px solid #e4e5e0', paddingLeft: 8,
                }}>
                  {kerSections.map((sec) => (
                    <button
                      key={sec.key}
                      onClick={() => onKerSection(sec.key)}
                      aria-current={kerSection === sec.key ? 'true' : undefined}
                      style={{
                        width: '100%', textAlign: 'left', fontSize: 12, lineHeight: 1.4,
                        padding: '4px 6px', borderRadius: 5, boxSizing: 'border-box',
                        background: kerSection === sec.key ? '#f0f1ee' : 'transparent',
                        border: 'none', cursor: 'pointer',
                        color: kerSection === sec.key ? '#1f2328' : '#4b5157',
                        fontWeight: kerSection === sec.key ? 600 : 400,
                      }}
                    >{sec.label}</button>
                  ))}
                </div>
              )}
              {active && !l.evaluation_id && (
                <p style={{
                  fontSize: 11, color: '#6b7178', margin: '0 0 6px 16px', lineHeight: 1.55,
                }}>
                  {/* A cancelled relationship has no report for the same reason a
                      pending one has none, but it is not pending: it was started
                      and stopped, and saying "not assessed yet" would hide that. */}
                  {l.status === 'cancelled'
                    ? 'The run was cancelled before it finished, so there is no report. '
                      + 'Assessing it again starts a fresh run.'
                    : l.status === 'failed'
                      ? `The run failed, so there is no report. ${l.error || ''}`.trim()
                      : l.status === 'unknown'
                        ? 'The backend sent a status this interface does not recognise'
                          + `${l.status_raw ? ` ("${l.status_raw}")` : ''}, so whether a run `
                          + 'happened cannot be stated here.'
                        : 'Not assessed yet. Run it from the pathway screen.'}
                </p>
              )}
            </div>
          )
        })}

        {/* The key events are pages of their own: a link to each, which Back returns from. */}
        {keyEvents.length > 0 && (
          <>
            <div style={groupLabel}>Key events ({keyEvents.length})</div>
            {keyEvents.map((ke) => (
              <a
                key={ke.id}
                href={hashFor('ke', [ke.aopwiki_ke_id || ke.id])}
                title={`Open the KE workspace for ${ke.title}`}
                style={{ ...item(false), textDecoration: 'none', fontSize: 12, lineHeight: 1.35 }}
              >
                <span style={{ fontFamily: 'ui-monospace, monospace', color: '#6b7178' }}>KE {ke.aopwiki_ke_id || ke.id}</span>
                <span style={{ flex: 1, minWidth: 0 }}>{ke.short_name || ke.title}</span>
              </a>
            ))}
          </>
        )}
      </div>

      <div style={{ borderTop: '1px solid #e4e5e0', paddingTop: 8, marginTop: 8, flexShrink: 0 }}>
        <button onClick={onNewAop} style={{
          width: '100%', textAlign: 'left', display: 'flex', alignItems: 'center', gap: 9,
          fontSize: 13, fontWeight: 600, padding: '7px 10px', borderRadius: 7,
          cursor: 'pointer', boxSizing: 'border-box',
          background: '#eceee9', border: '1px solid #d7d9d3', color: '#3f464c',
        }}>
          <span style={{ fontSize: 14, lineHeight: 1 }}>＋</span>
          Load another AOP
        </button>
      </div>
    </nav>
  )
}
