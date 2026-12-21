/**
 * The pathway diagram as an SVG document, built from the record alone.
 *
 * A pure function: no DOM, no clock, no network and no model. The same record
 * gives the same string, so the file can be tested, diffed and regenerated.
 * The cards sit at the grid cells the reader arranged (or the cells the
 * auto-flow gives them), at the fixed card size, and the edges are routed by
 * the same router the screen uses, so the figure and the page agree.
 *
 * Every figure carries a footer saying it is a Ponder draft, because it
 * circulates without the page it came from.
 */
import {
  GRID, LANE_GEOMETRY, gridCells, laneLayout, placeLabels, roundedPath, routeEdges,
  unplacedEvents, type Rect,
} from './lanes'
import { PATHWAY } from '../design/tokens'
import { type AopEvaluationRecord, type AopKeyEvent } from './types'

/** The wording of the backend's independence statement, shortened for a figure. */
export const PATHWAY_DISCLAIMER =
  'Draft produced with Ponder; a proposal for review, not an AOP-Wiki record or an OECD-endorsed AOP.'

const LABEL_W = 120
const TITLE_H = 44
const TITLE_LINE = 19
const FOOT_LINE = 16
const LEGEND_H = 34
const FOOTER_H = 46
const FONT = 'font-family="Helvetica, Arial, sans-serif"'
const CHARS_PER_LINE = 29

const esc = (s: string) => s
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** Up to two lines of a title, the second cut with an ellipsis when it overflows. */
function wrap(text: string): string[] {
  const lines: string[] = []
  let line = ''
  for (const word of text.split(/\s+/).filter(Boolean)) {
    if (line && `${line} ${word}`.length > CHARS_PER_LINE) { lines.push(line); line = word }
    else line = line ? `${line} ${word}` : word
  }
  if (line) lines.push(line)
  if (lines.length <= 2) return lines
  const second = lines[1].slice(0, CHARS_PER_LINE - 1).trimEnd()
  return [lines[0], `${second}…`]
}

/** Every line of a text, broken at spaces to at most `max` characters; a longer word is cut. */
function wrapAll(text: string, max: number): string[] {
  const lines: string[] = []
  let line = ''
  for (let word of text.split(/\s+/).filter(Boolean)) {
    while (word.length > max) {
      if (line) { lines.push(line); line = '' }
      lines.push(word.slice(0, max)); word = word.slice(max)
    }
    if (line && `${line} ${word}`.length > max) { lines.push(line); line = word }
    else line = line ? `${line} ${word}` : word
  }
  if (line) lines.push(line)
  return lines
}

interface Band { label: string; top: number; height: number; events: AopKeyEvent[]; headroom: number }

export function buildPathwaySvg(record: AopEvaluationRecord): string {
  const kes = record.key_events
  const cells = gridCells(kes)
  const columns = Math.max(1, ...kes.map((k) => cells[k.id].col + 1))
  const width = LABEL_W + columns * GRID.cellW + 16

  // Title and footer wrap by character count (about 8.5 and 5.5 px a character).
  const heading = `AOP ${record.aop_id}: ${record.title}`
  const titleLines = wrapAll(heading, Math.floor((width - 16) / 8.5))
  const titleH = TITLE_H + (titleLines.length - 1) * TITLE_LINE
  const provenance = `AOP ${record.aop_id}, version ${record.version}`
    + (record.snapshot_version ? `, AOP-Wiki snapshot ${record.snapshot_version}` : '')
  const footLines = [
    ...wrapAll(provenance, Math.floor((width - 16) / 5.5)),
    ...wrapAll(PATHWAY_DISCLAIMER, Math.floor((width - 16) / 5.5)),
  ]
  const footerH = FOOTER_H - 2 * FOOT_LINE + footLines.length * FOOT_LINE

  // The lanes, top to bottom, with the same heights the screen gives them.
  const bands: Band[] = []
  let y = titleH
  for (const lane of laneLayout(kes, record.ker_links)) {
    bands.push({
      label: lane.level, top: y, height: lane.minHeight, events: lane.events, headroom: lane.headroom,
    })
    y += lane.minHeight
  }
  const loose = unplacedEvents(kes)
  if (loose.length > 0) {
    const rows = Math.max(...loose.map((k) => cells[k.id].row)) + 1
    const height = LANE_GEOMETRY.baseHeadroom + rows * GRID.cellH + LANE_GEOMETRY.baseCorridor
    bands.push({
      label: 'No level', top: y, height, events: loose, headroom: LANE_GEOMETRY.baseHeadroom,
    })
    y += height
  }
  const lanesBottom = y
  const height = lanesBottom + LEGEND_H + footerH

  // Card rectangles, in the coordinates of the whole drawing.
  const rects: Record<string, Rect> = {}
  for (const band of bands) {
    for (const ke of band.events) {
      const left = LABEL_W + cells[ke.id].col * GRID.cellW + 12
      const top = band.top + band.headroom + cells[ke.id].row * GRID.cellH + 8
      rects[ke.id] = { left, top, right: left + GRID.cardW, bottom: top + GRID.cardH }
    }
  }

  const routes = routeEdges(
    rects,
    record.ker_links.map((l) => ({ id: l.ker_id, from: l.upstream_ke_id, to: l.downstream_ke_id })),
    { w: width, h: lanesBottom }, { gutter: LABEL_W + 12 },
  )
  const plateText = (id: string) => `KER ${id}`
  const plateW = (id: string) => Math.ceil(plateText(id).length * 6.3) + 12
  const plates = placeLabels(
    routes,
    record.ker_links.map((l) => ({ key: l.ker_id, routeId: l.ker_id, w: plateW(l.ker_id), h: 18 })),
    [...Object.values(rects), { left: 0, right: LABEL_W, top: 0, bottom: lanesBottom }],
    { w: width, h: lanesBottom },
  )
  const nonAdjacent = new Set(
    record.ker_links.filter((l) => l.adjacency === 'non-adjacent').map((l) => l.ker_id),
  )
  const colourOf = (id: string) => (nonAdjacent.has(id) ? PATHWAY.nonAdjacent : PATHWAY.adjacent)

  const out: string[] = []
  out.push('<?xml version="1.0" encoding="UTF-8"?>')
  out.push(
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" `
    + `viewBox="0 0 ${width} ${height}" role="img">`,
  )
  out.push(`<title>${esc(heading)}</title>`)
  out.push(`<desc>${esc(`Pathway of ${kes.length} key events by biological level. ${PATHWAY_DISCLAIMER}`)}</desc>`)
  out.push(`<defs>${[['adjacent', PATHWAY.adjacent], ['non-adjacent', PATHWAY.nonAdjacent]].map(
    ([id, fill]) => `<marker id="arrow-${id}" viewBox="0 0 10 10" refX="9" refY="5" `
      + `markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="10" orient="auto-start-reverse">`
      + `<path d="M 0 0 L 10 5 L 0 10 z" fill="${fill}"/></marker>`).join('')}</defs>`)
  out.push(`<rect width="${width}" height="${height}" fill="#ffffff"/>`)
  titleLines.forEach((line, i) => out.push(
    `<text x="8" y="${26 + i * TITLE_LINE}" ${FONT} font-size="15" font-weight="700" fill="#1f2328">${esc(line)}</text>`,
  ))

  // Lanes: a rule above each, and its label.
  for (const band of bands) {
    out.push(`<line x1="0" y1="${band.top}" x2="${width}" y2="${band.top}" stroke="#e4e5e0"/>`)
    out.push(
      `<text x="8" y="${band.top + band.headroom + 16}" ${FONT} font-size="13" `
      + `font-weight="700" fill="#3f464c">${esc(band.label)}</text>`,
    )
  }

  // Cards.
  for (const band of bands) {
    for (const ke of band.events) {
      const r = rects[ke.id]
      const lines = wrap(ke.short_name || ke.title)
      const sub = [ke.organ_term, ke.cell_term].filter(Boolean).join(' · ')
      out.push(`<g data-ke="${esc(ke.id)}">`)
      out.push(
        `<rect x="${r.left}" y="${r.top}" width="${GRID.cardW}" height="${GRID.cardH}" rx="8" `
        + 'fill="#ffffff" stroke="#d7d9d3"/>',
      )
      out.push(
        `<text x="${r.left + 9}" y="${r.top + 17}" ${FONT} font-size="11" font-weight="700" `
        + `fill="#3f464c">${esc(ke.role)}</text>`,
      )
      lines.forEach((line, i) => out.push(
        `<text x="${r.left + 9}" y="${r.top + 37 + i * 16}" ${FONT} font-size="12.5" `
        + `fill="#1f2328">${esc(line)}</text>`,
      ))
      if (sub) {
        out.push(
          `<text x="${r.left + 9}" y="${r.top + 77}" ${FONT} font-size="11" fill="#6b7178">`
          + `${esc(sub.length > 32 ? `${sub.slice(0, 31)}…` : sub)}</text>`,
        )
      }
      out.push(
        `<text x="${r.left + 9}" y="${r.top + 95}" ${FONT} font-size="10.5" fill="#6b7178">`
        + `${ke.origin === 'user' ? 'User-created KE' : esc(`AOP-Wiki KE ${ke.aopwiki_ke_id || ke.id}`)}`
        + '</text>',
      )
      out.push('</g>')
    }
  }

  // Edges, then their plates, so no line runs over a label.
  for (const route of routes) {
    const dash = nonAdjacent.has(route.id) ? ' stroke-dasharray="6 4"' : ''
    const marker = nonAdjacent.has(route.id) ? 'non-adjacent' : 'adjacent'
    out.push(
      `<path d="${roundedPath(route.points)}" data-ker="${esc(route.id)}" fill="none" `
      + `stroke="${colourOf(route.id)}" stroke-width="1.75"${dash} marker-end="url(#arrow-${marker})"/>`,
    )
  }
  for (const route of routes) {
    const at = plates[route.id]
    if (!at) continue
    const w = plateW(route.id)
    out.push(
      `<rect x="${at[0] - w / 2}" y="${at[1] - 9}" width="${w}" height="18" rx="4" `
      + `fill="#fcfcfb" stroke="${colourOf(route.id)}" stroke-width="0.75"/>`,
    )
    out.push(
      `<text x="${at[0]}" y="${at[1] + 4}" text-anchor="middle" ${FONT} font-size="11" `
      + `fill="#3f464c">${esc(plateText(route.id))}</text>`,
    )
  }

  // Legend and footer.
  const ly = lanesBottom + 20
  out.push(
    `<line x1="8" y1="${ly}" x2="42" y2="${ly}" stroke="${PATHWAY.adjacent}" stroke-width="1.75" `
    + 'marker-end="url(#arrow-adjacent)"/>',
  )
  out.push(`<text x="50" y="${ly + 4}" ${FONT} font-size="11.5" fill="#3f464c">Adjacent</text>`)
  out.push(
    `<line x1="130" y1="${ly}" x2="164" y2="${ly}" stroke="${PATHWAY.nonAdjacent}" stroke-width="1.75" `
    + 'stroke-dasharray="6 4" marker-end="url(#arrow-non-adjacent)"/>',
  )
  out.push(`<text x="172" y="${ly + 4}" ${FONT} font-size="11.5" fill="#3f464c">Non-adjacent</text>`)
  const fy = lanesBottom + LEGEND_H + 14
  footLines.forEach((line, i) => out.push(
    `<text x="8" y="${fy + i * FOOT_LINE}" ${FONT} font-size="10" fill="#555555">${esc(line)}</text>`,
  ))
  out.push('</svg>')
  return out.join('\n')
}
