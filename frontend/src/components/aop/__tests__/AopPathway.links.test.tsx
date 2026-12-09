/**
 * The AOP-Wiki hyperlinks on the pathway screen.
 *
 * The owner's report was "in the KE cards, AOP-Wiki hyperlink is not
 * working". There was no hyperlink: the cards carried no href at all. These
 * tests pin the three cases — an AOP-Wiki key event links to its event page,
 * an AOP-Wiki relationship links to its relationship page, and something
 * authored here renders no anchor and says why instead of a dead link.
 */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(() => new Promise(() => undefined)),
    post: vi.fn(),
    put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import AopPathway from '../AopPathway'
import fixtureRecord from '../../../fixtures/shape/aop_evaluation_record.json'
import { type AopEvaluationRecord } from '../../../aop/types'

const put = axios.put as unknown as ReturnType<typeof vi.fn>

function record(): AopEvaluationRecord {
  return JSON.parse(JSON.stringify(fixtureRecord)) as AopEvaluationRecord
}

function renderPathway(rec: AopEvaluationRecord) {
  render(
    <AopPathway
      record={rec}
      onRecordChange={() => undefined}
      onOpenKer={() => undefined}
      onEvaluateKer={() => undefined}
      canAssess
    />,
  )
}

beforeEach(() => { put.mockReset(); put.mockResolvedValue({ data: record() }) })

describe('an AOP read from AOP-Wiki', () => {
  it('links a key event card to its AOP-Wiki event page', () => {
    renderPathway(record())
    const card = screen.getByTestId('ke-ke-888')
    const link = within(card).getByRole('link')
    expect(link.getAttribute('href')).toBe('https://aopwiki.org/events/888')
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')).toBe('noreferrer')
  })

  it('links a relationship row to its AOP-Wiki relationship page', () => {
    renderPathway(record())
    const row = screen.getByTestId('ker-row-1693')
    const link = within(row).getByRole('link')
    expect(link.getAttribute('href')).toBe('https://aopwiki.org/relationships/1693')
  })

  it('uses the AOP-Wiki key event id, not the id the record uses internally', () => {
    const rec = record()
    // The backend may key an event by something other than the wiki number;
    // the link follows aopwiki_ke_id when it is there.
    rec.key_events[0].aopwiki_ke_id = '1234'
    renderPathway(rec)
    expect(within(screen.getByTestId('ke-ke-888')).getByRole('link').getAttribute('href'))
      .toBe('https://aopwiki.org/events/1234')
  })
})

describe('something authored here', () => {
  it('renders no anchor at all on a user-authored key event', () => {
    const rec = record()
    rec.key_events[3].origin = 'user'
    rec.key_events[3].aopwiki_ke_id = null
    renderPathway(rec)
    const card = screen.getByTestId('ke-ke-889')
    expect(within(card).queryByRole('link')).toBeNull()
  })

  it('says why there is no link rather than leaving the absence unexplained', () => {
    const rec = record()
    rec.key_events[3].origin = 'user'
    rec.key_events[3].aopwiki_ke_id = null
    renderPathway(rec)
    const card = screen.getByTestId('ke-ke-889')
    const absent = within(card).getByTestId('wiki-link-absent-key_event')
    expect(absent.textContent).toMatch(/no AOP-Wiki page/i)
    expect(absent.getAttribute('title')).toMatch(/authored here/i)
  })

  it('renders no anchor on a relationship drawn here', () => {
    const rec = record()
    const link = rec.ker_links.find((l) => l.ker_id === '1693')!
    link.origin = 'user'
    renderPathway(rec)
    const row = screen.getByTestId('ker-row-1693')
    expect(within(row).queryByRole('link')).toBeNull()
    expect(within(row).getByTestId('wiki-link-absent-relationship')).toBeTruthy()
  })

  it('refuses a link for an identifier AOP-Wiki never issued', () => {
    const rec = record()
    const link = rec.ker_links.find((l) => l.ker_id === '1693')!
    link.ker_id = 'user:ke-888__ke-896b'
    renderPathway(rec)
    const row = screen.getByTestId('ker-row-user:ke-888__ke-896b')
    expect(within(row).queryByRole('link')).toBeNull()
  })
})

describe('the lanes have room for the relationships', () => {
  it('gives each lane the height its own traffic needs', () => {
    renderPathway(record())
    const heights = ['Molecular', 'Organelle', 'Cellular', 'Tissue', 'Individual']
      .map((l) => Number(screen.getByTestId(`lane-${l}`).getAttribute('data-lane-min-height')))
    // Every lane taller than the 52px they all used to get...
    for (const h of heights) expect(h).toBeGreaterThan(52)
    // ...and the busiest one is the tallest.
    expect(Math.max(...heights)).toBe(heights[2])
  })

  it('says in the lane label how many relationships cross below it', () => {
    renderPathway(record())
    expect(screen.getByTestId('lane-Cellular').textContent)
      .toMatch(/4 relationships cross below/)
    expect(screen.getByTestId('lane-Individual').textContent)
      .not.toMatch(/cross(es)? below/)
  })

  it('declares no fixed width wider than a 1280px viewport', () => {
    // jsdom has no layout, so this is what can honestly be checked here: the
    // lanes wrap their cards and nothing inside them is pinned wider than the
    // space a 1280px window leaves.
    renderPathway(record())
    const lane = screen.getByTestId('lane-Cellular')
    for (const el of [lane, ...Array.from(lane.querySelectorAll('*'))]) {
      const s = (el as HTMLElement).style
      for (const prop of [s.width, s.minWidth] as string[]) {
        const px = /^(\d+(?:\.\d+)?)px$/.exec(prop || '')
        if (px) expect(Number(px[1])).toBeLessThanOrEqual(1280 - 108)
      }
    }
  })
})
