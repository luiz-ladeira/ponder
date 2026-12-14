/**
 * NU-03's acceptance criterion.
 *
 * *Done when:* the existing routes still resolve, and `#/console/users/abc`
 * yields params `['users','abc']`.
 */
import { describe, expect, it } from 'vitest'
import { hashFor, parseHash } from '../useHashRoute'

describe('the routes that existed before still resolve', () => {
  it.each(['landing', 'ker', 'explorer', 'aop'])('resolves #/%s', (name) => {
    expect(parseHash(`#/${name}`)).toEqual({ route: name, params: [] })
  })

  it('accepts the hash without its slash', () => {
    expect(parseHash('#ker').route).toBe('ker')
  })

  it('takes an empty or unknown hash to the landing route', () => {
    expect(parseHash('')).toEqual({ route: 'landing', params: [] })
    expect(parseHash('#/')).toEqual({ route: 'landing', params: [] })
    expect(parseHash('#/nowhere/at/all')).toEqual({ route: 'landing', params: [] })
  })
})

describe('parameters after the route', () => {
  it('yields ["users","abc"] for #/console/users/abc', () => {
    expect(parseHash('#/console/users/abc')).toEqual({
      route: 'console', params: ['users', 'abc'],
    })
  })

  it('ignores a trailing slash and repeated separators', () => {
    expect(parseHash('#/console/users/abc/').params).toEqual(['users', 'abc'])
    expect(parseHash('#/console//users//abc').params).toEqual(['users', 'abc'])
  })

  it('decodes a segment that was encoded', () => {
    expect(parseHash('#/console/users/a%20b').params).toEqual(['users', 'a b'])
  })

  it('passes a malformed segment through rather than throwing', () => {
    expect(() => parseHash('#/console/users/%E0%A4%A')).not.toThrow()
    expect(parseHash('#/console/users/%E0%A4%A').params[1]).toBe('%E0%A4%A')
  })
})

describe('writing a hash', () => {
  it('round-trips a route with parameters', () => {
    expect(hashFor('console', ['users', 'abc'])).toBe('#/console/users/abc')
    expect(parseHash(hashFor('console', ['users', 'abc'])).params).toEqual(['users', 'abc'])
  })

  it('writes a bare route with no trailing slash', () => {
    expect(hashFor('ker')).toBe('#/ker')
  })

  it('encodes a parameter that needs it', () => {
    expect(hashFor('console', ['users', 'a b'])).toBe('#/console/users/a%20b')
  })

  it('drops empty parameters rather than emitting an empty segment', () => {
    expect(hashFor('console', ['users', ''])).toBe('#/console/users')
  })
})
