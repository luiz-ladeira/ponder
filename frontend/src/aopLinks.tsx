import axios from 'axios'
import { useEffect, useState } from 'react'
import { getActiveProject } from './session'
import { hashFor } from './useHashRoute'
import type { AopRow } from './components/AopAssessmentsPanel'

/**
 * Links from the KE and KER workspaces to an AOP workspace.
 *
 * These pages know an AOP by its AOP-Wiki number; `#/aop/<id>` takes the id of
 * an AOP evaluation. The AOPs list the user can open (GET /api/aops) holds both,
 * so an AOP is linked only when that list has a record with that number.
 */
let pending: { project: string; rows: Promise<AopRow[]> } | null = null

/** One GET /api/aops shared by everything asking while it is in flight (a key event lists many AOPs). */
export function fetchAopRows(): Promise<AopRow[]> {
  const project = getActiveProject()
  if (pending?.project === project) return pending.rows
  const rows = Promise.resolve(axios.get('/api/aops')).then((r) => (Array.isArray(r?.data) ? r.data : []))
  const mine = { project, rows }
  pending = mine
  const done = () => { if (pending === mine) pending = null }
  rows.then(done, done)
  return rows
}

export function useAopRows(enabled = true): AopRow[] {
  const [rows, setRows] = useState<AopRow[]>([])
  useEffect(() => {
    if (!enabled) return
    let live = true
    fetchAopRows()
      .then((r) => { if (live) setRows(r) })
      .catch(() => { /* no list: the AOPs stay plain text */ })
    return () => { live = false }
  }, [enabled])
  return rows
}

/** The record for an AOP-Wiki number: the active project's, else any; the latest version of those. */
export function aopRecordFor(rows: AopRow[], aopWikiId: string): AopRow | undefined {
  const same = rows.filter((r) => r.aop_id === String(aopWikiId))
  const active = getActiveProject()
  const mine = same.filter((r) => (r.project_ids ?? [r.project_id]).includes(active))
  return (mine.length ? mine : same).sort((a, b) => b.version - a.version)[0]
}

/** The project to ask about switching to when this record is not in the active one, else null. */
export function otherProject(row: AopRow): string | null {
  const held = row.project_ids ?? (row.project_id ? [row.project_id] : [])
  return held.length && !held.includes(getActiveProject()) ? held[0] : null
}

/**
 * A link click for an AOP in another project is handed to AopSwitch, which asks first.
 * AopSwitch registers itself here while mounted; with none registered the link just navigates.
 */
export interface AopSwitchAsk { id: string; project: string }
let askSwitch: ((ask: AopSwitchAsk) => void) | null = null
export function registerAopSwitch(fn: (ask: AopSwitchAsk) => void): () => void {
  askSwitch = fn
  return () => { if (askSwitch === fn) askSwitch = null }
}

/** "KER 5, KER 6", each a link to the latest assessment of that relationship where the list holds one. */
export function KerRefs({ kers }: { kers: string[] }) {
  const [rows, setRows] = useState<{ id: string; ker_id: string; version: number }[]>([])
  useEffect(() => {
    if (!kers.length) return
    let live = true
    Promise.resolve(axios.get('/api/evaluations'))
      .then((r) => { if (live) setRows(Array.isArray(r?.data) ? r.data : []) })
      .catch(() => { /* no list: the KERs stay plain text */ })
    return () => { live = false }
  }, [kers.length])
  return (
    <>
      {kers.map((k, i) => {
        const rec = rows.filter((r) => String(r.ker_id) === String(k)).sort((a, b) => b.version - a.version)[0]
        return (
          <span key={k}>
            {i > 0 && ', '}
            {rec ? <a href={hashFor('ker', [rec.id])} title="Open the KER workspace">KER {k}</a> : `KER ${k}`}
          </span>
        )
      })}
    </>
  )
}

/** "AOP 42, AOP 43", each a link to its AOP workspace where one can be opened. */
export function AopRefs({ aops }: { aops: string[] }) {
  const rows = useAopRows(aops.length > 0)
  return (
    <>
      {aops.map((a, i) => {
        const rec = aopRecordFor(rows, a)
        return (
          <span key={a}>
            {i > 0 && ', '}
            {rec ? <a href={hashFor('aop', [rec.id])} title="Open the AOP workspace" onClick={(e) => {
              const project = otherProject(rec)
              // A new tab (Ctrl or Shift click) opens the address, which asks for itself.
              if (!project || !askSwitch || e.ctrlKey || e.metaKey || e.shiftKey) return
              e.preventDefault()
              askSwitch({ id: rec.id, project })
            }}>AOP {a}</a> : `AOP ${a}`}
          </span>
        )
      })}
    </>
  )
}
