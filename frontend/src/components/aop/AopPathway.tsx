/**
 * Screen 2 — the pathway stratified by biological level.
 *
 * The ladder from schema/aop-wiki.xsd is the vertical axis: one lane per
 * level, in the schema's own order, and a key event sits in the lane of its
 * level. Relationships are drawn as edges between the lanes, which is the
 * whole reason for the layout — a relationship that crosses levels is a
 * different kind of claim from one inside a level, and in a flat chain that
 * distinction is invisible.
 *
 * Three things here are correctness, not presentation:
 *
 *  - Provenance. Every level carries where it came from. An inferred level is
 *    marked as inferred and never dressed as an AOP-Wiki lookup.
 *  - A placement is the reader's. Dragging a key event sets `level_origin` to
 *    'user' and persists it through PUT /aop/{id}/levels; nothing replaces it
 *    silently, and if the server refuses, the card goes back where it was
 *    rather than sitting there looking saved.
 *  - The drag is not the only way. Every move is also available from the
 *    keyboard (arrow keys on the focused card) and from a labelled select,
 *    and each move is announced — WCAG 2.2 AA, and the only usable path for
 *    anyone moving a key event ten lanes.
 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { apiError } from '../../session'
import { putLevels } from '../../aop/api'
import {
  BIOLOGICAL_LEVELS, type AopEvaluationRecord, type AopKerLink, type AopKeyEvent,
  type BiologicalLevel,
} from '../../aop/types'
import {
  LANE_GEOMETRY, isPinned, kerGeometry, laneLayout, levelsPayload, placementAnnouncement,
  stepLevel, unplacedEvents, type LaneLayout,
} from '../../aop/lanes'
import { aopWikiKerUrl, aopWikiKeUrl } from '../../links'
import {
  ConfidencePill, LevelOriginMark, OriginMark, StatusPill, WikiLink, srOnly,
} from './pills'

const LANE_LABEL_WIDTH = 108
/** The AOP-Wiki key event id of a key event, or '' when it has none. */
const wikiKeId = (ke: AopKeyEvent) => ke.aopwiki_ke_id || ke.id

interface Props {
  record: AopEvaluationRecord
  /** The record the server returned after a placement was persisted. */
  onRecordChange: (record: AopEvaluationRecord) => void
  /** Open one relationship in the unmodified KER evaluation panel. */
  onOpenKer: (kerId: string) => void
  /** Run the KER engine for one relationship. */
  onEvaluateKer: (kerId: string) => void
  canAssess: boolean
}

export default function AopPathway({
  record, onRecordChange, onOpenKer, onEvaluateKer, canAssess,
}: Props) {
  // The placement on screen. Seeded from the record and replaced by whatever
  // the server returns, so the two cannot drift apart.
  const [kes, setKes] = useState<AopKeyEvent[]>(record.key_events)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [announcement, setAnnouncement] = useState('')
  const [draggingId, setDraggingId] = useState<string | null>(null)
  const [dragOver, setDragOver] = useState<BiologicalLevel | null>(null)

  useEffect(() => { setKes(record.key_events) }, [record.key_events])

  /**
   * Move one key event to another lane and persist it.
   *
   * Optimistic on screen, authoritative from the server: the placement is
   * shown at once so the drag feels like a drag, then PUT returns the record
   * and that record is what the workspace keeps. A refusal puts the previous
   * placement back and says why in the server's words.
   */
  const place = useCallback(async (keId: string, level: BiologicalLevel) => {
    const before = kes
    const target = before.find((k) => k.id === keId)
    if (!target || isPinned(target) || target.level === level) return
    const next = before.map((ke) => (
      ke.id === keId ? { ...ke, level, level_origin: 'user' as const } : ke
    ))
    setKes(next)
    setError(null)
    const moved = next.find((k) => k.id === keId)!
    setAnnouncement(placementAnnouncement(moved))
    setSaving(true)
    try {
      const updated = await putLevels(record.id, levelsPayload(next).placements)
      onRecordChange(updated)
    } catch (e) {
      setKes(before)
      setError(apiError(e, 'The placement could not be saved.'))
      setAnnouncement(`${moved.short_name || moved.title} was not moved: the placement was refused.`)
    } finally {
      setSaving(false)
    }
  }, [kes, record.id, onRecordChange])

  const moveByKeyboard = (ke: AopKeyEvent, direction: 'up' | 'down') => {
    const level = stepLevel(ke.level, direction)
    if (!level) {
      setAnnouncement(
        direction === 'up'
          ? `${ke.short_name || ke.title} is already on the first level, Molecular.`
          : `${ke.short_name || ke.title} is already on the last level, Biosphere.`,
      )
      return
    }
    void place(ke.id, level)
  }

  // While a card is being dragged every lane is a target, including the empty
  // ones: a key event must be able to move INTO a level nothing occupies yet.
  //
  // The layout is computed from the relationships as well as the placement,
  // so a lane is as tall as what passes through it rather than a fixed strip:
  // see LANE_GEOMETRY in aop/lanes.ts for what each band is for.
  const lanes = laneLayout(kes, record.ker_links, { collapseEmpty: !draggingId })
  const unplaced = unplacedEvents(kes)

  // ---- edge geometry -------------------------------------------------------
  // The edges are measured from the laid-out cards rather than computed from a
  // grid, because lane heights depend on how many cards and how long the
  // titles are. Measurement is cheap and re-run whenever the layout can move.
  const containerRef = useRef<HTMLDivElement>(null)
  const cardRefs = useRef<Map<string, HTMLDivElement>>(new Map())
  const [box, setBox] = useState<{ w: number; h: number; pts: Record<string, Pt> }>(
    { w: 0, h: 0, pts: {} },
  )

  const measure = useCallback(() => {
    const host = containerRef.current
    if (!host) return
    const base = host.getBoundingClientRect()
    const pts: Record<string, Pt> = {}
    cardRefs.current.forEach((el, id) => {
      const r = el.getBoundingClientRect()
      pts[id] = {
        cx: r.left - base.left + r.width / 2,
        left: r.left - base.left,
        right: r.right - base.left,
        top: r.top - base.top,
        bottom: r.bottom - base.top,
        cy: r.top - base.top + r.height / 2,
      }
    })
    setBox({ w: base.width, h: base.height, pts })
  }, [])

  useLayoutEffect(() => { measure() }, [measure, kes, lanes.length, draggingId])
  useEffect(() => {
    if (typeof ResizeObserver === 'undefined') return
    const host = containerRef.current
    if (!host) return
    const ro = new ResizeObserver(() => measure())
    ro.observe(host)
    return () => ro.disconnect()
  }, [measure])

  const setCardRef = (id: string) => (el: HTMLDivElement | null) => {
    if (el) cardRefs.current.set(id, el)
    else cardRefs.current.delete(id)
  }

  return (
    <div style={{ padding: '1.25rem 1.5rem 2rem' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginBottom: 4 }}>
        <h2 style={{ fontSize: '1.15rem', margin: 0 }}>Pathway and biological levels</h2>
        {saving && <span style={{ fontSize: 12, color: '#6b7178' }}>saving placement…</span>}
      </div>
      <p style={{ fontSize: 12.5, color: '#6b7178', lineHeight: 1.65, maxWidth: 760, marginBottom: 14 }}>
        One lane per level of biological organisation, in the order the AOP-Wiki schema defines.
        Drag a key event to another lane to correct its level, or move the focused card with the
        arrow keys. Your placement is recorded as yours and travels into the reports and exports.
        The molecular initiating event and the adverse outcome are anchored to their levels: those
        two are what the pathway is defined between.
      </p>

      {error && (
        <div role="alert" style={{
          marginBottom: 12, padding: '8px 12px', background: '#f3d0c3',
          border: '1px solid #e8b89a', borderRadius: 8, color: '#8d3621', fontSize: 12.5,
        }}>{error}</div>
      )}

      <div style={srOnly} role="status" aria-live="polite">{announcement}</div>

      {/* ---- the lanes ---- */}
      <div ref={containerRef} style={{ position: 'relative', marginBottom: 20 }}>
        <svg
          width={box.w} height={box.h} aria-hidden="true"
          style={{ position: 'absolute', inset: 0, pointerEvents: 'none', overflow: 'visible' }}
        >
          {record.ker_links.map((link, i) => (
            <KerEdge
              key={link.ker_id}
              link={link}
              kes={kes}
              pts={box.pts}
              width={box.w}
              rank={i}
              total={record.ker_links.length}
            />
          ))}
        </svg>

        {lanes.map((lane) => (
          <Lane
            key={lane.level}
            level={lane.level}
            index={lane.index}
            events={lane.events}
            metrics={lane}
            dragOver={dragOver === lane.level}
            dragging={!!draggingId}
            onDragOver={(e) => { e.preventDefault(); setDragOver(lane.level) }}
            onDragLeave={() => setDragOver((l) => (l === lane.level ? null : l))}
            onDrop={(e) => {
              e.preventDefault()
              setDragOver(null)
              const id = draggingId || e.dataTransfer?.getData('text/plain') || ''
              setDraggingId(null)
              if (id) void place(id, lane.level)
            }}
          >
            {lane.events.map((ke) => (
              <KeCard
                key={ke.id}
                ke={ke}
                cardRef={setCardRef(ke.id)}
                dragging={draggingId === ke.id}
                onDragStart={(e) => {
                  setDraggingId(ke.id)
                  e.dataTransfer?.setData('text/plain', ke.id)
                  if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move'
                }}
                onDragEnd={() => { setDraggingId(null); setDragOver(null) }}
                onKeyMove={(d) => moveByKeyboard(ke, d)}
                onSelectLevel={(level) => void place(ke.id, level)}
              />
            ))}
          </Lane>
        ))}

        {unplaced.length > 0 && (
          <Lane
            level={null}
            index={-1}
            events={unplaced}
            metrics={null}
            dragOver={false}
            dragging={!!draggingId}
            onDragOver={(e) => e.preventDefault()}
            onDragLeave={() => undefined}
            onDrop={(e) => e.preventDefault()}
          >
            {unplaced.map((ke) => (
              <KeCard
                key={ke.id}
                ke={ke}
                cardRef={setCardRef(ke.id)}
                dragging={draggingId === ke.id}
                onDragStart={(e) => {
                  setDraggingId(ke.id)
                  e.dataTransfer?.setData('text/plain', ke.id)
                }}
                onDragEnd={() => { setDraggingId(null); setDragOver(null) }}
                onKeyMove={(d) => moveByKeyboard(ke, d)}
                onSelectLevel={(level) => void place(ke.id, level)}
              />
            ))}
          </Lane>
        )}
      </div>

      {/* ---- the relationships, as text ----
          The diagram above is a diagram: it cannot be tabbed through and a
          screen reader gets nothing from it, which is why it is aria-hidden.
          This list is the same information in a form that can be read and
          operated, and it is where a relationship is opened or run. */}
      <h3 style={{ fontSize: 14, margin: '0 0 8px' }}>
        Key event relationships ({record.ker_links.length})
      </h3>
      <table style={{ borderCollapse: 'collapse', width: '100%', maxWidth: 1000 }}>
        <caption style={srOnly}>
          Every key event relationship in this AOP, with the levels it spans and its assessment status
        </caption>
        <thead>
          <tr>
            {['Relationship', 'Levels spanned', 'Status', 'Ratings', ''].map((h, i) => (
              <th key={h || i} scope="col" style={{
                textAlign: 'left', fontSize: 11, color: '#6b7178', fontWeight: 600,
                borderBottom: '1px solid #e4e5e0', padding: '4px 8px',
              }}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {record.ker_links.map((link) => (
            <KerRow
              key={link.ker_id}
              link={link}
              kes={kes}
              canAssess={canAssess}
              onOpen={() => onOpenKer(link.ker_id)}
              onEvaluate={() => onEvaluateKer(link.ker_id)}
            />
          ))}
        </tbody>
      </table>
    </div>
  )
}

interface Pt { cx: number; cy: number; left: number; right: number; top: number; bottom: number }

/**
 * One lane: the level, and the key events on it. A drop target.
 *
 * The height is not a constant. `metrics` carries the room this lane's own
 * traffic needs — headroom above the cards for a relationship that arcs
 * inside the level, and a corridor below them for the relationships crossing
 * out of it — so an edge that skips three lanes has somewhere to be drawn and
 * its label is not laid over a card. `metrics` is null for the band of key
 * events that are on no level: nothing is routed through it.
 */
function Lane({
  level, index, events, metrics, children, dragOver, dragging,
  onDragOver, onDragLeave, onDrop,
}: {
  level: BiologicalLevel | null
  index: number
  events: AopKeyEvent[]
  metrics: LaneLayout | null
  children: React.ReactNode
  dragOver: boolean
  dragging: boolean
  onDragOver: (e: React.DragEvent) => void
  onDragLeave: () => void
  onDrop: (e: React.DragEvent) => void
}) {
  const empty = events.length === 0
  const headroom = metrics?.headroom ?? LANE_GEOMETRY.baseHeadroom
  const corridor = metrics?.corridor ?? LANE_GEOMETRY.baseCorridor
  const minHeight = metrics?.minHeight
    ?? (empty ? LANE_GEOMETRY.emptyLaneHeight : LANE_GEOMETRY.cardRowHeight)
  return (
    <div
      data-testid={level ? `lane-${level}` : 'lane-unplaced'}
      data-level={level ?? ''}
      data-lane-min-height={minHeight}
      data-lane-corridor={corridor}
      data-lane-crossing={metrics?.crossingBelow ?? 0}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
      style={{
        display: 'flex', alignItems: 'stretch', gap: 10,
        borderTop: '1px solid #e4e5e0',
        background: dragOver ? '#eef3ea' : 'transparent',
        outline: dragOver ? '2px dashed #8cba6e' : 'none',
        minHeight, maxWidth: '100%', boxSizing: 'border-box',
      }}
    >
      <div style={{
        width: LANE_LABEL_WIDTH, flexShrink: 0, padding: `${headroom + 4}px 8px 8px`,
        fontSize: 11.5, color: level ? '#3f464c' : '#7d6212', fontWeight: 600,
        borderRight: '1px solid #f0f1ee', lineHeight: 1.3,
      }}>
        {level ?? 'No level'}
        {index >= 0 && (
          <span style={{ display: 'block', fontSize: 10, color: '#9aa0a6', fontWeight: 400 }}>
            level {index + 1} of {BIOLOGICAL_LEVELS.length}
          </span>
        )}
        {level === null && (
          <span style={{ display: 'block', fontSize: 10, color: '#7d6212', fontWeight: 400 }}>
            not on the ladder
          </span>
        )}
        {!!metrics && metrics.crossingBelow > 0 && (
          <span style={{ display: 'block', fontSize: 10, color: '#9aa0a6', fontWeight: 400 }}>
            {metrics.crossingBelow} relationship{metrics.crossingBelow === 1 ? '' : 's'} cross
            {metrics.crossingBelow === 1 ? 'es' : ''} below
          </span>
        )}
      </div>
      {/* The cards sit at the top of the lane so the corridor beneath them
          stays clear for the edges routed through it. */}
      <div style={{
        flex: 1, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-start',
        padding: `${headroom}px 4px ${corridor}px`, minWidth: 0, boxSizing: 'border-box',
      }}>
        {empty && dragging && (
          <span style={{ fontSize: 11, color: '#6b7178' }}>drop here to place on {level}</span>
        )}
        {children}
      </div>
    </div>
  )
}

/** One key event. Draggable unless it is the MIE or the AO. */
function KeCard({
  ke, cardRef, dragging, onDragStart, onDragEnd, onKeyMove, onSelectLevel,
}: {
  ke: AopKeyEvent
  cardRef: (el: HTMLDivElement | null) => void
  dragging: boolean
  onDragStart: (e: React.DragEvent) => void
  onDragEnd: () => void
  onKeyMove: (direction: 'up' | 'down') => void
  onSelectLevel: (level: BiologicalLevel) => void
}) {
  const pinned = isPinned(ke)
  const label = ke.short_name || ke.title
  const roleColour = ke.role === 'MIE' ? '#2d4a66' : ke.role === 'AO' ? '#8d3621' : '#3f464c'
  return (
    <div
      ref={cardRef}
      data-testid={`ke-${ke.id}`}
      draggable={!pinned}
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      tabIndex={pinned ? -1 : 0}
      aria-roledescription={pinned ? undefined : 'movable key event'}
      aria-label={pinned
        ? `${ke.role} ${label}, anchored to ${ke.level}`
        : `${ke.role} ${label}, on ${ke.level ?? 'no level'}. Press the up or down arrow to move it `
          + 'to the adjacent level, or choose a level from the menu on this card.'}
      onKeyDown={(e) => {
        if (pinned) return
        if (e.key === 'ArrowUp') { e.preventDefault(); onKeyMove('up') }
        if (e.key === 'ArrowDown') { e.preventDefault(); onKeyMove('down') }
      }}
      style={{
        position: 'relative', zIndex: 2,
        borderStyle: 'solid',
        borderWidth: '1px 1px 1px 3px',
        borderTopColor: dragging ? '#8cba6e' : '#d7d9d3',
        borderRightColor: dragging ? '#8cba6e' : '#d7d9d3',
        borderBottomColor: dragging ? '#8cba6e' : '#d7d9d3',
        borderLeftColor: roleColour,
        borderRadius: 8, background: 'white', padding: '7px 10px', maxWidth: 300,
        cursor: pinned ? 'default' : 'grab', opacity: dragging ? 0.5 : 1,
        boxShadow: '0 1px 2px rgba(0,0,0,0.04)',
      }}
    >
      <div style={{
        display: 'flex', alignItems: 'center', gap: 6, marginBottom: 3, flexWrap: 'wrap',
      }}>
        <span style={{ fontSize: 10, fontWeight: 700, color: roleColour, letterSpacing: '0.04em' }}>
          {ke.role}
        </span>
        <OriginMark origin={ke.origin} />
        <LevelOriginMark origin={ke.level_origin} level={ke.level} />
        {pinned && (
          <span title="Anchored: the pathway is defined between its initiating event and its outcome"
            style={{ fontSize: 10.5, color: '#6b7178' }}>
            <span aria-hidden="true">⚓</span> anchored
          </span>
        )}
      </div>
      <div style={{ fontSize: 12.5, color: '#1f2328', lineHeight: 1.35 }} title={ke.title}>
        {label}
      </div>
      {(ke.organ_term || ke.cell_term) && (
        <div style={{ fontSize: 10.5, color: '#6b7178', marginTop: 2 }}>
          {[ke.organ_term, ke.cell_term].filter(Boolean).join(' · ')}
        </div>
      )}
      {/* The key event's own AOP-Wiki page, or the statement that it has none.
          A key event authored here renders no anchor at all: a link to a page
          that does not exist looks checkable and is not. */}
      <div style={{ marginTop: 3 }}>
        <WikiLink
          href={aopWikiKeUrl(wikiKeId(ke), ke.origin)}
          label={`AOP-Wiki KE ${wikiKeId(ke)}`}
          kind="key_event"
        />
      </div>
      {!pinned && (
        <label style={{ display: 'block', marginTop: 5 }}>
          <span style={srOnly}>Biological level for {label}</span>
          <select
            value={ke.level ?? ''}
            onChange={(e) => {
              const v = e.target.value
              if (v) onSelectLevel(v as BiologicalLevel)
            }}
            style={{
              fontSize: 10.5, padding: '1px 4px', borderRadius: 5,
              border: '1px solid #e4e5e0', color: '#4b5157', background: '#fcfcfb',
              maxWidth: '100%',
            }}
          >
            {!ke.level && <option value="">move to a level…</option>}
            {BIOLOGICAL_LEVELS.map((l) => <option key={l} value={l}>{l}</option>)}
          </select>
        </label>
      )}
    </div>
  )
}

/** A point on a cubic bezier, used to put a label on its own curve. */
function bezierAt(
  t: number, p0: [number, number], p1: [number, number],
  p2: [number, number], p3: [number, number],
): [number, number] {
  const u = 1 - t
  const a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t
  return [
    a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
    a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1],
  ]
}

/**
 * One relationship, drawn between the two cards it joins.
 *
 * Two things here are about being readable rather than about being drawn.
 * The label sits on its own curve at a position staggered by the edge's rank,
 * so several relationships leaving the same lane do not stack their plates on
 * top of each other; and the plate is clamped inside the measured box, so a
 * long label on an edge near the right margin cannot push the page sideways.
 */
function KerEdge({ link, kes, pts, width, rank, total }: {
  link: AopKerLink
  kes: AopKeyEvent[]
  pts: Record<string, Pt>
  /** Measured width of the lane stack; the label plate stays inside it. */
  width: number
  rank: number
  total: number
}) {
  const a = pts[link.upstream_ke_id]
  const b = pts[link.downstream_ke_id]
  if (!a || !b) return null
  const g = kerGeometry(link, kes)
  const indirect = link.adjacency === 'non-adjacent'
  // Amber and dashed for a relationship that leaves its level; grey and solid
  // for one that stays inside it. A relationship skipping two or more lanes is
  // drawn heavier still, because that is the one a reader should question.
  const colour = indirect ? '#7d6212' : g.crossesLevels ? '#e0b73f' : '#9aa0a6'
  const strokeWidth = g.skipsLanes ? 3 : g.crossesLevels ? 2 : 1.5
  const dash = indirect ? '2 4' : g.crossesLevels ? '6 4' : undefined

  const sameLane = !g.crossesLevels
  const x1 = sameLane ? a.right : a.cx
  const y1 = sameLane ? a.cy : a.bottom
  const x2 = sameLane ? b.left : b.cx
  const y2 = sameLane ? b.cy : b.top
  // Within a lane the curve arcs over the cards, into the headroom the lane
  // reserves for it. Across lanes it descends through the corridor below.
  const arc = LANE_GEOMETRY.withinLevelHeadroom - 6
  const c1: [number, number] = sameLane
    ? [x1 + 24, y1 - arc] : [x1, y1 + (y2 - y1) / 2]
  const c2: [number, number] = sameLane
    ? [x2 - 24, y2 - arc] : [x2, y1 + (y2 - y1) / 2]
  const d = `M ${x1} ${y1} C ${c1[0]} ${c1[1]}, ${c2[0]} ${c2[1]}, ${x2} ${y2}`

  const spanLabel = g.levelSpan === null ? 'span unknown'
    : g.levelSpan === 0 ? 'within level'
    : `${g.levelSpan} level${g.levelSpan === 1 ? '' : 's'}`
  const text = `KER ${link.ker_id} · ${spanLabel}${indirect ? ' · indirect' : ''}`

  // Stagger the labels along their curves so edges leaving the same lane do
  // not put their plates in the same place.
  const at = total > 1 ? 0.24 + 0.52 * (rank / (total - 1)) : 0.5
  const [bx, my] = bezierAt(at, [x1, y1], c1, c2, [x2, y2])
  const plateWidth = text.length * 5.8
  const half = plateWidth / 2
  const mx = width > plateWidth + 4
    ? Math.min(Math.max(bx, half + 2), width - half - 2)
    : bx

  return (
    <g>
      <title>{text}</title>
      <path d={d} fill="none" stroke={colour} strokeWidth={strokeWidth} strokeDasharray={dash} />
      {(g.crossesLevels || indirect) && (
        <>
          <rect
            x={mx - half} y={my - 8} width={plateWidth} height={15} rx={4}
            fill="#fcfcfb" stroke={colour} strokeWidth={0.75}
          />
          <text x={mx} y={my + 3} textAnchor="middle" fontSize={9.5} fill="#4b5157">{text}</text>
        </>
      )}
    </g>
  )
}

/** One relationship as a table row: status, ratings, and what can be done with it. */
function KerRow({ link, kes, canAssess, onOpen, onEvaluate }: {
  link: AopKerLink
  kes: AopKeyEvent[]
  canAssess: boolean
  onOpen: () => void
  onEvaluate: () => void
}) {
  const g = kerGeometry(link, kes)
  const cell: React.CSSProperties = {
    fontSize: 12, color: '#4b5157', padding: '7px 8px',
    borderBottom: '1px solid #f0f1ee', verticalAlign: 'top',
  }
  return (
    <tr data-testid={`ker-row-${link.ker_id}`}>
      <td style={cell}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <span style={{ fontFamily: 'ui-monospace, monospace', color: '#3f464c' }}>
            KER {link.ker_id}
          </span>
          <OriginMark origin={link.origin} />
          <WikiLink
            href={aopWikiKerUrl(link.ker_id, link.origin)}
            label="AOP-Wiki relationship"
            kind="relationship"
          />
        </div>
        {link.title && <div style={{ color: '#2b3136', lineHeight: 1.45 }}>{link.title}</div>}
        {link.adjacency === 'non-adjacent' && (
          <div style={{
            marginTop: 4, fontSize: 11.5, lineHeight: 1.55, color: '#7d6212',
            background: '#fbeec2', border: '1px solid #f0cf6a', borderRadius: 6,
            padding: '5px 8px',
          }}>
            {link.non_adjacent_caveat
              || 'Indirect linkage: no rating policy for indirect linkage has been adopted, so this '
                 + 'relationship carries no weight-of-evidence rating.'}
          </div>
        )}
      </td>
      <td style={cell}>
        {g.upstreamLevel || '—'} → {g.downstreamLevel || '—'}
        <div style={{ fontSize: 11, color: g.crossesLevels ? '#7d6212' : '#9aa0a6' }}>
          {g.levelSpan === null ? 'span unknown'
            : g.levelSpan === 0 ? 'within one level'
            : `crosses ${g.levelSpan} level${g.levelSpan === 1 ? '' : 's'}`}
          {g.skipsLanes && ' · skips lanes'}
        </div>
      </td>
      <td style={cell}>
        <StatusPill status={link.status} raw={link.status_raw} />
        {/* A cancelled run and a failed one are told apart in words as well as
            in colour: the first produced nothing because it was stopped, the
            second because it broke, and only the second is worth reporting. */}
        {link.status === 'cancelled' && (
          <div style={{ fontSize: 11, color: '#2d4a66', marginTop: 3, lineHeight: 1.5 }}>
            Stopped before it finished. Nothing was produced.
          </div>
        )}
        {link.status === 'failed' && (
          <div style={{ fontSize: 11, color: '#8d3621', marginTop: 3, lineHeight: 1.5 }}>
            {link.error || 'The run stopped on an error.'}
          </div>
        )}
      </td>
      <td style={cell}>
        {link.ratings ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
            <span><span style={{ fontSize: 10.5, color: '#6b7178' }}>BP </span>
              <ConfidencePill rating={link.ratings.biological_plausibility} title="Biological plausibility" /></span>
            <span><span style={{ fontSize: 10.5, color: '#6b7178' }}>ES </span>
              <ConfidencePill rating={link.ratings.empirical_support} title="Empirical support" /></span>
            <span><span style={{ fontSize: 10.5, color: '#6b7178' }}>QU </span>
              <ConfidencePill rating={link.ratings.quantitative_understanding} title="Quantitative understanding" /></span>
          </div>
        ) : (
          <span style={{ fontSize: 11.5, color: '#9aa0a6' }}>—</span>
        )}
      </td>
      <td style={{ ...cell, whiteSpace: 'nowrap' }}>
        {link.evaluation_id && (
          <button onClick={onOpen} style={btn('#3f464c', 'white', '#3f464c')}>Open</button>
        )}
        {link.status !== 'running' && (
          <button
            onClick={onEvaluate}
            disabled={!canAssess}
            title={canAssess ? undefined : 'Running an assessment needs assessment rights in this project'}
            style={{ ...btn('white', '#3f464c', '#c9ccc6'), marginLeft: 6 }}
          >{link.status === 'done' ? 'Re-assess'
            : link.status === 'cancelled' ? 'Assess again' : 'Assess'}</button>
        )}
      </td>
    </tr>
  )
}

function btn(bg: string, color: string, border: string): React.CSSProperties {
  return {
    fontSize: 11.5, padding: '3px 9px', borderRadius: 5, background: bg, color,
    border: `1px solid ${border}`, cursor: 'pointer',
  }
}
