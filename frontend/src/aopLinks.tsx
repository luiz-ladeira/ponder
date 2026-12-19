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
            {rec ? <a href={hashFor('aop', [rec.id])} title="Open the AOP workspace">AOP {a}</a> : `AOP ${a}`}
          </span>
        )
      })}
    </>
  )
}
