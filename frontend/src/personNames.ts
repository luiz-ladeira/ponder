/**
 * Names for user ids (database separation, rollout step 5).
 *
 * Records carry user ids; a name is shown only to members of the active
 * project, through GET /projects/{id}/people. An id the server does not
 * resolve (unknown, former member, erased, or no active project) reads as a
 * fixed label, never as the raw id.
 */
import { useEffect, useState } from 'react'
import axios from 'axios'
import { getActiveProject } from './session'

export const UNKNOWN_PERSON = 'a former or unknown member'

const cache = new Map<string, string | null>()

export function usePersonNames(ids: Array<string | null | undefined>): (id?: string | null) => string {
  const project = getActiveProject()
  const wanted = Array.from(new Set(ids.filter((i): i is string => !!i)))
  const key = wanted.join(',')
  const [, bump] = useState(0)
  useEffect(() => {
    const missing = wanted.filter((i) => !cache.has(`${project}|${i}`))
    if (!project || missing.length === 0) return
    let live = true
    axios.get(`/api/projects/${encodeURIComponent(project)}/people`, {
      params: { ids: missing }, paramsSerializer: { indexes: null },
    }).then((r) => {
      for (const p of r.data?.people ?? []) cache.set(`${project}|${p.id}`, p.name ?? null)
    }).catch(() => {
      for (const i of missing) cache.set(`${project}|${i}`, null)
    }).finally(() => { if (live) bump((n) => n + 1) })
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project, key])
  return (id) => (id && cache.get(`${project}|${id}`)) || UNKNOWN_PERSON
}
