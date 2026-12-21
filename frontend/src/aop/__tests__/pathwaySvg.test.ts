/**
 * The scripted pathway figure: a pure function of the record, needing no DOM,
 * carrying the Ponder disclaimer.
 */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PATHWAY_DISCLAIMER, buildPathwaySvg } from '../pathwaySvg'
import { GRID } from '../lanes'
import { PATHWAY } from '../../design/tokens'
import fixtureRecord from '../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../types'

const record = () => JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord

describe('buildPathwaySvg', () => {
  afterEach(() => { vi.unstubAllGlobals() })

  it('runs without a DOM', () => {
    const rec = record()
    vi.stubGlobal('document', undefined)
    vi.stubGlobal('window', undefined)
    expect(buildPathwaySvg(rec).startsWith('<?xml')).toBe(true)
  })

  it('is deterministic: the same record gives the same string', () => {
    expect(buildPathwaySvg(record())).toBe(buildPathwaySvg(record()))
  })

  it('carries the Ponder disclaimer, in the footer and the description', () => {
    const svg = buildPathwaySvg(record())
    expect(PATHWAY_DISCLAIMER).toMatch(/Ponder/)
    expect(PATHWAY_DISCLAIMER).toMatch(/not an AOP-Wiki record/)
    expect(svg.match(new RegExp(PATHWAY_DISCLAIMER.replace(/[.*+?^${}()|[\]\\;]/g, '\\$&'), 'g'))!.length)
      .toBeGreaterThanOrEqual(2)
    const footer = svg.lastIndexOf(PATHWAY_DISCLAIMER)
    expect(footer).toBeGreaterThan(svg.indexOf('<g data-ke='))
  })

  it('declares its size, so it can be rasterised', () => {
    const svg = buildPathwaySvg(record())
    expect(svg).toMatch(/<svg [^>]*\swidth="\d+"[^>]*\sheight="\d+"/)
    expect(svg).toContain('xmlns="http://www.w3.org/2000/svg"')
  })

  it('names every lane that holds a key event, and the band for those with none', () => {
    const svg = buildPathwaySvg(record())
    for (const level of ['Molecular', 'Organelle', 'Cellular', 'Tissue', 'Individual', 'No level']) {
      expect(svg).toContain(`>${level}</text>`)
    }
    expect(svg).not.toContain('>Organ System</text>')
  })

  it('draws one card per key event at the fixed card size', () => {
    const rec = record()
    const svg = buildPathwaySvg(rec)
    expect(svg.match(/<g data-ke=/g)!.length).toBe(rec.key_events.length)
    const sized = svg.match(new RegExp(`width="${GRID.cardW}" height="${GRID.cardH}"`, 'g'))!
    expect(sized.length).toBe(rec.key_events.length)
  })

  it('moves a card when its grid cell moves', () => {
    const base = record()
    const moved = record()
    const ke = moved.key_events.find((k) => k.id === 'ke-889')!
    ke.grid_col = 3
    ke.grid_row = 1
    expect(buildPathwaySvg(moved)).not.toBe(buildPathwaySvg(base))
    const rect = (svg: string) => new RegExp(
      '<g data-ke="ke-889">\\n<rect x="(\\d+)" y="(\\d+)"').exec(svg)!.slice(1).map(Number)
    const [x0, y0] = rect(buildPathwaySvg(base))
    const [x1, y1] = rect(buildPathwaySvg(moved))
    expect(x1 - x0).toBe(3 * GRID.cellW)
    expect(y1 - y0).toBeGreaterThan(0)
  })

  it('draws adjacent edges in one colour and non-adjacent edges grey and dashed', () => {
    const rec = record()
    const svg = buildPathwaySvg(rec)
    const edges = svg.match(/<path d="[^"]*" data-ker="[^"]+"[^>]*\/>/g)!
    expect(edges.length).toBe(rec.ker_links.length)
    for (const e of edges) {
      const nonAdjacent = rec.ker_links.find((l) => e.includes(`data-ker="${l.ker_id}"`))!
        .adjacency === 'non-adjacent'
      expect(e.includes(`stroke="${nonAdjacent ? PATHWAY.nonAdjacent : PATHWAY.adjacent}"`)).toBe(true)
      expect(e.includes('stroke-dasharray')).toBe(nonAdjacent)
    }
    expect(svg).not.toMatch(/Heavier line/)
  })

  it('has a legend for the two edge kinds', () => {
    const svg = buildPathwaySvg(record())
    expect(svg).toContain('>Adjacent</text>')
    expect(svg).toContain('>Non-adjacent</text>')
  })

  it('wraps a very long title inside the canvas and grows the canvas to hold it', () => {
    const short = buildPathwaySvg(record())
    const rec = record()
    rec.title = Array.from({ length: 40 }, (_, i) => `longword${i}`).join(' ') + ' ' + 'x'.repeat(300)
    const svg = buildPathwaySvg(rec)
    const size = (s: string) => ({
      w: Number(/<svg [^>]*width="(\d+)"/.exec(s)![1]), h: Number(/<svg [^>]*height="(\d+)"/.exec(s)![1]),
    })
    expect(size(svg).w).toBe(size(short).w)
    expect(size(svg).h).toBeGreaterThan(size(short).h)
    const lines = [...svg.matchAll(/<text x="8" y="(\d+)"[^>]*font-size="15"[^>]*>([^<]*)<\/text>/g)]
    expect(lines.length).toBeGreaterThan(3)
    // 15px bold is about 8.5px a character, so every line fits the canvas.
    for (const [, , text] of lines) expect(text.length * 8.5).toBeLessThanOrEqual(size(svg).w - 16)
    expect(lines.map((l) => l[2]).join('').replace(/\s/g, '')).toContain('x'.repeat(300))
  })

  it('escapes the text it writes', () => {
    const rec = record()
    rec.title = 'A & B <script>'
    const svg = buildPathwaySvg(rec)
    expect(svg).toContain('A &amp; B &lt;script&gt;')
    expect(svg).not.toContain('<script>')
  })

  it('draws an AOP with no key events without failing', () => {
    const rec = record()
    rec.key_events = []
    rec.ker_links = []
    const svg = buildPathwaySvg(rec)
    expect(svg).toContain(PATHWAY_DISCLAIMER)
  })

  it('says User-created KE for a key event authored here', () => {
    const rec = record()
    rec.key_events[1].origin = 'user'
    expect(buildPathwaySvg(rec)).toContain('User-created KE')
  })
})
