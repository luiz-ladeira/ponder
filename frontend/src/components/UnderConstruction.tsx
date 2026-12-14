import { FEATURES, type FeatureKey, type FeatureState } from '../features'

/**
 * UX-12 — "this run produced none of these" is not "this is not built".
 *
 * The four call sites that used `UnderConstruction` were all on `built`
 * features: a run with no degradations, no PRISMA coverage line, no run
 * fingerprint, no study records. Each told the reader that a working surface
 * was unimplemented and named a roadmap item that had already shipped. An
 * empty result and an absent feature are different facts about the run, and
 * conflating them makes the build-status card unreadable: it is the thing
 * that is supposed to answer "what is still a stub?".
 *
 * So: `EmptyState` says the run produced nothing here. `UnderConstruction`
 * says the surface does not exist yet, and takes a `FeatureKey` whose state
 * is not `built`.
 */
export function EmptyState({ what, why, compact = false }: {
  /** What would have been shown, as a noun phrase. */
  what: string
  /** Why there is none, in the run's terms rather than the code's. */
  why: string
  compact?: boolean
}) {
  if (compact) {
    return (
      <span
        title={why}
        style={{
          fontSize: 11, color: '#3f464c', background: '#f6f7f4',
          border: '1px solid #e4e5e0', borderRadius: 5, padding: '1px 6px',
          whiteSpace: 'nowrap',
        }}
      >
        {what}: none
      </span>
    )
  }
  return (
    <div style={{
      border: '1px solid #e4e5e0', background: '#fcfcfb', borderRadius: 8,
      padding: '0.75rem 0.9rem', fontSize: 12.5, color: '#3f464c', lineHeight: 1.55,
    }}>
      <strong style={{ display: 'block', marginBottom: 2 }}>{what}: none</strong>
      <span style={{ color: '#6b7178' }}>{why}</span>
    </div>
  )
}

/**
 * FE-02 — the only way an unbuilt surface may render.
 *
 * Frontend roadmap rules 1, 2 and 5: a placeholder states what will be there and
 * what it waits on, never synthesises a value that could read as a result, and
 * is visible rather than hidden. Do not add sample data to this component.
 *
 * For a run that simply produced nothing, use `EmptyState` above.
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
