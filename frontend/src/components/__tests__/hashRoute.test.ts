/**
 * The hash router carries the AOP identifier (NU-06).
 *
 * `#/aop/<id>` has to survive a reload and be copyable, which is why the id
 * is in the URL and not in component state.
 *
 * D7B-08 (a): NU-03's parameter array is the surviving shape, so the single
 * identifier this task needed is read as `params[0]` and written with
 * `hashFor(route, [id])`. The clauses below are NU-06's own, restated against
 * that API; nothing they assert was weakened.
 */
import { describe, expect, it } from 'vitest'
import { hashFor, parseHash } from '../../useHashRoute'

describe('parseHash', () => {
  it('reads a bare route', () => {
    expect(parseHash('#/aop')).toEqual({ route: 'aop', params: [] })
    expect(parseHash('#/explorer')).toEqual({ route: 'explorer', params: [] })
  })

  it('reads a route with an identifier', () => {
    expect(parseHash('#/aop/aop-eval-1')).toEqual({ route: 'aop', params: ['aop-eval-1'] })
  })

  it('decodes an identifier that needed escaping', () => {
    expect(parseHash('#/aop/user%3Aab12').params[0]).toBe('user:ab12')
  })

  it('falls back to the landing page for anything else', () => {
    expect(parseHash('#/nonsense')).toEqual({ route: 'landing', params: [] })
    expect(parseHash('')).toEqual({ route: 'landing', params: [] })
  })

  it('round-trips through hashFor', () => {
    expect(parseHash(hashFor('aop', ['user:ab12']))).toEqual(
      { route: 'aop', params: ['user:ab12'] })
    expect(hashFor('aop')).toBe('#/aop')
  })
})
