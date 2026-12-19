/**
 * The console's "AOP" tab (NU-06; renamed and reworked 2026-12-17).
 *
 * It lists the assembled AOPs of the projects the reader belongs to (an
 * administrator reads every project's), in the same visual language as the KER
 * tab: a heading, a filter, a dark-headed table and the project each row sits
 * in. Open enters the AOP workspace of that project. It used to change the
 * address only, and the console, which owns the screen while the view is
 * "console", ignored the change, so the button appeared to do nothing.
 *
 * The layout is the KER tab's, through the shared ItemList: cards with the
 * versions folded inside, a sortable table, the filter and its count, and the
 * row actions Edit, Open, PDF, TXT and Log (ItemActions). Edit is an
 * administrator's and reassigns the projects that hold the AOP.
 *
 * The status chip is NOT colour-only. Every chip carries its own words —
 * "4/6 assessed", "export ready" — because a chip whose meaning is its colour
 * is a chip that means nothing to a reader who cannot distinguish the two
 * colours, and nothing at all in a printed page.
 */
import axios from 'axios'
import { useEffect, useMemo, useState } from 'react'
import { apiError } from '../session'
import { hashFor } from '../useHashRoute'
import ItemList, { type ListGroup } from './ItemList'
import ItemProjectsModal from './ItemProjectsModal'

export interface AopRow {
  id: string
  aop_id: string
  title: string
  version: number
  created_at?: string
  n_kers: number
  n_done: number
  origin?: string
  export_ready?: boolean
  export_blockers?: string[]
  /** The project that holds this AOP; the workspace opens inside it. */
  project_id?: string
  project_name?: string
  /** Every project that holds it. */
  project_ids?: string[]
  /** The caller may delete this AOP (administrator, project owner or author). */
  can_manage?: boolean
}

const INK = '#1f2328'
const MUTED = '#6b7178'

/** The words a chip carries, which are the chip's meaning. */
export function progressLabel(row: AopRow): string {
  if (row.n_kers === 0) return 'no relationships'
  if (row.n_done === 0) return `0/${row.n_kers} assessed`
  if (row.n_done >= row.n_kers) return `all ${row.n_kers} assessed`
  return `${row.n_done}/${row.n_kers} assessed`
}

export function readinessLabel(row: AopRow): string {
  if (row.export_ready === true) return 'export ready'
  if (row.export_ready === false) return 'not export ready'
  return 'readiness not reported'
}

/**
 * What the Export cell shows: the chip words and the reasons behind them.
 *
 * GET /api/aops (the console's list, which spans projects) returns summary
 * rows WITHOUT export_ready or export_blockers; only the per-project route
 * computes them (backend/api/project_items_routes.py). So on this screen the
 * server's verdict is normally absent and the cells used to read "readiness
 * not reported" for every row, which answers nothing. What the row DOES carry
 * is n_kers and n_done, and two of the server's blockers follow from those
 * alone: no relationships, and relationships not yet assessed. Those are
 * stated as fact. The remaining checks (key events, MIE, AO) need the payload,
 * so a row that passes the counts says "all assessed; open to check the rest"
 * rather than claiming it is ready. When the server does send its verdict, it
 * wins.
 */
export function readinessState(row: AopRow): {
  label: string; blockers: string[]; tone: 'done' | 'part' | 'none'
} {
  if (row.export_ready === true) {
    return { label: 'export ready', blockers: [], tone: 'done' }
  }
  if (row.export_ready === false) {
    return { label: 'not export ready', blockers: row.export_blockers ?? [], tone: 'none' }
  }
  if (row.n_kers === 0) {
    return { label: 'not export ready', blockers: ['It has no relationships.'], tone: 'none' }
  }
  if (row.n_done < row.n_kers) {
    const left = row.n_kers - row.n_done
    return { label: 'not export ready',
      blockers: [`${left} relationship(s) are not assessed.`], tone: 'none' }
  }
  return { label: 'all assessed; open to check the rest', blockers: [], tone: 'part' }
}

function Chip({ text, tone }: { text: string; tone: 'done' | 'part' | 'none' }) {
  const background = tone === 'done' ? '#eef2ec'
    : tone === 'part' ? '#f3f1ea' : '#f6f6f6'
  return (
    <span style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 10,
      border: '1px solid #e3e5e0', background, fontSize: 11.5, color: INK,
      whiteSpace: 'nowrap',
    }}>{text}</span>
  )
}

export default function AopAssessmentsPanel({ rows, onOpen, isAdmin = false, projects = [] }: {
  /** Supplied by a caller that already has them; otherwise fetched here. */
  rows?: AopRow[]
  /** Open this AOP in its project's workspace. */
  onOpen?: (row: AopRow) => void
  isAdmin?: boolean
  /** Every project, for the administrator's Edit. */
  projects?: { id: string; name: string }[]
}) {
  const [fetched, setFetched] = useState<AopRow[] | null>(rows ?? null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState<AopRow | null>(null)

  const load = () => {
    axios.get('/api/aops')
      .then((r) => setFetched(Array.isArray(r.data) ? r.data : []))
      .catch((e) => setError(apiError(e)))
  }
  useEffect(() => {
    if (rows) { setFetched(rows); return }
    let live = true
    axios.get('/api/aops')
      .then((r) => { if (live) setFetched(Array.isArray(r.data) ? r.data : []) })
      .catch((e) => { if (live) setError(apiError(e)) })
    return () => { live = false }
  }, [rows])

  const groups = useMemo<ListGroup[] | null>(() => {
    if (fetched === null) return null
    const by = new Map<string, AopRow[]>()
    for (const r of fetched) by.set(r.aop_id, [...(by.get(r.aop_id) ?? []), r])
    return [...by.entries()].map(([aopId, list]) => {
      list.sort((a, b) => b.version - a.version)
      const authored = list[0].origin === 'user' || String(aopId).startsWith('user:')
      return {
        key: aopId,
        heading: authored ? 'Authored here' : `AOP ${aopId}`,
        title: list[0].title,
        number: Number((/\d+/.exec(aopId) ?? ['9007199254740991'])[0]),
        project: [...new Set(list.map((r) => r.project_name).filter(Boolean))].join(', '),
        search: `${aopId} ${list.map((r) => r.id).join(' ')}`,
        headerNote: <HeaderNote row={list[0]} />,
        versions: list.map((r) => {
          const ready = readinessState(r)
          const href = hashFor('aop', [r.id])
          return {
            key: r.id, version: `v${r.version}`, code: '',
            chips: (<>
              <Chip text={progressLabel(r)}
                    tone={r.n_kers && r.n_done >= r.n_kers ? 'done' : r.n_done ? 'part' : 'none'} />
              <Chip text={ready.label} tone={ready.tone} />
            </>),
            statusText: `${progressLabel(r)} ${ready.label}`,
            detail: `${r.n_kers} relationship${r.n_kers === 1 ? '' : 's'}`,
            date: r.created_at ?? '',
            actions: {
              onEdit: (isAdmin && projects.length) || r.can_manage ? () => setEditing(r) : undefined,
              open: { href, ariaLabel: `Open the AOP ${r.title || r.aop_id}`,
                      title: 'Open this AOP in its project workspace',
                      onClick: () => { if (onOpen) onOpen(r); else window.location.hash = href } },
              pdf: `/api/aop/${r.id}/report?format=html`,
              txt: { href: `/api/aop/${r.id}/report`, name: `AOP-${aopId}-v${r.version}.txt` },
              log: { href: `/api/aop/${r.id}/session-log`,
                     name: `AOP-${aopId}-v${r.version}-session-log.txt` },
            },
          }
        }),
      }
    })
  }, [fetched, isAdmin, projects.length, onOpen])  // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <>
      <ItemList
        title="Adverse Outcome Pathways" noun="AOP" numberLabel="AOP number"
        intro={<>{isAdmin ? 'Every AOP assembled in any project.'
                          : 'Every AOP assembled in a project you belong to.'}{' '}
          The status chips say how far each AOP is and whether it can be exported yet.</>}
        groups={groups} loading={groups === null} error={error}
        filterLabel="Filter AOPs" placeholder="Search AOP number, title, project or status"
        storeKey="aop" countTestId="aop-row-count" rowTestId="aop-row"
        emptyText={'No AOP has been assembled in a project you can open. Use \u201CAssemble an AOP\u201D inside a project; it will appear here with its progress and export readiness.'} />
      {editing && (
        <ItemProjectsModal kind="aop_eval" itemId={editing.id}
          title={`AOP ${editing.aop_id} \u00B7 version ${editing.version}`}
          current={editing.project_ids ?? (editing.project_id ? [editing.project_id] : [])}
          projects={isAdmin ? projects : []} canDelete={!!editing.can_manage}
          onClose={() => setEditing(null)}
          onChanged={() => { setEditing(null); load() }} />
      )}
    </>
  )
}

/** What stops the AOP being exported, written under its card heading. */
function HeaderNote({ row }: { row: AopRow }) {
  const blockers = readinessState(row).blockers
  if (blockers.length === 0) return null
  return (
    <span data-testid="aop-blockers" style={{ flexBasis: '100%', color: MUTED, fontSize: 12,
                                               lineHeight: 1.45, paddingLeft: 20 }}>
      {blockers.join(' ')}
    </span>
  )
}
