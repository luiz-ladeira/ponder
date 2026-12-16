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
 * The reasons shown are the server's (`export_fitness.block_reasons`), not a
 * sentence written here. This file used to return one constant, "This run is
 * partial...", for every refusal; the refusals the server actually issues are
 * about human validation and unrated axes, for which retrying unread papers
 * is the wrong instruction.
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

/** One reason the server gave for refusing, split so each part can be placed. */
export interface GateReason {
  /** The server's lead sentence: what is missing. */
  headline: string
  /** The rest of the server's text (the safety-check caveat, the axes named). */
  detail: string
  /** What the reader can do about it. Empty when the reason is not one we know. */
  action: string
}

export interface AopWikiExportGate {
  /** False only when the server said so. */
  allowed: boolean
  /** Why not, as one string, for the control's title and its visible note. */
  reason: string
  /** The same, one entry per reason the server gave. */
  reasons: GateReason[]
  /** The check has not answered yet. */
  checking: boolean
}

/**
 * Used only when the server refuses without saying why. It deliberately makes
 * no claim about the cause: the previous constant asserted the run was partial
 * for every refusal, which is wrong for a run refused for want of validation
 * (retrying unread papers does not validate anything).
 */
export const UNSPECIFIED_REFUSAL =
  'The server will not produce this export for this assessment, and did not say why.'

const ACTION_VALIDATE =
  'Open the Evidence page and accept the statements you have read for each axis '
  + 'named, then press Re-evaluate topics. A person must validate at least one '
  + 'statement behind every rated axis.'
const ACTION_RATE =
  'Re-evaluate the topics so that at least one axis carries a rating.'

/**
 * Split one block reason from `export_fitness.block_reasons` and attach the
 * action that would clear it. The reasons are sentences, not codes, so this
 * recognises them by their opening words; one it does not recognise is shown
 * verbatim with no action rather than with a guessed one.
 */
export function explainBlockReason(text: string): GateReason {
  const t = (text || '').trim()
  const first = /^(.+?[.!?])(\s|$)/.exec(t)
  const headline = first ? first[1] : t
  const detail = first ? t.slice(first[0].length).trim() : ''
  if (/^No axis carries a rating/i.test(t)) {
    return { headline, detail, action: ACTION_RATE }
  }
  if (/validated by a person|human validation/i.test(t)) {
    return { headline, detail, action: ACTION_VALIDATE }
  }
  return { headline, detail, action: '' }
}

export function reasonsToString(reasons: GateReason[]): string {
  return reasons
    .map((r) => (r.action ? `${r.headline} ${r.action}` : r.headline))
    .join(' ')
}

export function useAopWikiExportGate(evalId: string | null): AopWikiExportGate {
  const [gate, setGate] = useState<AopWikiExportGate>({
    allowed: true, reason: '', reasons: [], checking: true,
  })
  useEffect(() => {
    let live = true
    if (!evalId) { setGate({ allowed: true, reason: '', reasons: [], checking: false }); return }
    setGate((g) => ({ ...g, checking: true }))
    axios.get(`/api/evaluation/${evalId}/completeness`)
      .then((r) => {
        if (!live) return
        const may = r.data?.may_export_aopwiki
        // The server's own words: `block_reasons` on the fitness object it
        // already returns with this flag.
        const raw: unknown = r.data?.export_fitness?.block_reasons
        let reasons: GateReason[] = Array.isArray(raw)
          ? raw.filter((x): x is string => typeof x === 'string' && x.trim() !== '')
              .map(explainBlockReason)
          : []
        if (may === false && reasons.length === 0) {
          reasons = [{ headline: UNSPECIFIED_REFUSAL, detail: '', action: '' }]
        }
        setGate({
          allowed: may !== false,
          reason: may === false ? reasonsToString(reasons) : '',
          reasons: may === false ? reasons : [],
          checking: false,
        })
      })
      .catch(() => {
        if (!live) return
        setGate({ allowed: true, reason: '', reasons: [], checking: false })
      })
    return () => { live = false }
  }, [evalId])
  return gate
}
