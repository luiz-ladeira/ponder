import { describe, expect, it } from 'vitest'
import { normaliseIndicators, normaliseMaintenance, normaliseUsage } from '../perfTypes'

const c = { entities: 1, versions: 2, added_30d: 0, reference: null }
const IND = {
  generated_at: null,
  assessments: { ker: c, ke: { ...c, incomplete: null }, aop: c, authored: null, reference_release: null },
  evidence: { banked: null, validated: null, unvalidated: null, unresolved: null, rejected: null, decided: null,
              rejection_pct: null, merge_queue: null, merge_oldest_at: null },
  methods: null,
  exports: null,
}
const USE = {
  generated_at: null, accounts: {}, signed_in: {}, ran: {}, voters_30d: null, votes_30d: {}, projects: {},
  metered_since: null, weekly_users: [],
}
const MAINT = { generated_at: null, backup: { last: null, count: 0, level: 'bad' }, database: null, snapshot: null, price_table: {} }
const without = (o: object, k: string) => Object.fromEntries(Object.entries(o).filter(([key]) => key !== k))

describe('normaliseIndicators', () => {
  it('accepts null fields without turning them into 0', () => {
    const r = normaliseIndicators(IND)
    expect(r?.exports).toBeNull()
    expect(r?.methods).toBeNull()
    expect(r?.evidence.banked).toBeNull()
    expect(r?.assessments.ker.reference).toBeNull()
  })
  it('keeps a null method count as null and a measured zero as zero', () => {
    const r = normaliseIndicators({ ...IND, methods: { total: 0, approved: 0, draft: null, rejected: 0, added_30d: 0 } })
    expect(r?.methods).toEqual({ total: 0, approved: 0, draft: null, rejected: 0, added_30d: 0 })
  })
  it.each([null, 'x', [], {}, without(IND, 'exports'), without(IND, 'methods'), { ...IND, evidence: null },
           { ...IND, assessments: without(IND.assessments, 'authored') }])('rejects a malformed answer', (raw) => {
    expect(normaliseIndicators(raw)).toBeNull()
  })
})

describe('normaliseUsage', () => {
  it('accepts null fields and an empty chart', () => {
    const r = normaliseUsage(USE)
    expect(r?.metered_since).toBeNull()
    expect(r?.accounts.approved).toBeNull()
    expect(r?.weekly_users).toEqual([])
  })
  it('drops chart rows that are not a week with a number', () => {
    expect(normaliseUsage({ ...USE, weekly_users: [{ week: '2026-12-07', users: 2 }, { week: 3 }, null] })?.weekly_users)
      .toEqual([{ week: '2026-12-07', users: 2 }])
  })
  it.each([null, {}, without(USE, 'metered_since'), { ...USE, weekly_users: null }, { ...USE, accounts: null }])('rejects a malformed answer', (raw) => {
    expect(normaliseUsage(raw)).toBeNull()
  })
})

describe('normaliseMaintenance', () => {
  it('accepts a missing backup, database and snapshot as null', () => {
    const r = normaliseMaintenance(MAINT)
    expect(r?.backup.last).toBeNull()
    expect(r?.database).toBeNull()
    expect(r?.price_table.as_of).toBeNull()
  })
  it('reads an unknown level as bad, never ok', () => {
    expect(normaliseMaintenance({ ...MAINT, backup: { last: null, count: 0, level: 'fine' } })?.backup.level).toBe('bad')
  })
  it('gives safe defaults when an older server sends no backup extras', () => {
    const b = normaliseMaintenance(MAINT)?.backup
    expect(b).toMatchObject({ retention_days: null, last_attempt: null, items: [], history: [] })
  })
  it('reads the extras, keeping a failed attempt failed', () => {
    const b = normaliseMaintenance({ ...MAINT, backup: { ...MAINT.backup, retention_days: 90,
      last_attempt: { at: 'x', ok: false, error: 'e', trigger: 'manual', actor: { id: 'u', name: null } },
      items: [{ name: 'b1', download_count: 'x' }, {}], history: [{ event: 'prune' }] } })?.backup
    expect(b?.last_attempt).toMatchObject({ ok: false, error: 'e', actor: { id: 'u', name: null } })
    expect(b?.items).toHaveLength(1)
    expect(b?.items[0].download_count).toBe(0)
    expect(b?.history[0].event).toBe('prune')
  })
  it.each([null, {}, without(MAINT, 'database'), { ...MAINT, backup: without(MAINT.backup, 'last') }, { ...MAINT, price_table: null }])('rejects a malformed answer', (raw) => {
    expect(normaliseMaintenance(raw)).toBeNull()
  })
})
