/**
 * How one relationship's edge is drawn, as data.
 *
 * The channels are independent and each carries exactly one thing:
 *
 *  - the RATING sets colour and line width (High 7, Moderate 4.5, Low 3);
 *  - "indirect" (a non-adjacent relationship) sets a dash on the core stroke;
 *  - "stale" ADDS a second layer of perpendicular ticks and never touches the
 *    core.
 *
 * The old graph let stale override the dash and the colour, so an edge could
 * not be both indirect and stale, and the stale colour (#9aa0a6) was also the
 * "Not Specified" colour: two different meanings printed identically. Here the
 * two compose, and no grey is shared.
 *
 * Absence is off the width ramp. "No rating" is a hollow double line: a 4 px
 * outer stroke with a 2 px ground-coloured core, so it is not thinner than Low
 * and is visibly not a rung. "Not assessed" and "not rated by policy" are a
 * hairline. Their arrowheads are open; a rated edge's is filled.
 *
 * No layer uses opacity, because opacity lowers contrast without saying so.
 */
import { DASH, RATING, RATING_GROUND, type RatingStateId } from './tokens'

export interface StrokeLayer {
  role: 'core' | 'hollow' | 'ticks'
  stroke: string
  width: number
  dasharray?: string
  linecap: 'butt' | 'round'
}

export interface EdgeStrokes {
  layers: StrokeLayer[]
  markerKind: 'filled' | 'open'
  /** Colour for the arrowhead. */
  markerColour: string
}

export interface EdgeChannels {
  indirect?: boolean
  stale?: boolean
}

export function edgeStrokes(state: RatingStateId, channels: EdgeChannels = {}): EdgeStrokes {
  const t = RATING[state]
  const dash = channels.indirect ? DASH.indirect : undefined
  const layers: StrokeLayer[] = []
  const footprint = t.edgeWidth

  if (state === 'no_rating') {
    layers.push({ role: 'core', stroke: t.edge, width: t.edgeWidth, dasharray: dash, linecap: 'butt' })
    layers.push({ role: 'hollow', stroke: RATING_GROUND, width: DASH.hollowCore, dasharray: dash, linecap: 'butt' })
  } else {
    layers.push({ role: 'core', stroke: t.edge, width: t.edgeWidth, dasharray: dash, linecap: 'butt' })
  }
  if (channels.stale) {
    layers.push({
      role: 'ticks', stroke: t.edge, width: footprint + DASH.staleExtraWidth,
      dasharray: DASH.staleTicks, linecap: 'butt',
    })
  }
  return {
    layers,
    markerKind: t.order === null ? 'open' : 'filled',
    markerColour: t.edge,
  }
}

/**
 * A neutral sample for a legend entry that names one channel rather than one
 * rating ("indirect", "stale"). It uses the absence ink, not a ramp colour, so
 * the legend does not suggest that the channel carries a rating.
 */
export function channelSample(channel: 'indirect' | 'stale'): EdgeStrokes {
  const ink = RATING.no_rating.edge
  const core: StrokeLayer = {
    role: 'core', stroke: ink, width: 3,
    dasharray: channel === 'indirect' ? DASH.indirect : undefined, linecap: 'butt',
  }
  const layers: StrokeLayer[] = [core]
  if (channel === 'stale') {
    layers.push({
      role: 'ticks', stroke: ink, width: 3 + DASH.staleExtraWidth,
      dasharray: DASH.staleTicks, linecap: 'butt',
    })
  }
  return { layers, markerKind: 'filled', markerColour: ink }
}
