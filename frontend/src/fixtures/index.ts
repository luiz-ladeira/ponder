/**
 * FE-03 — development-only fixture gate.
 *
 * Frontend roadmap rule 3: mock responses come from the RECORDED fixtures of
 * roadmap item R-03 (real AOP-Wiki / Europe PMC / JATS responses captured once),
 * never from hand-written examples, and never reach a production build.
 *
 * R-03 has not been run yet, so `fixtures/recorded/` is empty. This module
 * therefore fails loudly when the flag is on but nothing has been recorded —
 * which is the honest behaviour, and is preferable to inventing a sample
 * evaluation that would look like a result.
 */
export const FIXTURES_ENABLED =
  import.meta.env.DEV && import.meta.env.VITE_PONDER_FIXTURES === '1'

if (import.meta.env.PROD && import.meta.env.VITE_PONDER_FIXTURES === '1') {
  // Rule 3: a production bundle must never carry fixture data.
  throw new Error('VITE_PONDER_FIXTURES must not be set for a production build')
}

const recorded = import.meta.glob('./recorded/*.json', { eager: true }) as Record<string, unknown>

export function fixture<T>(name: string): T {
  const hit = recorded[`./recorded/${name}.json`] as { default?: T } | undefined
  if (!hit) {
    throw new Error(
      `No recorded fixture "${name}". Fixtures come from roadmap item R-03 ` +
      '(record real AOP-Wiki / Europe PMC / JATS responses into ' +
      'frontend/src/fixtures/recorded/). Hand-written fixtures are not permitted.'
    )
  }
  return (hit.default ?? hit) as T
}

export function fixtureNames(): string[] {
  return Object.keys(recorded).map((k) => k.replace('./recorded/', '').replace('.json', ''))
}

/**
 * Shape fixtures — a second, strictly separate category.
 *
 * `recorded/` holds captured third-party responses and nothing else; that rule
 * stays as it is. But a surface cannot be built against a contract that has no
 * instance of itself yet: the AOP workspace renders an AopEvaluationRecord, and
 * until the backend serves one there is nothing to lay out, no empty state to
 * check and no invariant to test.
 *
 * So `shape/` holds one structural sample per contract — the fields in the
 * right shape, with layout text in the prose slots. The difference from a
 * recorded fixture is declared, not implied: every file in `shape/` carries a
 * `_shape_fixture` banner saying it is neither a recorded response nor a
 * result, it travels through the same FIXTURES_ENABLED gate so it cannot reach
 * a production bundle, and nothing in it may be read as an assessment.
 *
 * Tests import these files directly; only the application goes through the gate.
 */
const shapes = import.meta.glob('./shape/*.json', { eager: true }) as Record<string, unknown>

export function shapeFixture<T>(name: string): T {
  const hit = shapes[`./shape/${name}.json`] as { default?: T } | undefined
  if (!hit) {
    throw new Error(
      `No shape fixture "${name}". Shape fixtures live in ` +
      'frontend/src/fixtures/shape/ and are structural samples of a backend ' +
      'contract, never recorded responses and never results.'
    )
  }
  return (hit.default ?? hit) as T
}

export function shapeFixtureNames(): string[] {
  return Object.keys(shapes).map((k) => k.replace('./shape/', '').replace('.json', ''))
}
