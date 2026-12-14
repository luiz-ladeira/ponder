import { EmptyState } from './UnderConstruction'

/** Mirrors backend ``models.evaluation.RunFingerprint``. */
export interface RunFingerprint {
  llm_provider?: string
  models?: Record<string, string>
  caps?: Record<string, number>
  feature_flags?: Record<string, boolean>
  preset?: string | null
  code_version?: string | null
  git_commit?: string | null
  git_dirty?: boolean | null
  aopwiki_snapshot?: string | null
  recorded_at?: string | null
}

/**
 * What produced this evaluation: provider, per-stage models, the caps that were
 * in force, and the code it ran on.
 *
 * Absent on evaluations recorded before the fingerprint existed, and shown as
 * absent rather than filled in — the configuration genuinely was not captured
 * for those runs, and inventing it would be worse than saying so.
 */
export default function RunConfiguration({ fp }: { fp?: RunFingerprint | null }) {
  if (!fp) return (
    <EmptyState
      what="Run configuration"
      why="This assessment was stored before the run captured its provider, models, caps and code version, so there is nothing to show for it."
    />
  )
  const row = (k: string, v?: string | number | null, title?: string) =>
    v == null || v === '' ? null : (
      <div key={k} style={{ display: 'flex', gap: 8, fontSize: 12, lineHeight: 1.7 }}>
        <span style={{ color: '#6b7178', minWidth: 128, flexShrink: 0 }} title={title}>{k}</span>
        <span style={{
          color: '#2b3136', fontFamily: 'ui-monospace, monospace', fontSize: 11.5,
          overflowWrap: 'anywhere',
        }}>{v}</span>
      </div>
    )
  const models = fp.models
    ? Object.entries(fp.models).map(([role, m]) => `${role}: ${m}`).join(' · ')
    : null
  const caps = fp.caps
    ? Object.entries(fp.caps).map(([k, v]) => `${k}=${v}`).join(' · ')
    : null
  const flagsOn = fp.feature_flags
    ? Object.entries(fp.feature_flags).filter(([, v]) => v).map(([k]) => k)
    : []
  const commit = fp.git_commit
    ? `${fp.git_commit}${fp.git_dirty ? ' (uncommitted changes present)' : ''}`
    : null
  return (
    <div style={{ border: '1px solid #e4e5e0', borderRadius: 8, padding: '10px 14px', background: '#fcfcfb' }}>
      <h4 style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 6, color: '#3f464c' }}>
        Run configuration
      </h4>
      {row('Provider', fp.llm_provider)}
      {row('Models', models, 'The model used at each stage of the run.')}
      {row('Preset', fp.preset, 'Named only when every cap it fixes still matches it; one edited cap means the run was not that preset.')}
      {row('Caps in force', caps, 'The effective limits at run start, after settings and environment overrides.')}
      {row('Features on', flagsOn.length ? flagsOn.join(' · ') : 'none')}
      {row('Code version', fp.code_version)}
      {row('Commit', commit, 'The commit of the working tree at run time.')}
      {row('AOP-Wiki snapshot', fp.aopwiki_snapshot, 'The snapshot the relationship structure was read from.')}
      {row('Recorded', fp.recorded_at ? new Date(fp.recorded_at).toLocaleString() : null)}
    </div>
  )
}
