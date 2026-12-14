/**
 * UX-02 — whether this run may leave as an AOP-Wiki submission export.
 *
 * The defect: the panel told the reader, in so many words, that a partial
 * assessment cannot be exported that way until the outstanding papers are
 * retried or the run is accepted as complete. Neither export control acted on
 * it, neither handler refused it, and the file that came out said nothing
 * about being partial. The interface stated a rule that nothing enforced.
 *
 * `GET /evaluation/{id}/completeness` already answers the question, in
 * `may_export_aopwiki`, and nothing called it. So the flag is read from there
 * rather than recomputed from `completeness.partial` in the record: the
 * client and the server then disagree only if the server disagrees with
 * itself.
 *
 * What a failed check does: nothing. The control stays as it was and the
 * server decides when the request arrives. A read that did not complete is
 * not evidence that the run is partial, and refusing an export because a
 * status request timed out would be a worse failure than the one being
 * fixed. The server's own refusal is the authority; this is the courtesy of
 * saying so before the click.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'

export interface AopWikiExportGate {
  /** False only when the server said so. */
  allowed: boolean
  /** Why not, for the control's title and its visible note. */
  reason: string
  /** The check has not answered yet. */
  checking: boolean
}

export const PARTIAL_EXPORT_REASON =
  'This run is partial: more of the papers it was configured to read were left '
  + 'unread than the threshold allows. Retry the unread papers, or accept the run '
  + 'as complete, and this export becomes available.'

export function useAopWikiExportGate(evalId: string | null): AopWikiExportGate {
  const [gate, setGate] = useState<AopWikiExportGate>({
    allowed: true, reason: '', checking: true,
  })
  useEffect(() => {
    let live = true
    if (!evalId) { setGate({ allowed: true, reason: '', checking: false }); return }
    setGate((g) => ({ ...g, checking: true }))
    axios.get(`/api/evaluation/${evalId}/completeness`)
      .then((r) => {
        if (!live) return
        const may = r.data?.may_export_aopwiki
        setGate({
          allowed: may !== false,
          reason: may === false ? PARTIAL_EXPORT_REASON : '',
          checking: false,
        })
      })
      .catch(() => {
        if (!live) return
        setGate({ allowed: true, reason: '', checking: false })
      })
    return () => { live = false }
  }, [evalId])
  return gate
}
