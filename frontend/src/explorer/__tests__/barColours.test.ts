/**
 * NV-02 and NV-03, against the release census the application actually ships.
 *
 * The shipped JSON is read from disk rather than mocked. The defect being
 * closed is that a second palette travels INSIDE that file, so a fixture of
 * my own invention would test the fixture.
 *
 * *NV-02 done when:* bar fills come only from the bar namespace and donut
 * fills only from the donut namespace. Scoped by owner decision OD-01 B to
 * the status panel: the assessment-level bars keep the colours of the donut
 * they sit under. The test states that scope rather than hiding it.
 *
 * *NV-03 done when:* the set of lifted segments is unchanged by the recolour.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { isDoneSeries, segColour } from '../engine'
import { BAR_HEXES, DONUT, DONUT_HEXES, STATUS_BAR } from '../../design/tokens'

const DATA = JSON.parse(
  readFileSync(join(process.cwd(), 'public/aopwiki_graph_data.json'), 'utf8'),
)
const GROUPS: { key: string; series: { name: string; col: string }[] }[] = DATA.census.groups
const group = (key: string) => {
  const g = GROUPS.find((x) => x.key === key)
  if (!g) throw new Error(`no census group ${key}; the shipped data changed shape`)
  return g
}

/** The predicate the tour step used BEFORE the recolour: fill is donut green. */
const liftedBefore = (ser: { col: string }) => ser.col !== DONUT.done

describe('the status bars take the bar namespace', () => {
  const status = group('status')

  it('has a series for every OECD status the census counts', () => {
    expect(status.series.map((s) => s.name)).toEqual([
      'Not Specified', 'Under Development', 'Under Review',
      'ESCA Approved', 'WPHA/WNT Endorsed',
    ])
  })

  it('draws every segment from a bar token', () => {
    for (const ser of status.series) {
      expect(BAR_HEXES, `series ${ser.name}`).toContain(segColour(status, ser))
    }
  })

  it('draws no segment in a donut colour', () => {
    for (const ser of status.series) {
      expect(DONUT_HEXES).not.toContain(segColour(status, ser))
    }
  })

  it('ignores the colour the release JSON ships for the series', () => {
    // Every status series carried its own hex in the data; none of them is
    // what gets drawn now.
    for (const ser of status.series) {
      expect(segColour(status, ser)).not.toBe(ser.col)
    }
  })
})

describe('the assessment-level bars keep their donut colours (OD-01 B)', () => {
  it.each(['alevel', 'klevel'])('leaves %s on the donut namespace', (key) => {
    const g = group(key)
    for (const ser of g.series) {
      expect(segColour(g, ser)).toBe(ser.col)
      expect(DONUT_HEXES, `series ${ser.name}`).toContain(ser.col)
    }
  })

  it('keeps the donut above each panel on the donut namespace', () => {
    for (const key of ['alevel', 'klevel']) {
      for (const ser of group(key).series) expect(DONUT_HEXES).toContain(ser.col)
    }
    for (const ser of DATA.ke_donut.series as { col: string }[]) {
      expect(DONUT_HEXES).toContain(ser.col)
    }
  })
})

describe('the canvas status scheme (NV-06)', () => {
  it('gives every OECD status a node carries a bar token', () => {
    const seen = new Set<string>((DATA.aop as { s: string }[]).map((a) => a.s))
    expect(seen.size).toBeGreaterThan(0)
    for (const s of seen) {
      expect(STATUS_BAR[s], `node status ${s}`).toBeDefined()
      expect(BAR_HEXES).toContain(STATUS_BAR[s])
    }
  })

  it('colours a node and its bar segment alike', () => {
    // The census spells it "Not Specified" and the nodes "Not specified".
    // One map, both spellings, one colour.
    const bar = group('status').series.find((s) => s.name === 'Not Specified')!
    expect(STATUS_BAR['Not specified']).toBe(segColour(group('status'), bar))
  })
})

describe('the lifted set survives the recolour', () => {
  it('marks exactly the series the old colour comparison would have dimmed', () => {
    for (const g of GROUPS) {
      for (const ser of g.series) {
        expect(!isDoneSeries(ser), `${g.key}/${ser.name}`).toBe(liftedBefore(ser))
      }
    }
  })

  it('reads the flag from the series colour and not from the drawn fill', () => {
    // A status series is recoloured, so its drawn fill and its flag disagree
    // about the donut green. The flag is the one that decides.
    const endorsed = group('status').series.find((s) => s.name === 'WPHA/WNT Endorsed')!
    expect(segColour(group('status'), endorsed)).not.toBe(endorsed.col)
    expect(isDoneSeries(endorsed)).toBe(endorsed.col === DONUT.done)
  })
})
