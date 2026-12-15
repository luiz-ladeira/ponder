/**
 * The AOP-Wiki link builders, and the rule that they are the only place the
 * host is written down.
 *
 * The defect these cover: the key-event cards carried no href at all, and the
 * one AOP-Wiki URL in the AOP layer was inlined in a component and pointed at
 * /aops/{id} for a user-authored AOP, which has no such page.
 */
import { describe, expect, it } from 'vitest'
import {
  aopWikiAopUrl, aopWikiKeUrl, aopWikiKerUrl, isUserAuthoredAopId,
} from '../links'

describe('aopWikiAopUrl', () => {
  it('links an AOP-Wiki AOP by its number', () => {
    expect(aopWikiAopUrl('17')).toBe('https://aopwiki.org/aops/17')
  })

  it('gives a user-authored AOP no link, because it has no page', () => {
    expect(aopWikiAopUrl('user:9f3a2b1c')).toBe('')
  })

  it('gives nothing for an identifier that is not an AOP-Wiki number', () => {
    expect(aopWikiAopUrl('')).toBe('')
    expect(aopWikiAopUrl(null)).toBe('')
    expect(aopWikiAopUrl('aop-17')).toBe('')
  })
})

describe('isUserAuthoredAopId', () => {
  it('recognises the user: prefix the author route mints', () => {
    expect(isUserAuthoredAopId('user:9f3a2b1c')).toBe(true)
    expect(isUserAuthoredAopId('USER:9f3a2b1c')).toBe(true)
    expect(isUserAuthoredAopId('17')).toBe(false)
    expect(isUserAuthoredAopId(null)).toBe(false)
  })

  it('recognises the PA code a new authored AOP is given', () => {
    expect(isUserAuthoredAopId('PA0003')).toBe(true)
    expect(isUserAuthoredAopId('pa0003')).toBe(true)
    expect(isUserAuthoredAopId('PA')).toBe(false)
    expect(aopWikiAopUrl('PA0003')).toBe('')
  })
})

describe('aopWikiKeUrl', () => {
  it('links a key event to its AOP-Wiki event page', () => {
    expect(aopWikiKeUrl('888')).toBe('https://aopwiki.org/events/888')
  })

  it('gives a key event authored here no link', () => {
    expect(aopWikiKeUrl('888', 'user')).toBe('')
  })

  it('refuses an identifier AOP-Wiki never issued, whatever the origin says', () => {
    // The origin field is the backend's claim; a non-numeric id is evidence.
    expect(aopWikiKeUrl('user:ke-1-mitochondrial-dysfunction', 'aopwiki')).toBe('')
    expect(aopWikiKeUrl(null)).toBe('')
  })
})

describe('aopWikiKerUrl', () => {
  it('links a relationship to its AOP-Wiki relationship page', () => {
    expect(aopWikiKerUrl('1693')).toBe('https://aopwiki.org/relationships/1693')
  })

  it('gives a relationship authored here no link', () => {
    expect(aopWikiKerUrl('1693', 'user')).toBe('')
  })
})

/* ── the host is written down once ───────────────────────────────────────── */

/**
 * Every source file under src/, as text.
 *
 * Read through Vite's own glob rather than the filesystem: the test then sees
 * exactly the modules the bundle sees, and needs no Node typings.
 */
const SOURCES = import.meta.glob('../**/*.{ts,tsx}', {
  query: '?raw', import: 'default', eager: true,
}) as Record<string, string>

/**
 * Paths relative to src/, with the test and fixture trees left out.
 *
 * A sibling test file comes back keyed `./name.test.ts` rather than
 * `../__tests__/name.test.ts`, because the glob is written from inside this
 * directory. The directory filter alone therefore missed it, and the first
 * second test file added here turned this suite into a crash on `undefined`.
 * Suffix and directory are both excluded, so neither form gets through.
 */
function sourceFiles(): string[] {
  return Object.keys(SOURCES)
    .map((k) => k.replace(/^\.\.\//, ''))
    .filter((rel) => !rel.includes('__tests__/') && !rel.startsWith('./')
      && !rel.startsWith('fixtures/') && !/\.test\.tsx?$/.test(rel))
    .sort()
}

const textOf = (rel: string) => SOURCES[`../${rel}`]

/**
 * `explorer/engine.ts` is the standalone AOP-Wiki Explorer canvas: a
 * framework-agnostic module with no imports at all, which builds its panels as
 * HTML strings and is not part of the assessment path. It is excluded here
 * deliberately rather than overlooked.
 */
const EXEMPT = ['explorer/engine.ts']

describe('one definition of the AOP-Wiki host', () => {
  it('appears in links.ts and nowhere else that builds a link', () => {
    const offenders = sourceFiles()
      .filter((rel) => rel !== 'links.ts' && !EXEMPT.includes(rel))
      .filter((rel) => textOf(rel).includes('aopwiki.org/'))
    expect(offenders).toEqual([])
  })

  it('scanned the tree it claims to have scanned', () => {
    const files = sourceFiles()
    expect(files).toContain('links.ts')
    expect(files).toContain('components/aop/AopPathway.tsx')
    expect(files.length).toBeGreaterThan(20)
  })
})
