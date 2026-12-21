/**
 * One name per destination (site map, finding 11): the three item pages are the KE, AOP and KER
 * workspaces, and the old names must not come back in labels, headings, tooltips or comments.
 */
import { describe, expect, it } from 'vitest'

// Every source file except tests (and the test setup, which is not shipped).
const files = import.meta.glob(['../../**/*.{ts,tsx}', '!../../**/__tests__/**', '!../../**/*.test.*', '!../../test/**'],
  { query: '?raw', import: 'default', eager: true }) as Record<string, string>

const OLD_NAMES = ['KE page', 'KER evaluation', 'Single KER assessment', 'Evaluate a new KER', 'PonderDB', 'Evidence bank', 'evidence bank']

// Kept on purpose, with the reason:
//  legacy/: AboutPanel.v0.2.0.tsx is a frozen copy of the v0.2.0 About page. It is not shown.
const ALLOWED = ['/legacy/']

describe('destination names', () => {
  it('reads the source files', () => {
    expect(Object.keys(files).length).toBeGreaterThan(50)
  })

  it('no source file uses a retired name', () => {
    const found: string[] = []
    for (const [path, text] of Object.entries(files)) {
      if (ALLOWED.some((a) => path.includes(a))) continue
      for (const old of OLD_NAMES) if (text.includes(old)) found.push(`${path}: ${old}`)
    }
    expect(found).toEqual([])
  })

  it.each(['KE workspace', 'KER workspace', 'AOP workspace'])('the interface uses the name "%s"', (name) => {
    const users = Object.entries(files).filter(([, text]) => text.includes(name)).map(([p]) => p)
    expect(users.length).toBeGreaterThan(0)
  })
})
