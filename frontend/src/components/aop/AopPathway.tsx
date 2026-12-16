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
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { apiError } from '../../session'
import { putLevels } from '../../aop/api'
import {
  BIOLOGICAL_LEVELS, type AopEvaluationRecord, type AopKerLink, type AopKeyEvent,
  type BiologicalLevel,
} from '../../aop/types'
import {
  LANE_GEOMETRY, isPinned, kerGeometry, laneIndex, laneLayout, levelsPayload, placeLabels,
  placementAnnouncement, pointAlong, roundedPath, routeEdges, stepLevel, unplacedEvents,
  type EdgeRoute, type LaneLayout, type Point,
} from '../../aop/lanes'
import { aopWikiKerUrl, aopWikiKeUrl } from '../../links'
import { PATHWAY } from '../../design/tokens'
import {
  ConfidencePill, LevelOriginMark, OriginMark, StatusPill, WikiLink, srOnly,
} from './pills'

const LANE_LABEL_WIDTH = 108
/** Width of one character of the 11px plate text, with a margin for the wide ones. */
const PLATE_CHAR_WIDTH = 6.3
/** Space between two cards in a row, wide enough for an edge to run between them. */
const CARD_GAP_X = 24
/** Space between two rows of cards in one lane, for the same reason. */
const CARD_GAP_Y = 22
/** Narrowest the drawing is allowed to get; below it the page scrolls sideways. */
const DIAGRAM_MIN_WIDTH = 620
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

  // NU-08. The edge under the pointer, or the one holding focus — the two are
  // one state, so the keyboard reader gets the same emphasis as the pointer
  // reader rather than a second-class version of it.
  const [highlighted, setHighlighted] = useState<string | null>(null)
  // NU-07's toggle. Hidden from the DIAGRAM only: the table below keeps every
  // relationship, because a view that quietly drops rows is a view that
  // misreports how many there are.
  const [hideNonAdjacent, setHideNonAdjacent] = useState(false)
  const nonAdjacentCount = record.ker_links
    .filter((l) => l.adjacency === 'non-adjacent').length
  const drawnLinks = hideNonAdjacent
    ? record.ker_links.filter((l) => l.adjacency !== 'non-adjacent')
    : record.ker_links

  // The routes. Computed from the measured cards, so they follow a drag, a
  // wrapped row and a resize; see routeEdges in aop/lanes.ts for the rules.
  const drawnLevels = lanes.map((l) => l.index)
  const infos = useMemo(
    () => drawnLinks.map((l) => edgeInfo(l, kes, drawnLevels)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [drawnLinks, kes, drawnLevels.join(',')],
  )
  const { routes, plates } = useMemo(() => {
    const rects = box.pts
    const rs = routeEdges(
      rects,
      drawnLinks.map((l) => ({ id: l.ker_id, from: l.upstream_ke_id, to: l.downstream_ke_id })),
      { w: box.w, h: box.h }, { gutter: LANE_LABEL_WIDTH + 12 },
    )
    const labels = [
      ...drawnLinks.filter((l) => l.feedback_loop)
        .map((l) => ({ key: `loop:${l.ker_id}`, routeId: l.ker_id, w: 16, h: 16 })),
      ...infos.map((i) => ({
        key: i.id, routeId: i.id, w: Math.ceil(i.text.length * PLATE_CHAR_WIDTH) + 12, h: 18,
      })),
    ]
    return {
      routes: new Map(rs.map((r) => [r.id, r])),
      plates: placeLabels(
        rs, labels,
        // The lane-label column is text; a plate laid over it hides the level name.
        [...Object.values(rects), { left: 0, right: LANE_LABEL_WIDTH, top: 0, bottom: box.h }],
        { w: box.w, h: box.h },
      ),
    }
  }, [box, drawnLinks, infos])
  const anyEmptySkipped = infos.some((i) => i.emptySkipped > 0)

  // An AOP with no key events has nothing to stratify. The legend and an empty
  // table would read as a failed load, so say what is true instead.
  if (record.key_events.length === 0) {
    return (
      <div style={{ padding: '1.25rem 1.5rem 2rem' }}>
        <h2 style={{ fontSize: '1.15rem', margin: '0 0 8px' }}>Pathway and biological levels</h2>
        <p data-testid="pathway-empty" style={{
          fontSize: 13, color: '#4b5157', lineHeight: 1.65, maxWidth: 560,
          border: '1px solid #e4e5e0', borderRadius: 9, background: '#fcfcfb', padding: '12px 14px',
        }}>
          This AOP has no key events yet, so there is no pathway to draw. Key events and the
          relationships between them appear here once the AOP has them.
        </p>
      </div>
    )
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

      <PathwayLegend
        hideNonAdjacent={hideNonAdjacent}
        onToggleNonAdjacent={setHideNonAdjacent}
        nonAdjacentCount={nonAdjacentCount}
        anyEmptySkipped={anyEmptySkipped}
      />

      {/* ---- the lanes ----
          The drawing has a minimum width and scrolls inside its own box below
          it: squeezed into a phone-width column the routes have nowhere to
          run, and the choice is between a sideways scroll and an unreadable
          diagram. */}
      <div style={{ overflowX: 'auto', marginBottom: 20 }}>
      <div ref={containerRef} style={{ position: 'relative', minWidth: DIAGRAM_MIN_WIDTH }}>
        {/* Above the cards (they are zIndex 2). The routes keep clear of every
            card, so nothing is hidden by this; it is what makes the plates
            readable where an edge runs close to one, and what keeps the rare
            edge that could not be routed visible instead of buried. Only the
            strokes take the pointer, so the cards under it stay draggable. */}
        <svg
          width={box.w} height={box.h}
          role="group"
          aria-label="Relationships between the key events, drawn between their levels"
          style={{
            position: 'absolute', inset: 0, pointerEvents: 'none', overflow: 'visible', zIndex: 3,
          }}
        >
          <defs>
            {/* One marker per edge colour. `context-stroke` would be one
                marker, and is not carried everywhere this has to run. The
                head is a fixed 9px in user space, so a heavy edge and a light
                one carry the same arrowhead and it is the same at any width. */}
            {[['ker-arrow-within', PATHWAY.withinLevel],
              ['ker-arrow-cross', PATHWAY.crossesLevels]].map(([id, fill]) => (
                <marker
                  key={id} id={id} viewBox="0 0 10 10" refX="9" refY="5"
                  markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="10"
                  orient="auto-start-reverse"
                >
                  <path d="M 0 0 L 10 5 L 0 10 z" fill={fill} />
                </marker>
            ))}
          </defs>
          <style>
            {'[data-testid^="ker-edge-"]:focus-visible .ker-edge-focus'
              + '{visibility:visible!important}'}
          </style>
          {drawnLinks.map((link, i) => (
            <KerEdge
              key={link.ker_id}
              link={link}
              info={infos[i]}
              route={routes.get(link.ker_id)}
              loopAt={plates[`loop:${link.ker_id}`]}
              dimmed={!!highlighted && highlighted !== link.ker_id}
              onHighlight={setHighlighted}
              onActivate={() => onOpenKer(link.ker_id)}
            />
          ))}
          {/* The plates are drawn after every edge, so no line passes over a
              label. They are placed by placeLabels, which keeps them off the
              cards and off one another. */}
          {drawnLinks.map((link, i) => (
            <KerPlate
              key={link.ker_id}
              info={infos[i]}
              at={plates[link.ker_id]}
              dimmed={!!highlighted && highlighted !== link.ker_id}
              onHighlight={setHighlighted}
              onActivate={() => onOpenKer(link.ker_id)}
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
      </div>

      {/* ---- the relationships, as text ----
          The diagram above can be tabbed through (every edge is a button) but
          it cannot say what a relationship found. This list is the same
          information in a form that can be read in full, and it is where a
          relationship is opened or run. */}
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
        fontSize: 13, color: level ? '#3f464c' : '#7d6212', fontWeight: 600,
        borderRight: '1px solid #f0f1ee', lineHeight: 1.3,
      }}>
        {level ?? 'No level'}
        {index >= 0 && (
          <span style={{ display: 'block', fontSize: 11, color: '#6b7178', fontWeight: 400 }}>
            level {index + 1} of {BIOLOGICAL_LEVELS.length}
          </span>
        )}
        {level === null && (
          <span style={{ display: 'block', fontSize: 11, color: '#7d6212', fontWeight: 400 }}>
            not on the ladder
          </span>
        )}
        {!!metrics && metrics.crossingBelow > 0 && (
          <span style={{ display: 'block', fontSize: 11, color: '#6b7178', fontWeight: 400 }}>
            {metrics.crossingBelow} relationship{metrics.crossingBelow === 1 ? '' : 's'} cross
            {metrics.crossingBelow === 1 ? 'es' : ''} below
          </span>
        )}
      </div>
      {/* The cards sit at the top of the lane so the corridor beneath them
          stays clear for the edges routed through it. */}
      <div style={{
        flex: 1, display: 'flex', columnGap: CARD_GAP_X, rowGap: CARD_GAP_Y, flexWrap: 'wrap',
        alignItems: 'flex-start',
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
        <span style={{ fontSize: 11, fontWeight: 700, color: roleColour, letterSpacing: '0.04em' }}>
          {ke.role}
        </span>
        <OriginMark origin={ke.origin} />
        <LevelOriginMark origin={ke.level_origin} level={ke.level} />
        {pinned && (
          <span title="Anchored: the pathway is defined between its initiating event and its outcome"
            style={{ fontSize: 11.5, color: '#6b7178' }}>
            <span aria-hidden="true">⚓</span> anchored
          </span>
        )}
      </div>
      <div style={{ fontSize: 12.5, color: '#1f2328', lineHeight: 1.35 }} title={ke.title}>
        {label}
      </div>
      {(ke.organ_term || ke.cell_term) && (
        <div style={{ fontSize: 11.5, color: '#6b7178', marginTop: 2 }}>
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
              fontSize: 11.5, padding: '1px 4px', borderRadius: 5,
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

/**
 * NU-08 — the legend, and the one control over what is drawn.
 *
 * The diagram uses four channels and each one means one thing. Said here, in
 * words, beside a sample of the mark: a key that the reader has to infer from
 * the drawing is not a key.
 *
 * The samples carry a text label each, so the legend works without colour.
 */
function PathwayLegend({
  hideNonAdjacent, onToggleNonAdjacent, nonAdjacentCount, anyEmptySkipped,
}: {
  hideNonAdjacent: boolean
  onToggleNonAdjacent: (next: boolean) => void
  nonAdjacentCount: number
  /** Some relationship runs over levels that hold no key event. */
  anyEmptySkipped: boolean
}) {
  const item: React.CSSProperties = {
    display: 'flex', alignItems: 'center', gap: 7, fontSize: 12, color: '#3f464c',
  }
  const sample = (stroke: string, dash?: string) => (
    <svg width={34} height={10} aria-hidden="true" style={{ flex: '0 0 auto' }}>
      <defs>
        <marker id={`legend-${stroke.slice(1)}${dash ? '-d' : ''}`} viewBox="0 0 10 10"
                refX="9" refY="5" markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="10"
                orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill={stroke} />
        </marker>
      </defs>
      <line
        x1={1} y1={5} x2={27} y2={5} stroke={stroke} strokeWidth={2}
        strokeDasharray={dash}
        markerEnd={`url(#legend-${stroke.slice(1)}${dash ? '-d' : ''})`}
      />
    </svg>
  )
  return (
    <section
      aria-label="How to read the pathway diagram"
      style={{
        border: '1px solid #e4e5e0', borderRadius: 9, background: '#fcfcfb',
        padding: '10px 13px', marginBottom: 14, display: 'flex', gap: 20,
        flexWrap: 'wrap', alignItems: 'center', maxWidth: 1000,
      }}
    >
      <div style={item}>{sample(PATHWAY.withinLevel)}<span>Adjacent, within one level</span></div>
      <div style={item}>
        {sample(PATHWAY.crossesLevels)}<span>Adjacent, crossing levels</span>
      </div>
      <div style={item}>
        {sample(PATHWAY.withinLevel, '6 4')}<span>Non-adjacent</span>
      </div>
      <div style={item}>
        <svg width={34} height={10} aria-hidden="true" style={{ flex: '0 0 auto' }}>
          <line x1={1} y1={5} x2={27} y2={5} stroke={PATHWAY.crossesLevels} strokeWidth={3} />
        </svg>
        <span>Heavier line: skips two levels or more</span>
      </div>
      {anyEmptySkipped && (
        <div style={item}>
          <span style={{
            border: `0.75px solid ${PATHWAY.crossesLevels}`, borderRadius: 4, padding: '0 5px',
            fontSize: 11, background: '#fcfcfb',
          }}>3 levels (2 empty)</span>
          <span>Levels between with no key event are not drawn</span>
        </div>
      )}
      <div style={item}>
        <svg width={16} height={16} aria-hidden="true" style={{ flex: '0 0 auto' }}>
          <circle cx={8} cy={8} r={7} fill="#fcfcfb"
                  stroke={PATHWAY.withinLevel} strokeWidth={1} />
          <path d="M 4.8 9.6 a 3.2 3.2 0 1 1 3.2 2.4" fill="none"
                stroke={PATHWAY.withinLevel} strokeWidth={1.2} />
        </svg>
        <span>Closes a feedback loop</span>
      </div>
      <div style={{ ...item, marginLeft: 'auto' }}>
        <label style={{ display: 'flex', alignItems: 'center', gap: 7, cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={hideNonAdjacent}
            onChange={(e) => onToggleNonAdjacent(e.target.checked)}
          />
          <span>
            Hide the {nonAdjacentCount} non-adjacent {nonAdjacentCount === 1
              ? 'relationship' : 'relationships'} in the diagram
          </span>
        </label>
      </div>
    </section>
  )
}

interface EdgeInfo {
  id: string
  /** What the plate says. */
  text: string
  /** What a screen reader hears, and the tooltip. */
  spoken: string
  geometry: ReturnType<typeof kerGeometry>
  nonAdjacent: boolean
  colour: string
  /** Levels between the endpoints that hold no key event, so are not drawn. */
  emptySkipped: number
}

/**
 * Everything about one relationship that is words and colour rather than
 * geometry: the plate text, the spoken name and the stroke.
 *
 * The span is counted on the full ladder, and the lanes between the two
 * endpoints that are not drawn (they hold no key event) are counted
 * separately and said on the plate: "3 levels" beside two lanes that look
 * adjacent reads as a mistake, and "3 levels (2 empty)" does not.
 */
function edgeInfo(
  link: AopKerLink, kes: AopKeyEvent[], drawnLevels: number[],
): EdgeInfo {
  const g = kerGeometry(link, kes)
  const nonAdjacent = link.adjacency === 'non-adjacent'
  const up = kes.find((k) => k.id === link.upstream_ke_id)
  const down = kes.find((k) => k.id === link.downstream_ke_id)
  let emptySkipped = 0
  if (g.levelSpan !== null && g.levelSpan >= 2) {
    const lo = Math.min(laneIndex(g.upstreamLevel), laneIndex(g.downstreamLevel))
    const hi = Math.max(laneIndex(g.upstreamLevel), laneIndex(g.downstreamLevel))
    const drawnBetween = drawnLevels.filter((i) => i > lo && i < hi).length
    emptySkipped = Math.max(0, g.levelSpan - 1 - drawnBetween)
  }
  const spanLabel = g.levelSpan === null ? 'span unknown'
    : g.levelSpan === 0 ? 'within level'
    : `${g.levelSpan} level${g.levelSpan === 1 ? '' : 's'}`
  const spanShort = emptySkipped > 0 ? `${spanLabel} (${emptySkipped} empty)` : spanLabel
  const text = `KER ${link.ker_id}`
    + `${g.levelSpan === 0 ? '' : ` · ${spanShort}`}`
    + `${nonAdjacent ? ' · non-adjacent' : ''}${link.feedback_loop ? ' · feedback' : ''}`
  // The direction is spelled out, because an arrowhead is not announced.
  const spoken = `Relationship ${link.ker_id}, from `
    + `${up?.title || link.upstream_ke_id} to `
    + `${down?.title || link.downstream_ke_id}, `
    + `${nonAdjacent ? 'non-adjacent' : 'adjacent'}, ${spanLabel}`
    + `${emptySkipped > 0
      ? `, of which ${emptySkipped} ${emptySkipped === 1 ? 'level holds' : 'levels hold'} `
        + 'no key event and is not drawn' : ''}`
    + `${link.feedback_loop ? ', closes a feedback loop' : ''}`
  return {
    id: link.ker_id, text, spoken, geometry: g, nonAdjacent, emptySkipped,
    colour: g.crossesLevels ? PATHWAY.crossesLevels : PATHWAY.withinLevel,
  }
}

/**
 * One relationship, drawn as the route `routeEdges` found for it.
 *
 * NU-07, the whole of it: the dash pattern means adjacency and nothing else,
 * so a reader can read one property off one channel. Level-crossing was the
 * other thing the dashes used to mean; it is now the lane the edge runs
 * between and the colour it runs in. An edge skipping two lanes or more is
 * drawn heavier, because that is the one to question. The stroke width, the
 * dash and the arrowhead do not change with the viewport: an edge looks the
 * same on a phone and on a wall.
 */
function KerEdge({
  link, info, route, loopAt, dimmed, onActivate, onHighlight,
}: {
  link: AopKerLink
  info: EdgeInfo
  /** Undefined until the cards are measured, or when an end has no card. */
  route: EdgeRoute | undefined
  /** Where the feedback glyph sits, when the relationship closes a loop. */
  loopAt: Point | undefined
  /** Another edge is under the pointer or holds focus (NU-08). */
  dimmed: boolean
  /** Open this relationship. Enter and Space, and a click on the edge. */
  onActivate: () => void
  /** This edge took or lost the reader's attention. */
  onHighlight: (kerId: string | null) => void
}) {
  if (!route) return null
  const g = info.geometry
  const colour = info.colour
  const strokeWidth = g.skipsLanes ? 3 : g.crossesLevels ? 2 : 1.5
  const dash = info.nonAdjacent ? '6 4' : undefined
  const marker = g.crossesLevels ? 'url(#ker-arrow-cross)' : 'url(#ker-arrow-within)'
  const d = roundedPath(route.points)
  const [fx, fy] = loopAt ?? pointAlong(route.points, 0.5)

  return (
    <g
      role="button"
      tabIndex={0}
      aria-label={`${info.spoken}. Opens this relationship.`}
      data-testid={`ker-edge-${link.ker_id}`}
      opacity={dimmed ? 0.25 : 1}
      style={{ pointerEvents: 'stroke', cursor: 'pointer', outline: 'none' }}
      onMouseEnter={() => onHighlight(link.ker_id)}
      onMouseLeave={() => onHighlight(null)}
      onFocus={() => onHighlight(link.ker_id)}
      onBlur={() => onHighlight(null)}
      onClick={onActivate}
      onKeyDown={(e) => {
        // Enter and Space only. The arrow keys keep the meaning they have on
        // the cards — move a key event between levels — and binding them here
        // would give one key two meanings on one screen.
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          onActivate()
        }
      }}
    >
      <title>{info.text}</title>
      {/* A 14 px invisible band along the route. A 1.5 px stroke is a target
          nobody can hit with a pointer, and WCAG 2.2 SC 2.5.8 asks for 24;
          the tracks are 6px apart, so a wider band would take the neighbour's. */}
      <path d={d} fill="none" stroke="transparent" strokeWidth={14} />
      <path
        d={d}
        data-ker-id={link.ker_id}
        data-adjacency={link.adjacency}
        data-routed={route.routed ? 'true' : 'false'}
        data-exit={route.exit}
        data-entry={route.entry}
        fill="none"
        stroke={colour}
        strokeWidth={strokeWidth}
        strokeDasharray={dash}
        markerEnd={marker}
      />
      {/* The focus ring. SVG takes no outline in several engines, so the ring
          is drawn: a wider halo of the same path, shown only while focused. */}
      <path
        className="ker-edge-focus"
        d={d}
        fill="none"
        stroke={colour}
        strokeWidth={strokeWidth + 5}
        strokeOpacity={0.28}
        style={{ visibility: 'hidden' }}
      />
      {link.feedback_loop && (
        <g aria-hidden="true">
          <circle cx={fx} cy={fy} r={7} fill="#fcfcfb" stroke={colour} strokeWidth={1} />
          <path
            d={`M ${fx - 3.2} ${fy + 1.6} a 3.2 3.2 0 1 1 3.2 2.4`}
            fill="none" stroke={colour} strokeWidth={1.2}
          />
        </g>
      )}
    </g>
  )
}

/**
 * The plate naming a relationship: its KER number, its span, and whether it
 * is non-adjacent. Every edge has one, so each line on the drawing can be
 * matched to its row in the table below; the plate is not decoration for the
 * heavy ones only. 11px, the same at any viewport, and placed by `placeLabels`.
 */
function KerPlate({ info, at, dimmed, onActivate, onHighlight }: {
  info: EdgeInfo
  at: Point | undefined
  dimmed: boolean
  onActivate: () => void
  onHighlight: (kerId: string | null) => void
}) {
  if (!at) return null
  const w = Math.ceil(info.text.length * PLATE_CHAR_WIDTH) + 12
  return (
    <g
      aria-hidden="true"
      data-testid={`ker-plate-${info.id}`}
      opacity={dimmed ? 0.25 : 1}
      style={{ pointerEvents: 'all', cursor: 'pointer' }}
      onMouseEnter={() => onHighlight(info.id)}
      onMouseLeave={() => onHighlight(null)}
      onClick={onActivate}
    >
      <title>{info.spoken}</title>
      <rect
        x={at[0] - w / 2} y={at[1] - 9} width={w} height={18} rx={4}
        fill="#fcfcfb" stroke={info.colour} strokeWidth={0.75}
      />
      <text x={at[0]} y={at[1] + 4} textAnchor="middle" fontSize={11} fill="#3f464c">
        {info.text}
      </text>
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
              || 'Non-adjacent in this AOP: one or more key events lie between its endpoints. '
                 + 'It is rated under the same rubric as any other relationship.'}
          </div>
        )}
      </td>
      <td style={cell}>
        {g.upstreamLevel || '—'} → {g.downstreamLevel || '—'}
        <div style={{ fontSize: 11.5, color: g.crossesLevels ? '#7d6212' : '#6b7178' }}>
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
            <span><span style={{ fontSize: 11.5, color: '#6b7178' }}>BP </span>
              <ConfidencePill rating={link.ratings.biological_plausibility} title="Biological plausibility" /></span>
            <span><span style={{ fontSize: 11.5, color: '#6b7178' }}>ES </span>
              <ConfidencePill rating={link.ratings.empirical_support} title="Empirical support" /></span>
            <span><span style={{ fontSize: 11.5, color: '#6b7178' }}>QU </span>
              <ConfidencePill rating={link.ratings.quantitative_understanding} title="Quantitative understanding" /></span>
          </div>
        ) : (
          <span style={{ fontSize: 11.5, color: '#6b7178' }}>—</span>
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
