import { FEATURES, type FeatureKey, type FeatureState } from '../features'

/**
 * FE-02 — the only way an unbuilt surface may render.
 *
 * Frontend roadmap rules 1, 2 and 5: a placeholder states what will be there and
 * what it waits on, never synthesises a value that could read as a result, and
 * is visible rather than hidden. Do not add sample data to this component.
 */
export default function UnderConstruction({ feature, compact = false }: {
  feature: FeatureKey
  compact?: boolean
}) {
  const f = FEATURES[feature]
  if (compact) {
    return (
      <span
        title={`${f.what} — waiting on ${f.needs}`}
        style={{
          fontSize: 11, color: '#2b3136', background: '#f8eabe',
          border: '1px dashed #e0b73f', borderRadius: 5, padding: '1px 6px', whiteSpace: 'nowrap',
        }}
      >
        under construction · {f.item}
      </span>
    )
  }
  return (
    <div style={{
      border: '1px dashed #e0b73f', background: '#f8eabe', borderRadius: 8,
      padding: '0.75rem 0.9rem', fontSize: 12.5, color: '#2b3136', lineHeight: 1.55,
    }}>
      <strong style={{ display: 'block', marginBottom: 2 }}>
        {f.what} — not implemented ({f.item})
      </strong>
      <span style={{ color: '#3f464c' }}>
        {/* Widened read: FEATURES is `satisfies Record<string, Feature>`, so
            TypeScript narrows each entry to the literal it was written with.
            When the last 'blocked' feature became 'built' this comparison
            turned into a type error against a union that no longer contained
            it — a build break caused by progress, not by a mistake. Reading
            through FeatureState keeps the branch valid whichever states
            happen to be in use today. */}
        {(f.state as FeatureState) === 'blocked'
          ? 'Deliberately unavailable until ' : 'Waiting on '}{f.needs}.
      </span>
    </div>
  )
}
