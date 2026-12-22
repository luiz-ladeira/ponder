/**
 * Screen 2 — the pathway stratified by biological level.
 *
 * The ladder from reference/aop-wiki.xsd is the vertical axis: one lane per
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
 *  - A placement is the reader's. Each lane is a transparent grid and a card
 *    sits in one cell of it. Moving a card inside its lane saves the cell
 *    through PUT /aop/{id}/layout; moving it into another lane also saves the
 *    level through PUT /aop/{id}/levels, which sets `level_origin` to 'user'.
 *    Every key event moves alike, the MIE and the AO included. Nothing
 *    replaces a placement silently, and if the server refuses, the card goes
 *    back where it was rather than sitting there looking saved.
 *  - The drag is not the only way. The arrow keys move the focused card by one
 *    cell, Shift with the up or down arrow moves it to the adjacent lane, and
 *    the Edit panel has a labelled level select. Each move is announced
 *    (WCAG 2.2 AA).
 *
 * Edit opens KeAnnotationPanel, which changes annotations only. The scripted
 * SVG and PNG export is built from the record, not from this drawing: see
 * aop/pathwaySvg.ts.
 */
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { apiError } from '../../session'
import { fetchAopRecord, putLevels, saveLayout } from '../../aop/api'
import {
  type AopEvaluationRecord, type AopKerLink, type AopKeyEvent, type BiologicalLevel,
} from '../../aop/types'
import {
  GRID, LANE_GEOMETRY, cellAt, freeCell, gridCells, gridColumns, kerGeometry, laneIndex,
  laneLayout, layoutPayload, levelsPayload, placeLabels, placementAnnouncement, pointAlong,
  roundedPath, routeEdges, stepCell, stepLevel, unplacedEvents, withCell,
  type Cell, type EdgeRoute, type Point,
} from '../../aop/lanes'
import { aopWikiKerUrl, aopWikiKeUrl } from '../../links'
import { PATHWAY } from '../../design/tokens'
import { navigate } from '../../useHashRoute'
import {
  ConfidencePill, LevelOriginMark, OriginMark, StatusPill, WikiLink, srOnly,
} from './pills'
import KeAnnotationPanel from './KeAnnotationPanel'

const LANE_LABEL_WIDTH = 108
/** Width of one character of the 11px plate text, with a margin for the wide ones. */
const PLATE_CHAR_WIDTH = 6.3
/** Narrowest the drawing is allowed to get; below it the page scrolls sideways. */
const DIAGRAM_MIN_WIDTH = 620
/** The AOP-Wiki key event id of a key event, or '' when it has none. */
const wikiKeId = (ke: AopKeyEvent) => ke.aopwiki_ke_id || ke.id

interface Props {
  record: AopEvaluationRecord
  /** The record the server returned after a placement was persisted. */
  onRecordChange: (record: AopEvaluationRecord) => void
  /** Open one relationship in the KER workspace. */
  onOpenKer: (kerId: string) => void
  /** Assess one relationship. What that starts is the workspace's decision. */
  onEvaluateKer: (kerId: string) => void
  canAssess: boolean
}

/** What a lane needs to size itself: the room above, the grid rows, the room below. */
interface LaneGeometry { headroom: number; rows: number; corridor: number; minHeight: number }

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
  const [editingId, setEditingId] = useState<string | null>(null)

  useEffect(() => { setKes(record.key_events) }, [record.key_events])

  /**
   * Move one key event to a cell, in its own lane or another, and persist it.
   *
   * Optimistic on screen, authoritative from the server: the placement is
   * shown at once so the drag feels like a drag, then the record is read again
   * and that is what the workspace keeps. A refusal puts the previous
   * placement back and says why in the server's words. A cell that is taken
   * resolves to the first free cell below it.
   */
  const move = useCallback(async (keId: string, level: BiologicalLevel, want: Cell) => {
    const before = kes
    const target = before.find((k) => k.id === keId)
    if (!target) return
    const cell = freeCell(before, level, want, keId)
    const here = gridCells(before)[keId]
    const sameLevel = target.level === level
    if (sameLevel && here.col === cell.col && here.row === cell.row) return
    const next = withCell(before, keId, level, cell)
    const name = target.short_name || target.title
    setKes(next)
    setError(null)
    setAnnouncement(sameLevel
      ? `${name} moved to column ${cell.col + 1}, row ${cell.row + 1} of ${level}.`
      : placementAnnouncement(next.find((k) => k.id === keId)!))
    setSaving(true)
    try {
      if (!sameLevel) await putLevels(record.id, levelsPayload(next).placements)
      await saveLayout(record.id, layoutPayload(next, [level, target.level]))
      onRecordChange(await fetchAopRecord(record.id))
    } catch (e) {
      setKes(before)
      setError(apiError(e, 'The placement could not be saved.'))
      setAnnouncement(`${name} was not moved: the placement was refused.`)
    } finally {
      setSaving(false)
    }
  }, [kes, record.id, onRecordChange])

  const cells = gridCells(kes)
  const columns = gridColumns(cells)

  const moveByKeyboard = (ke: AopKeyEvent, e: React.KeyboardEvent) => {
    const name = ke.short_name || ke.title
    const vertical = e.key === 'ArrowUp' || e.key === 'ArrowDown'
    if (e.shiftKey && vertical) {
      const level = stepLevel(ke.level, e.key === 'ArrowUp' ? 'up' : 'down')
      if (!level) {
        setAnnouncement(e.key === 'ArrowUp'
          ? `${name} is already on the first level, Molecular.`
          : `${name} is already on the last level, Biosphere.`)
        return
      }
      void move(ke.id, level, cells[ke.id])
      return
    }
    if (!ke.level) {
      setAnnouncement(`${name} has no level. Choose one with Edit, or press Shift and the down arrow.`)
      return
    }
    void move(ke.id, ke.level, stepCell(cells[ke.id], e.key as Parameters<typeof stepCell>[1]))
  }

  // While a card is being dragged every lane is a target, including the empty
  // ones: a key event must be able to move INTO a level nothing occupies yet.
  //
  // The layout is computed from the relationships as well as the placement,
  // so a lane is as tall as what passes through it rather than a fixed strip:
  // see LANE_GEOMETRY in aop/lanes.ts for what each band is for.
  // An empty lane drawn for the drag is a compact strip with no corridor, so the lanes it
  // opens between do not grow and nothing moves once the drag has begun.
  const lanes = laneLayout(kes, record.ker_links, { collapseEmpty: !draggingId }).map((l) => (
    l.events.length > 0 ? l : {
      ...l, headroom: LANE_GEOMETRY.baseHeadroom, corridor: 0,
      minHeight: LANE_GEOMETRY.baseHeadroom + LANE_GEOMETRY.emptyLaneHeight,
    }
  ))
  const unplaced = unplacedEvents(kes)
  const unplacedRows = Math.max(0, ...unplaced.map((k) => cells[k.id].row + 1))

  // ---- edge geometry -------------------------------------------------------
  // The edges are measured from the laid-out cards rather than computed from a
  // grid, because lane heights depend on where the cards are. Measurement is
  // cheap and re-run whenever the layout can move.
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

  useLayoutEffect(() => { measure() }, [measure, kes, lanes.length, draggingId, editingId])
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

  // The routes. Computed from the measured cards, so they follow a drag and a
  // resize; see routeEdges in aop/lanes.ts for the rules.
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

  const editing = kes.find((k) => k.id === editingId) ?? null

  const renderCard = (ke: AopKeyEvent, headroom: number) => (
    <KeCard
      key={ke.id}
      ke={ke}
      cell={cells[ke.id]}
      headroom={headroom}
      cardRef={setCardRef(ke.id)}
      dragging={draggingId === ke.id}
      onDragStart={(e) => {
        setDraggingId(ke.id)
        e.dataTransfer?.setData('text/plain', ke.id)
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move'
      }}
      onDragEnd={() => { setDraggingId(null); setDragOver(null) }}
      onKeyMove={(e) => moveByKeyboard(ke, e)}
      onEdit={() => setEditingId(ke.id)}
    />
  )

  return (
    <div style={{ padding: '1.25rem 1.5rem 2rem', display: 'flex', gap: 18, alignItems: 'flex-start' }}>
    <div style={{ flex: 1, minWidth: 0 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginBottom: 4 }}>
        <h2 style={{ fontSize: '1.15rem', margin: 0 }}>Pathway and biological levels</h2>
        {saving && <span style={{ fontSize: 12, color: '#6b7178' }}>saving placement…</span>}
      </div>
      <p style={{ fontSize: 12.5, color: '#6b7178', lineHeight: 1.65, maxWidth: 760, marginBottom: 14 }}>
        One lane per level of biological organisation, in the order the AOP-Wiki schema defines.
        Drag a key event inside its lane to arrange it, or into another lane to change its level.
        The arrow keys move the focused card by one cell, and Shift with the up or down arrow moves
        it to the adjacent lane. Edit opens the annotations of a key event. Your placements are
        recorded as yours and travel into the reports and exports.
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
      {/* With the Edit panel open the drawing is narrower than its columns: it scrolls sideways
          inside a box no taller than the screen, so the scrollbar is in reach. */}
      <div
        data-testid="pathway-scroll"
        style={{ overflow: 'auto', marginBottom: 20, maxHeight: editing ? '80vh' : undefined }}
      >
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
                head is a fixed 9px in user space. */}
            {[['ker-arrow-adjacent', PATHWAY.adjacent],
              ['ker-arrow-non-adjacent', PATHWAY.nonAdjacent]].map(([id, fill]) => (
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
            columns={columns}
            geometry={lane}
            empty={lane.events.length === 0}
            dragOver={dragOver === lane.level}
            dragging={!!draggingId}
            onDragOver={(e) => { e.preventDefault(); setDragOver(lane.level) }}
            onDragLeave={() => setDragOver((l) => (l === lane.level ? null : l))}
            onDrop={(e, cell) => {
              e.preventDefault()
              setDragOver(null)
              const id = draggingId || e.dataTransfer?.getData('text/plain') || ''
              setDraggingId(null)
              if (id) void move(id, lane.level, cell)
            }}
          >
            {lane.events.map((ke) => renderCard(ke, lane.headroom))}
          </Lane>
        ))}

        {unplaced.length > 0 && (
          <Lane
            level={null}
            columns={columns}
            geometry={{
              headroom: LANE_GEOMETRY.baseHeadroom, rows: unplacedRows,
              corridor: LANE_GEOMETRY.baseCorridor,
              minHeight: LANE_GEOMETRY.baseHeadroom + unplacedRows * GRID.cellH
                + LANE_GEOMETRY.baseCorridor,
            }}
            empty={false}
            dragOver={false}
            dragging={!!draggingId}
            onDragOver={(e) => e.preventDefault()}
            onDragLeave={() => undefined}
            onDrop={(e) => e.preventDefault()}
          >
            {unplaced.map((ke) => renderCard(ke, LANE_GEOMETRY.baseHeadroom))}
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
    {editing && (
      <KeAnnotationPanel
        key={editing.id}
        aopEvalId={record.id}
        ke={editing}
        onSaved={async () => onRecordChange(await fetchAopRecord(record.id))}
        onClose={() => setEditingId(null)}
      />
    )}
    </div>
  )
}

interface Pt { cx: number; cy: number; left: number; right: number; top: number; bottom: number }

/**
 * One lane: the level, and its grid of key-event cells. A drop target.
 *
 * The height is not a constant. `geometry` carries the room this lane's own
 * traffic needs — headroom above the cards for a relationship that arcs
 * inside the level, rows down to the lowest card, and a corridor below for the
 * relationships crossing out of it — so an edge that skips three lanes has
 * somewhere to be drawn and its label is not laid over a card.
 *
 * The cards are placed by the parent, absolutely, inside the grid box; the
 * dotted cells are only a guide to where a card will snap.
 */
function Lane({
  level, columns, geometry, empty, children, dragOver, dragging,
  onDragOver, onDragLeave, onDrop,
}: {
  level: BiologicalLevel | null
  columns: number
  geometry: LaneGeometry
  empty: boolean
  children: React.ReactNode
  dragOver: boolean
  dragging: boolean
  onDragOver: (e: React.DragEvent) => void
  onDragLeave: () => void
  onDrop: (e: React.DragEvent, cell: Cell) => void
}) {
  const gridRef = useRef<HTMLDivElement>(null)
  const { headroom, rows, corridor, minHeight } = geometry
  return (
    <div
      data-testid={level ? `lane-${level}` : 'lane-unplaced'}
      data-level={level ?? ''}
      data-lane-min-height={minHeight}
      data-lane-corridor={corridor}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={(e) => {
        const r = gridRef.current?.getBoundingClientRect()
        onDrop(e, cellAt(e.clientX - (r?.left ?? 0), e.clientY - (r?.top ?? 0) - headroom))
      }}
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
        {level === null && (
          <span style={{ display: 'block', fontSize: 11, color: '#7d6212', fontWeight: 400 }}>
            not on the ladder
          </span>
        )}
      </div>
      <div
        ref={gridRef}
        data-testid={`lane-grid-${level ?? 'unplaced'}`}
        style={{ position: 'relative', flex: '0 0 auto', width: columns * GRID.cellW, height: minHeight }}
      >
        {/* The transparent grid: faint dotted cells, a guide and nothing more. */}
        {Array.from({ length: rows * columns }, (_, i) => (
          <div
            key={i} aria-hidden="true" data-testid="grid-cell"
            style={{
              position: 'absolute', boxSizing: 'border-box', pointerEvents: 'none',
              left: (i % columns) * GRID.cellW + 2,
              top: headroom + Math.floor(i / columns) * GRID.cellH,
              width: GRID.cellW - 4, height: GRID.cellH - 12,
              border: '1px dotted #e4e5e0', borderRadius: 8,
            }}
          />
        ))}
        {empty && dragging && (
          <span style={{ position: 'absolute', left: 8, top: headroom, fontSize: 11, color: '#6b7178' }}>
            drop here to place on {level}
          </span>
        )}
        {children}
      </div>
    </div>
  )
}

/**
 * One key event, in a fixed-size card placed on its cell. Every card moves,
 * the MIE and the AO as well; Edit opens its annotations and Open KE workspace goes
 * to its page in Ponder.
 */
function KeCard({
  ke, cell, headroom, cardRef, dragging, onDragStart, onDragEnd, onKeyMove, onEdit,
}: {
  ke: AopKeyEvent
  cell: Cell
  headroom: number
  cardRef: (el: HTMLDivElement | null) => void
  dragging: boolean
  onDragStart: (e: React.DragEvent) => void
  onDragEnd: () => void
  onKeyMove: (e: React.KeyboardEvent) => void
  onEdit: () => void
}) {
  const label = ke.short_name || ke.title
  const roleColour = ke.role === 'MIE' ? '#2d4a66' : ke.role === 'AO' ? '#8d3621' : '#3f464c'
  const small: React.CSSProperties = {
    fontSize: 11, padding: '2px 8px', borderRadius: 5, background: 'white', color: '#3f464c',
    border: '1px solid #c9ccc6', cursor: 'pointer',
  }
  return (
    <div
      ref={cardRef}
      data-testid={`ke-${ke.id}`}
      data-col={cell.col}
      data-row={cell.row}
      draggable
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      tabIndex={0}
      aria-roledescription="movable key event"
      aria-label={`${ke.role} ${label}, on ${ke.level ?? 'no level'}, column ${cell.col + 1}, `
        + `row ${cell.row + 1}. Press an arrow key to move it to the next cell, or Shift with `
        + 'the up or down arrow to move it to the adjacent level.'}
      onKeyDown={(e) => {
        // The keys belong to the card only while the card itself has focus.
        if (e.target !== e.currentTarget) return
        if (e.key.startsWith('Arrow')) { e.preventDefault(); onKeyMove(e) }
      }}
      style={{
        position: 'absolute', zIndex: 2, boxSizing: 'border-box',
        left: cell.col * GRID.cellW + 12, top: headroom + cell.row * GRID.cellH + 8,
        width: GRID.cardW, height: GRID.cardH, overflow: 'hidden',
        display: 'flex', flexDirection: 'column',
        border: `1px solid ${dragging ? '#8cba6e' : '#d7d9d3'}`,
        borderRadius: 8, background: 'white', padding: '6px 9px',
        cursor: 'grab', opacity: dragging ? 0.5 : 1,
        boxShadow: '0 1px 2px rgba(0,0,0,0.04)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 2, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 11, fontWeight: 700, color: roleColour, letterSpacing: '0.04em' }}>
          {ke.role}
        </span>
        <OriginMark origin={ke.origin} />
        {/* An AOP-Wiki level is already said by the origin mark beside the role. */}
        {ke.level_origin !== 'aopwiki' && <LevelOriginMark origin={ke.level_origin} level={ke.level} />}
      </div>
      <div
        title={ke.title}
        style={{
          fontSize: 12.5, color: '#1f2328', lineHeight: 1.3, overflow: 'hidden',
          display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical',
        }}
      >
        {label}
      </div>
      {(ke.organ_term || ke.cell_term) && (
        <div style={{
          fontSize: 11.5, color: '#6b7178', marginTop: 2, whiteSpace: 'nowrap',
          overflow: 'hidden', textOverflow: 'ellipsis',
        }}>
          {[ke.organ_term, ke.cell_term].filter(Boolean).join(' · ')}
        </div>
      )}
      {/* The key event's own AOP-Wiki page, or the statement that it has none.
          A key event authored here is named as such and renders no anchor: a
          link to a page that does not exist looks checkable and is not. */}
      <div style={{ marginTop: 2 }}>
        {ke.origin === 'user' ? (
          <span data-testid="user-created-ke" style={{ fontSize: 10.5, color: '#6b7178' }}>
            User-created KE
          </span>
        ) : (
          <WikiLink
            href={aopWikiKeUrl(wikiKeId(ke), ke.origin)}
            label={`AOP-Wiki KE ${wikiKeId(ke)}`}
            kind="key_event"
          />
        )}
      </div>
      <div style={{ display: 'flex', gap: 6, marginTop: 'auto' }}>
        <button type="button" onClick={onEdit} aria-label={`Edit annotations for ${label}`}
          style={small}>Edit</button>
        <button type="button" onClick={() => navigate('ke', [wikiKeId(ke)])}
          aria-label={`Open KE workspace for ${label}`} style={small}>Open KE workspace</button>
      </div>
    </div>
  )
}

/**
 * NU-08 — the legend, and the one control over what is drawn.
 *
 * Each mark means one thing, said here in words beside a sample of the mark:
 * a key that the reader has to infer from the drawing is not a key. The
 * samples carry a text label each, so the legend works without colour.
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
        x1={1} y1={5} x2={27} y2={5} stroke={stroke} strokeWidth={1.75}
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
      <div style={item}>{sample(PATHWAY.adjacent)}<span>Adjacent</span></div>
      {nonAdjacentCount > 0 && (
        <div style={item}>
          {sample(PATHWAY.nonAdjacent, '6 4')}<span>Non-adjacent</span>
        </div>
      )}
      {anyEmptySkipped && (
        <div style={item}>
          <span style={{
            border: `0.75px solid ${PATHWAY.adjacent}`, borderRadius: 4, padding: '0 5px',
            fontSize: 11, background: '#fcfcfb',
          }}>3 levels (2 empty)</span>
          <span>Levels between with no key event are not drawn</span>
        </div>
      )}
      <div style={item}>
        <svg width={16} height={16} aria-hidden="true" style={{ flex: '0 0 auto' }}>
          <circle cx={8} cy={8} r={7} fill="#fcfcfb"
                  stroke={PATHWAY.adjacent} strokeWidth={1} />
          <path d="M 4.8 9.6 a 3.2 3.2 0 1 1 3.2 2.4" fill="none"
                stroke={PATHWAY.adjacent} strokeWidth={1.2} />
        </svg>
        <span>Closes a feedback loop</span>
      </div>
      {nonAdjacentCount > 0 && <div style={{ ...item, marginLeft: 'auto' }}>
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
      </div>}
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
    colour: nonAdjacent ? PATHWAY.nonAdjacent : PATHWAY.adjacent,
  }
}

/**
 * One relationship, drawn as the route `routeEdges` found for it.
 *
 * NU-07, the whole of it: adjacency is the one property an edge shows. An
 * adjacent relationship is drawn in one colour, a non-adjacent one in grey and
 * dashed, so the property is carried by the dash as well as the colour. Which
 * levels an edge crosses is read from the lanes it runs between. The stroke
 * width, the dash and the arrowhead do not change with the viewport.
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
  const colour = info.colour
  const strokeWidth = 1.75
  const dash = info.nonAdjacent ? '6 4' : undefined
  const marker = info.nonAdjacent ? 'url(#ker-arrow-non-adjacent)' : 'url(#ker-arrow-adjacent)'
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
  // An assessment made outside this AOP counts: Open takes the reader to it.
  const hasAssessment = !!(link.evaluation_id || link.existing_evaluation_id)
  const rating = (abbr: string, title: string, value: NonNullable<AopKerLink['ratings']>[
    'biological_plausibility']) => (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
      <span style={{ fontSize: 11.5, color: '#6b7178' }}>{abbr}</span>
      <ConfidencePill rating={value} title={title} />
    </span>
  )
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
      <td style={{ ...cell, whiteSpace: 'nowrap' }}>
        {link.ratings ? (
          <div data-testid={`ratings-${link.ker_id}`} style={{
            display: 'flex', flexDirection: 'row', flexWrap: 'nowrap', alignItems: 'center', gap: 10,
          }}>
            {rating('BP', 'Biological plausibility', link.ratings.biological_plausibility)}
            {rating('ES', 'Empirical support', link.ratings.empirical_support)}
            {rating('QU', 'Quantitative understanding', link.ratings.quantitative_understanding)}
          </div>
        ) : (
          <span style={{ fontSize: 11.5, color: '#6b7178' }}>—</span>
        )}
      </td>
      <td style={{ ...cell, whiteSpace: 'nowrap' }}>
        {hasAssessment && (
          <button onClick={onOpen} style={btn('#3f464c', 'white', '#3f464c')}>Open</button>
        )}
        {!hasAssessment && link.status !== 'running' && (
          <button
            onClick={onEvaluate}
            disabled={!canAssess}
            title={canAssess ? undefined : 'Running an assessment needs assessment rights in this project'}
            style={btn('white', '#3f464c', '#c9ccc6')}
          >{link.status === 'cancelled' || link.status === 'failed' ? 'Assess again' : 'Assess'}</button>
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
