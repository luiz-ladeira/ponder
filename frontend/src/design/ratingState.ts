/**
 * The one mapping from the words the backend sends to a rating state.
 *
 * "Not Specified" arrives meaning two different things and this is where they
 * are told apart. It can be a finding: the model looked and issued no rating
 * (`no_rating`). Or it can be the placeholder for a call that never happened
 * (`not_assessed`): the run failed, or the relationship was never run. Showing
 * the second as the first reports a gap in Ponder as a gap in the evidence.
 *
 * The `/graph` route currently sends only the word, not the abstention kind,
 * so the callers that cannot say fall to `no_rating`. That is the safer
 * reading: it still says "no rating", never "weak".
 *
 * An unknown word never lands on a rung. A rung is a claim about evidence; a
 * word nobody recognised supports none, so it is reported as no rating and
 * logged for someone to look at.
 */
import type { RatingStateId } from './tokens'

export type AbstentionKind = 'no_evidence' | 'model_abstained' | 'call_failed'

export function ratingState(
  value: string | null | undefined,
  abstention?: string | null,
  assessed?: boolean,
): RatingStateId {
  if (value === undefined || value === null || value === '') return 'not_assessed'
  switch (value) {
    case 'High': return 'high'
    case 'Moderate': return 'moderate'
    case 'Low': return 'low'
    case 'Not Specified':
      return abstention === 'call_failed' || assessed === false ? 'not_assessed' : 'no_rating'
    default:
      if (typeof console !== 'undefined') {
        console.warn(`ratingState: unrecognised rating word ${JSON.stringify(value)}; shown as no rating`)
      }
      return 'no_rating'
  }
}
